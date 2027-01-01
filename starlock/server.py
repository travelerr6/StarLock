#!/usr/bin/env python3
"""StarLock's engine room: the part of the Mac app that does the work behind the window.

desktop.py starts this on a private port that only this Mac can reach; you never open it yourself.

How the app fits together (three layers):
  1. This file. It lists your frame folders and runs drift.py as a separate program (a "job") in its
     own folder, so drift.csv/drift.png from different runs never overwrite each other.
  2. drift.py does all the measuring, unchanged. We read its printed report with regular
     expressions and its drift.csv with numpy.
  3. ui/ (what you see in the window, built with Vite). It asks this file for things with fetch() and
     draws the graphs itself. `npm run build` in ui/ puts the finished screens in ui/dist/, served here.
"""
import math
import json
import os
import re
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

import numpy as np
from flask import Flask, abort, jsonify, request, send_from_directory

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent                      # the drift project folder
FROZEN = getattr(sys, "frozen", False)  # True inside StarLock.app (built by PyInstaller)
if FROZEN:
    # Inside the app there is no project folder: files we shipped sit in sys._MEIPASS, and what we
    # write goes to ~/Library/Application Support/StarLock, the usual place for a Mac app's own files.
    SUPPORT = Path.home() / "Library" / "Application Support" / "StarLock"
    DIST = Path(sys._MEIPASS) / "dist"
    DRIFT_CMD = [sys.executable, "--drift"]          # the app runs drift.py when started this way
else:
    SUPPORT = HERE
    DIST = HERE / "ui" / "dist"                      # the built screens (npm run build)
    DRIFT_CMD = [sys.executable, "-u", str(ROOT / "drift.py")]
    sys.path.insert(0, str(ROOT))
DATA = Path(os.environ.get("STARLOCK_DATA", Path.home() / "Desktop" / "drift" / "data"))  # your f1, f2, ...
RUNS = SUPPORT / "runs"
PICKED = SUPPORT / "folders.json"       # folders you chose with the app's folder picker
import drift                            # noqa: E402  (reuse frame_time and SIDEREAL, nothing else)

# ---------- where on Earth you are ----------
# Found automatically, best source first:
#   1. GPS saved in the frames themselves (exactly where the telescope stood; no permission needed)
#   2. the Mac's Location Services (desktop.py asks macOS; the last good fix is kept for nights offline)
#   3. typed in by you, only if both fail
SETTINGS = SUPPORT / "settings.json"    # last known site; stays on this Mac
LOCATE = {"state": "idle"}              # Location Services: idle / searching / ok / denied / failed
locate_again = None                     # desktop.py puts a function here that asks macOS again


def site():
    """Last known site: dict(lat, lon, source) with source "mac" or "manual", or None."""
    try:
        s = json.loads(SETTINGS.read_text())
        return dict(lat=float(s["lat"]), lon=float(s["lon"]), source=s.get("source", "manual"))
    except (OSError, ValueError, KeyError, TypeError):
        return None


def save_site(lat, lon, source):
    if not (-90 <= lat <= 90 and -180 <= lon <= 180):
        raise ValueError("latitude must be -90..90 and longitude -180..180")
    SUPPORT.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(dict(lat=round(lat, 4), lon=round(lon, 4), source=source)))


def gps_from_dng(path):
    """Latitude/longitude from a DNG's GPS tags, or None. A DNG is a TIFF file: a header pointing to a
    list of tags (IFD0); tag 0x8825 points to the GPS list, whose tags 1-4 are N/S, latitude, E/W,
    longitude (each angle as three fractions: degrees, minutes, seconds)."""
    import struct
    try:
        with open(path, "rb") as f:
            head = f.read(8)
            e = {b"II": "<", b"MM": ">"}[head[:2]]
            def ifd(off):
                f.seek(off)
                n, = struct.unpack(e + "H", f.read(2))
                tags = {}
                for _ in range(n):
                    tag, typ, cnt, val = struct.unpack(e + "HHI4s", f.read(12))
                    tags[tag] = (typ, cnt, val)
                return tags
            def rationals(val, cnt):
                f.seek(struct.unpack(e + "I", val)[0])
                v = struct.unpack(e + "%dI" % (2 * cnt), f.read(8 * cnt))
                return [v[i] / v[i + 1] if v[i + 1] else 0.0 for i in range(0, len(v), 2)]
            gps_at = ifd(struct.unpack(e + "I", head[4:8])[0]).get(0x8825)
            if not gps_at:
                return None
            g = ifd(struct.unpack(e + "I", gps_at[2])[0])
            if not all(k in g for k in (1, 2, 3, 4)):
                return None
            lat = sum(x / 60 ** i for i, x in enumerate(rationals(g[2][2], 3)))
            lon = sum(x / 60 ** i for i, x in enumerate(rationals(g[4][2], 3)))
            lat *= -1 if g[1][2][:1] == b"S" else 1
            lon *= -1 if g[3][2][:1] == b"W" else 1
            return dict(lat=lat, lon=lon, source="photos") if (lat or lon) else None
    except (OSError, KeyError, struct.error):
        return None

# Bright stars we have used, RA/Dec in degrees (J2000 is plenty for drift work).
STARS = {
    "Sirius": (101.287, -16.716), "Rigel": (78.634, -8.202), "Aldebaran": (68.980, 16.509),
    "Regulus": (152.093, 11.967), "Betelgeuse": (88.793, 7.407), "Procyon": (114.825, 5.225),
    "Pollux": (116.329, 28.026), "Capella": (79.172, 45.998), "Altair": (297.696, 8.868),
    "Vega": (279.235, 38.784), "Arcturus": (213.915, 19.182), "Spica": (201.298, -11.161),
    "Antares": (247.352, -26.432), "Deneb": (310.358, 45.280), "Castor": (113.650, 31.888),
}

app = Flask(__name__, static_folder=str(DIST / "assets"), static_url_path="/assets")
jobs = {}                                 # job id -> dict (status, log, result)


# ---------- sky geometry (replaces astropy, which is not installed) ----------
def hour_angle(unix_ts, ra_deg, lon):
    """Hour angle in degrees (-180..180): negative = east of the meridian, positive = west.
    GMST from the standard formula: 280.46 deg + 360.9856 deg per day since J2000."""
    jd = unix_ts / 86400 + 2440587.5
    gmst = 280.46061837 + 360.98564736629 * (jd - 2451545.0)
    return (gmst + lon - ra_deg + 180) % 360 - 180


def altitude(ha_deg, dec_deg, lat):
    h, d, p = map(math.radians, (ha_deg, dec_deg, lat))
    return math.degrees(math.asin(math.sin(p) * math.sin(d) + math.cos(p) * math.cos(d) * math.cos(h)))


def sensitivity(ha_deg, lat):
    """How fast (arcsec/min, + = north) a star drifts in Dec for a 1-degree polar error.
    From dDec/dt = -15.75"/min per degree x (d_az_east*cos(lat)*cos(H) + d_alt_high*sin(H))."""
    h = math.radians(ha_deg)
    return (-15.75 * math.cos(math.radians(lat)) * math.cos(h),   # per 1 deg too far EAST
            -15.75 * math.sin(h))                                  # per 1 deg too HIGH


def star_info(star, folder):
    ra, dec = STARS[star] if star in STARS else star
    files = frames(folder)
    mid = (drift.frame_time(files[0]) + drift.frame_time(files[-1])) / 2
    where = gps_from_dng(files[0]) or site()
    if where is None:
        abort(400, "StarLock doesn't know where you are yet: allow Location Services, or set it from the top bar.")
    lat, lon = where["lat"], where["lon"]
    ha = hour_angle(mid, ra, lon)
    target = "meridian" if abs(ha) < 22.5 else ("west" if ha > 0 else "east")
    return dict(ra=ra, dec=dec, ha=ha, alt=altitude(ha, dec, lat), target=target, lat=lat,
                site_source=where["source"],
                start=time.strftime("%d %b %Y %H:%M", time.localtime(drift.frame_time(files[0]))))


# ---------- folders ----------
def frames(folder):
    return sorted((p for p in Path(folder).iterdir() if p.suffix.lower() == ".dng"), key=drift.frame_time)


def picked():
    try:
        return [Path(p) for p in json.loads(PICKED.read_text()) if Path(p).is_dir()]
    except (OSError, ValueError):
        return []


def add_folder(path):
    """Remember a folder chosen with the Choose… button (newest first). Called by desktop.py."""
    p = str(Path(path).resolve())
    keep = [p] + [str(q) for q in picked() if str(q) != p]
    SUPPORT.mkdir(parents=True, exist_ok=True)
    PICKED.write_text(json.dumps(keep[:30]))
    return p


def safe_folder(name):
    """Only allow folders inside data/ or ones you picked yourself, so the page cannot ask the server
    to read anywhere else. Picked folders are named by their full path."""
    p = Path(name) if name.startswith("/") else (DATA / name)
    p = p.resolve()
    ok = p in picked() or DATA.resolve() in p.parents
    if not ok or not p.is_dir():
        abort(400, f"not a frame folder: {name}")
    return p


@app.get("/api/folders")
def list_folders():
    out = []
    found = []
    if DATA.is_dir():
        found += list(DATA.iterdir())
    for p in picked() + sorted(found, key=lambda p: p.stat().st_mtime, reverse=True):
        if not p.is_dir():
            continue
        try:
            fs = frames(p)
        except (ValueError, OSError):
            continue
        if not fs:
            continue
        t0, t1 = drift.frame_time(fs[0]), drift.frame_time(fs[-1])
        inside = DATA.resolve() in p.resolve().parents
        name = str(p.relative_to(DATA)) if inside else str(p.resolve())
        out.append(dict(name=name, label=name if inside else p.name, n=len(fs), seconds=round(t1 - t0),
                        start=time.strftime("%d %b %H:%M", time.localtime(t0)), t0=t0))
    # picked folders first (newest pick first), then data/ folders newest recording first
    seen, uniq = set(), []
    for f in out:
        if f["name"] not in seen:
            seen.add(f["name"]); uniq.append(f)
    return jsonify(folders=uniq, stars=sorted(STARS))


@app.get("/api/site")
def get_site():
    return jsonify(site=site(), state=LOCATE["state"], auto=locate_again is not None)


@app.post("/api/site")
def set_site():
    q = request.get_json()
    try:
        save_site(float(q["lat"]), float(q["lon"]), "manual")
    except (ValueError, KeyError, TypeError) as e:
        abort(400, str(e))
    return jsonify(ok=True)


@app.get("/api/about")
def about():
    """Version (from the app's Info.plist, set by the release build) and where data is kept."""
    version = "dev"
    if FROZEN:
        try:
            from Foundation import NSBundle
            version = str(NSBundle.mainBundle().objectForInfoDictionaryKey_("CFBundleShortVersionString") or "dev")
        except Exception:
            pass
    return jsonify(version=version, data=str(SUPPORT))


# ---------- preferences (theme, night mode, last calibration): kept on disk, because the app's
# window runs in private mode and forgets browser storage when it closes ----------
PREFS = SUPPORT / "prefs.json"
PREF_KEYS = {"theme", "night", "west", "scale", "motion"}


@app.get("/api/prefs")
def get_prefs():
    try:
        return jsonify(json.loads(PREFS.read_text()))
    except (OSError, ValueError):
        return jsonify({})


@app.post("/api/prefs")
def set_prefs():
    try:
        cur = json.loads(PREFS.read_text())
    except (OSError, ValueError):
        cur = {}
    cur.update({k: v for k, v in (request.get_json() or {}).items() if k in PREF_KEYS})
    SUPPORT.mkdir(parents=True, exist_ok=True)
    PREFS.write_text(json.dumps(cur))
    return jsonify(cur)


@app.post("/api/locate")
def relocate():
    """Ask macOS for the location again (e.g. after you allowed StarLock in System Settings)."""
    if locate_again is None:
        abort(400, "automatic location is only available in the app")
    locate_again()
    return jsonify(ok=True)


# ---------- running drift.py ----------
def run_job(job, args):
    """Run drift.py in the job's own folder and keep every printed line, so the page can show progress."""
    proc = subprocess.Popen([*DRIFT_CMD, *args], cwd=job["dir"],
                            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for line in proc.stdout:
        job["log"].append(line.rstrip("\n"))
        m = re.search(r"frame (\d+)/(\d+)(?:\s+motion = \(([-+\d.]+), ([-+\d.]+)\))?", line)
        if m:
            job["progress"] = int(m.group(1)) / int(m.group(2))
            if m.group(3):                           # where the stars are so far: drawn live by the UI
                job["live"].append([int(m.group(1)), float(m.group(3)), float(m.group(4))])
    proc.wait()
    if proc.returncode != 0:
        job.update(status="error", error=(job["log"] or ["drift.py failed"])[-1])
        return
    try:
        job["result"] = (read_off if job["kind"] == "off" else read_on)(job)
        job.update(status="done", progress=1.0, finished=time.time())
        save_job(job)
    except Exception as e:                           # a report we could not read: show the raw log
        job.update(status="error", error=f"could not read the report: {e}")


@app.post("/api/run")
def start_run():
    q = request.get_json()
    folder = safe_folder(q["folder"])
    star = q["star"] if q["star"] in STARS else (float(q["ra"]), float(q["dec"]))
    info = star_info(star, folder)
    args = [str(folder), "--dec", f"{info['dec']:.3f}", "--target", info["target"]]
    if q.get("every", 1) > 1:
        args += ["--every", str(int(q["every"]))]
    if q["kind"] == "off":
        args.append("--motor-off")
    else:
        args += ["--west-angle", str(float(q["west"])), "--scale", str(float(q["scale"]))]
    jid = uuid.uuid4().hex[:8]
    d = RUNS / jid
    d.mkdir(parents=True)
    job = dict(id=jid, kind=q["kind"], dir=d, status="running", progress=0.0, log=[], live=[], info=info,
               folder=q["folder"], star=q["star"], west=q.get("west"), scale=q.get("scale"), result=None)
    jobs[jid] = job
    threading.Thread(target=run_job, args=(job, args), daemon=True).start()
    return jsonify(id=jid)


# ---------- history: every finished run is kept in its folder as job.json ----------
def save_job(job):
    """Write everything the report needs next to drift.csv/drift.png, so it can be reopened after a restart."""
    (job["dir"] / "job.json").write_text(json.dumps({k: v for k, v in job.items() if k != "dir"}))


def load_job(jid):
    """A job from memory (this session) or from its folder on disk (an earlier session)."""
    if jid in jobs:
        return jobs[jid]
    if not re.fullmatch(r"[0-9a-f]{8}", jid):
        return None
    f = RUNS / jid / "job.json"
    try:
        job = json.loads(f.read_text())
    except (OSError, ValueError):
        return None
    job["dir"] = f.parent
    return job


@app.get("/api/job/<jid>")
def job_status(jid):
    job = load_job(jid) or abort(404)
    return jsonify({k: v for k, v in job.items() if k != "dir"})


@app.delete("/api/job/<jid>")
def delete_job(jid):
    import shutil
    job = load_job(jid) or abort(404)
    if job["status"] == "running":
        abort(400, "this run is still going")
    jobs.pop(jid, None)
    shutil.rmtree(job["dir"], ignore_errors=True)
    return jsonify(ok=True)


@app.get("/api/history")
def history():
    """Summaries of all finished runs, newest first: just what the list needs, not the graph data."""
    out = []
    for f in RUNS.glob("*/job.json") if RUNS.exists() else []:
        try:
            j = json.loads(f.read_text())
        except (OSError, ValueError):
            continue
        r, info = j["result"], j["info"]
        row = dict(id=j["id"], kind=j["kind"], folder=j["folder"], star=j["star"],
                   when=info.get("start"), finished=j.get("finished", f.stat().st_mtime),
                   ha=info["ha"], target=info["target"])
        if j["kind"] == "off":
            row.update(west=r["west"], scale=r["scale20"])
        else:
            row.update(dec=r["dec"], dec_err=r["dec_err"], polar=r["polar"], dec_pieces=r["dec_pieces"],
                       motor=r["motor_clean"] if r["motor_clean"] is not None else r["motor"],
                       lurches=len(r["lurches"]), minutes=round(r["t"][-1] / 60, 1))
        out.append(row)
    def recorded(row):                 # sort by when the frames were taken, not when they were analysed
        try:
            return time.mktime(time.strptime(row["when"], "%d %b %Y %H:%M"))
        except (TypeError, ValueError):
            return row["finished"]
    out.sort(key=lambda row: (recorded(row), row["finished"]), reverse=True)
    return jsonify(runs=out)


@app.get("/runs/<jid>/<path:name>")
def run_file(jid, name):
    job = load_job(jid) or abort(404)
    return send_from_directory(job["dir"], name)


# ---------- turning drift.py's output into numbers and graph data ----------
def num(pattern, text, n=1):
    m = re.search(pattern, text)
    if not m:
        raise ValueError(f"missing: {pattern}")
    return [float(g) for g in m.groups()[:n]] if n > 1 else float(m.group(1))


def load_csv(job):
    d = np.genfromtxt(job["dir"] / "drift.csv", delimiter=",", names=True)
    return d["t_s"], d["x_px"], d["y_px"], d["good"] > 0.5


def sky_axes(x, y, west_deg, scale):
    """Camera x/y -> arcsec along west (RA) and north (Dec): the same projection as drift.split_ra_dec."""
    a = math.radians(west_deg)
    return (x * math.cos(a) + y * math.sin(a)) * scale, (x * math.sin(a) - y * math.cos(a)) * scale


def read_off(job):
    """Motor-off clip: west angle, and two plate scales. The whole-clip scale is bent by lens distortion
    (stars speed up/slow down as they cross the picture), so we also give the one from the first 20 s,
    when the star is nearest where you centred it. That is the one we used by hand all along."""
    text = "\n".join(job["log"])
    west, west_err, scale, scale_err = num(r"west is ([-\d.]+) ± ([\d.]+) deg, plate scale ([\d.]+) ± ([\d.]+)",
                                           text, 4)
    t, x, y, good = load_csv(job)
    along, _ = sky_axes(x, y, west, 1.0)
    early = good & (t <= min(20.0, t[-1]))
    k20 = np.polyfit(t[early], along[early], 1)[0]
    scale20 = drift.SIDEREAL * math.cos(math.radians(job["info"]["dec"])) / k20
    return dict(west=west, west_err=west_err, scale=scale, scale_err=scale_err, scale20=scale20,
                t=t[good].round(2).tolist(), x=x[good].round(2).tolist(), y=y[good].round(2).tolist())


def read_on(job):
    text = "\n".join(job["log"])
    info, west, scale = job["info"], float(job["west"]), float(job["scale"])
    ra, ra_e, dec, dec_e = num(r"= RA ([-+\d.]+) ± ([\d.]+) arcsec/min, Dec ([-+\d.]+) ± ([\d.]+)", text, 4)
    motor, motor_e = num(r"motor speed error: ([-+\d.]+) ± ([\d.]+) %", text, 2)
    left = re.search(r"left out (\d+) of (\d+)", text)
    exp_rows = re.findall(r"^\s+(\d+) s\s+([\d.]+) px.*?([\d.]+) px", text, re.M)
    advice_txt = re.search(r"Dec advice: (.*)", text).group(1)

    t, x, y, good = load_csv(job)
    W, N = sky_axes(x, y, west, scale)
    W, N = W - W[0], N - N[0]
    tg, Wg, Ng = t[good], W[good], N[good]

    # 30 s pieces of both axes (arcsec/min): Dec pieces tell alignment from jerks, RA pieces find lurches
    dec_pieces = drift.window_rates(tg, Ng)
    ra_pieces = drift.window_rates(tg, Wg)

    # lurch finder: a 30 s piece whose RA speed is far more negative (east) than is typical
    lurches, ra_clean = [], None
    if len(ra_pieces) >= 4:
        med = np.median(ra_pieces)
        sig = drift.robust_sigma(ra_pieces)
        core = ra_pieces < med - max(4 * sig, 60.0)     # the heart of a lurch: clearly abnormal
        edge = ra_pieces < med - max(2 * sig, 60.0)     # its start/end: less extreme, but next to a core
        bad = set(np.flatnonzero(core))
        for i in sorted(bad):
            for step in (-1, 1):
                j = i + step
                while 0 <= j < len(ra_pieces) and edge[j] and j not in bad:
                    bad.add(j)
                    j += step
        for i in sorted(bad):                # join neighbouring pieces into one lurch
            s, e = tg[0] + 30 * i, tg[0] + 30 * (i + 1)
            if lurches and s <= lurches[-1][1] + 1e-6:
                lurches[-1][1] = e
            else:
                lurches.append([s, e])
        # motor speed with the lurches cut out: fit each quiet stretch separately, then average the slopes
        # weighted by length (one line through all of it would still contain the steps)
        edges = [tg[0]] + [v for l in lurches for v in (l[0] - 15, l[1] + 15)] + [tg[-1]]
        slopes, lengths = [], []
        for s, e in zip(edges[0::2], edges[1::2]):
            m = (tg >= s) & (tg <= e)
            if e - s >= 60 and m.sum() > 10:
                slopes.append(np.polyfit(tg[m], Wg[m], 1)[0] * 60)
                lengths.append(e - s)
        if lurches and slopes:
            ra_clean = float(np.average(slopes, weights=lengths))
    pct = lambda r: r / 60 / (drift.SIDEREAL * math.cos(math.radians(info["dec"]))) * 100

    # what the Dec drift means at this hour angle
    s_az, s_alt = sensitivity(info["ha"], info["lat"])
    significant = abs(dec) >= 2 * dec_e
    polar = dict(per_deg_east=s_az, per_deg_high=s_alt, significant=significant,
                 if_all_az=dec / s_az if abs(s_az) > 1 else None,
                 if_all_alt=dec / s_alt if abs(s_alt) > 1 else None)

    kx = np.polyfit(tg, Wg, 1)
    ky = np.polyfit(tg, Ng, 1)
    return dict(
        ra=ra, ra_err=ra_e, dec=dec, dec_err=dec_e, motor=motor, motor_err=motor_e, advice=advice_txt,
        left_out=[int(left.group(1)), int(left.group(2))] if left else [0, int(len(t))],
        exposure=[dict(s=int(a), typ=float(b), bad=float(c)) for a, b, c in exp_rows],
        dec_pieces=dec_pieces.round(1).tolist(), ra_pieces=ra_pieces.round(1).tolist(),
        lurches=[[round(a, 1), round(b, 1)] for a, b in lurches],
        ra_clean=ra_clean, motor_clean=pct(ra_clean) if ra_clean is not None else None,
        polar=polar, fit_ra=kx.tolist(), fit_dec=ky.tolist(),
        t=tg.round(2).tolist(), W=Wg.round(1).tolist(), N=Ng.round(1).tolist(),
    )


@app.get("/")
def index():
    if not (DIST / "index.html").exists():
        return "Screens not built: run ./build_app.sh (or npm run build in starlock/ui)", 500
    return send_from_directory(DIST, "index.html")


#!/usr/bin/env python3
"""Measure how the sky drifts across a sequence of DNG frames.

Usage examples
  # 1) Motor OFF run: find out which way "west" points in your image
  python3 drift.py /path/to/motor_off_frames --roi 800 500 1400 1000

  # 2) Motor ON run: use that angle (and the plate scale) for the full report
  python3 drift.py /path/to/frames --roi 800 500 1400 1000 \
        --west-angle 12 --scale 0.9 --target meridian --mirrored   # if the picture is a mirror image

Outputs: a printed report, drift.csv and drift.png in the current folder.
"""
import argparse
import itertools
import math
import re
import struct
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path

import numpy as np
import rawpy
from scipy.ndimage import gaussian_filter, median_filter
from skimage.registration import phase_cross_correlation

STAMP = re.compile(r"(\d{2}-[A-Za-z]{3}-\d{4}_\d{2}\.\d{2}\.\d{2}\.\d{3})")
SIDEREAL = 15.041  # arcsec of sky per second of time


# ---------- stage 1: load frames and times ----------
class Tiff:
    """Just enough of a TIFF reader to get at tags. A DNG is a TIFF file: an 8-byte header (byte
    order, then where the first tag list "IFD0" starts), and each IFD is a count followed by
    12-byte entries: tag, type, count, and 4 bytes holding the value itself if it fits, or else
    where in the file the value is."""
    SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 7: 1, 9: 4, 10: 8}     # bytes per item, by type

    def __init__(self, f):
        self.f = f
        head = f.read(8)
        self.e = {b"II": "<", b"MM": ">"}[head[:2]]               # Intel or Motorola byte order
        self.first = self.u32(head[4:8])

    def u32(self, raw):
        return struct.unpack(self.e + "I", raw)[0]

    def ifd(self, offset):
        self.f.seek(offset)
        n, = struct.unpack(self.e + "H", self.f.read(2))
        tags = {}
        for _ in range(n):
            tag, typ, cnt, raw = struct.unpack(self.e + "HHI4s", self.f.read(12))
            tags[tag] = (typ, cnt, raw)
        return tags

    def data(self, entry):
        """The bytes of a tag's value, wherever they are stored."""
        typ, cnt, raw = entry
        size = self.SIZE.get(typ, 1) * cnt
        if size <= 4:
            return raw[:size]
        self.f.seek(self.u32(raw))
        return self.f.read(size)

    def text(self, entry):
        return self.data(entry).split(b"\0")[0].decode("ascii", "replace").strip() if entry else ""

    def rationals(self, entry):
        v = struct.unpack(self.e + "%dI" % (2 * entry[1]), self.data(entry))
        return [v[i] / v[i + 1] if v[i + 1] else 0.0 for i in range(0, len(v), 2)]


def exif_time(path: Path):
    """Capture time from the DNG's EXIF tags: DateTimeOriginal (0x9003, "2027:01:01 00:32:44"),
    plus SubSecTimeOriginal (0x9291, the fraction of a second) and OffsetTimeOriginal (0x9011,
    the time zone, "+05:30") when the camera wrote them. They sit in the Exif tag list, which
    IFD0 points to with tag 0x8769. Falls back to IFD0's DateTime (0x0132). Returns
    (unix time, has sub-seconds), or None if the file has no usable time."""
    try:
        with open(path, "rb") as f:
            t = Tiff(f)
            ifd0 = t.ifd(t.first)
            ex = t.ifd(t.u32(ifd0[0x8769][2])) if 0x8769 in ifd0 else {}
            stamp = t.text(ex.get(0x9003)) or t.text(ifd0.get(0x0132))
            if not stamp:
                return None
            when = datetime.strptime(stamp[:19], "%Y:%m:%d %H:%M:%S")
            sub = "".join(ch for ch in t.text(ex.get(0x9291)) if ch.isdigit())
            zone = re.fullmatch(r"([+-])(\d{2}):?(\d{2})", t.text(ex.get(0x9011)))
    except (OSError, KeyError, ValueError, struct.error):
        return None
    if zone:                             # the camera said which time zone; otherwise use this Mac's
        sign = 1 if zone[1] == "+" else -1
        when = when.replace(tzinfo=timezone(sign * timedelta(hours=int(zone[2]), minutes=int(zone[3]))))
    return when.timestamp() + (float("0." + sub) if sub else 0.0), bool(sub)


@lru_cache(maxsize=None)
def _time_info(path: str, mtime: float):
    name = Path(path).name
    m = STAMP.search(name)
    if m:                                # the iPhone capture app's names carry the time to 1 ms
        return datetime.strptime(m.group(1), "%d-%b-%Y_%H.%M.%S.%f").timestamp(), "file name", True
    got = exif_time(Path(path))
    if got:
        return got[0], "EXIF", got[1]
    raise ValueError(f"no capture time in the file name or the EXIF of {name}")


def time_info(path: Path):
    """(unix time, where it came from, sub-second precision?) for one frame.
    The file name wins when it has a time, so a folder never mixes the two sources
    (they can differ by a constant fraction of a second, which is harmless on its own)."""
    return _time_info(str(path), path.stat().st_mtime)


def frame_time(path: Path) -> float:
    return time_info(path)[0]


def has_time(path: Path) -> bool:
    try:
        time_info(path)
        return True
    except (ValueError, OSError):
        return False


def load_gray(path: Path) -> np.ndarray:
    """Raw Bayer frame -> half-resolution brightness image (2x2 binned)."""
    with rawpy.imread(str(path)) as raw:
        a = raw.raw_image_visible.astype(np.float32)
    h, w = (a.shape[0] // 2) * 2, (a.shape[1] // 2) * 2
    a = a[:h, :w]
    return a[0::2, 0::2] + a[0::2, 1::2] + a[1::2, 0::2] + a[1::2, 1::2]


# ---------- stage 2: measure the shift of each frame ----------
def prepare(img: np.ndarray, roi) -> np.ndarray:
    """Cut out the region, remove the smooth sky glow, taper the edges."""
    x0, y0, x1, y1 = roi
    c = img[y0:y1, x0:x1]
    c = c - gaussian_filter(c, 25)  # keep stars/nebula structure only
    wy = np.hanning(c.shape[0])[:, None]
    wx = np.hanning(c.shape[1])[None, :]
    return c * wy * wx


def star_motion(ref: np.ndarray, img: np.ndarray):
    """How far the sky content moved in `img` relative to `ref`, in pixels (x right, y down),
    plus a match error: 0 = the two cut-outs match perfectly after the shift, 1 = nothing in common."""
    shift, err, _ = phase_cross_correlation(ref, img, upsample_factor=20, normalization=None)
    # skimage returns the shift needed to register img onto ref, so motion is minus that
    return -shift[1], -shift[0], err


def moved(roi, dx, dy):
    x0, y0, x1, y1 = roi
    return x0 + dx, y0 + dy, x1 + dx, y1 + dy


def inside(roi, shape):
    x0, y0, x1, y1 = roi
    return x0 >= 0 and y0 >= 0 and x1 <= shape[1] and y1 <= shape[0]


def clamp(roi, shape):
    """Slide the region back inside the picture by the smallest amount (its size stays the same)."""
    x0, y0, x1, y1 = roi
    dx = max(0, -x0) - max(0, x1 - shape[1])
    dy = max(0, -y0) - max(0, y1 - shape[0])
    return moved(roi, dx, dy)


def track(images, ts, roi):
    """Sky motion of every frame relative to the first, in pixels (x right, y down).

    The cut-out follows the stars: for each frame we predict where the stars are now (same speed as
    between the last two frames), cut the region out at that place, and measure only the small
    leftover shift against a reference frame. So the overlap stays near 100% however far the sky
    drifts. Near the picture's edge the cut-out is slid back inside (the stars then move a little
    within it, which the match still measures). Once that slide gets too big, the previous frame
    (whose position we already know) becomes the new reference, cut where its stars actually are,
    so a lone bright star stays inside the reference. Each switch adds one measurement's error,
    instead of one per frame as in chaining.

    images: iterable of frames (loaded lazily), ts: their times in seconds.
    Returns (N x 2 positions, N match errors, number of reference switches).
    """
    it = iter(images)
    prev = next(it)
    key, key_roi, key_pos = prepare(prev, roi), roi, np.zeros(2)  # reference, where it was cut, its position
    pos, errs = [np.zeros(2)], [0.0]
    switches = 0
    max_slide = min(roi[2] - roi[0], roi[3] - roi[1]) // 8  # how far stars may sit off-centre in the cut

    def cut_for(key_roi, key_pos, guess):
        """Where to cut this frame, and how far that place is from the stars' predicted place."""
        want = moved(key_roi, *np.round(guess - key_pos).astype(int))
        got = clamp(want, img.shape)
        return got, max(abs(got[0] - want[0]), abs(got[1] - want[1]))

    for i, img in enumerate(it, start=1):
        guess = pos[-1]
        if i >= 2:  # carry on at the most recent speed
            guess = guess + (pos[-1] - pos[-2]) * (ts[i] - ts[i - 1]) / (ts[i - 1] - ts[i - 2])
        cut, slide = cut_for(key_roi, key_pos, guess)
        if slide > max_slide:
            # new reference: the previous frame, cut where its stars are (slid inside the picture)
            key_pos = pos[-1]
            key_roi = clamp(moved(roi, *np.round(key_pos).astype(int)), img.shape)
            key = prepare(prev, key_roi)
            switches += 1
            cut, slide = cut_for(key_roi, key_pos, guess)
            if slide > max_slide:
                raise SystemExit(f"frame {i}: the sky moved too far since the last frame for this ROI; "
                                 "use a smaller --roi or a smaller --every")
        off = np.array(cut[:2]) - np.array(key_roi[:2])  # where this cut sits relative to the reference cut
        rx, ry, err = star_motion(key, prepare(img, cut))
        pos.append(key_pos + off + (rx, ry))
        errs.append(err)
        prev = img
        if i % 10 == 0:                      # progress line (StarLock draws the path live from these)
            print(f"  frame {i}/{len(ts)}  motion = ({pos[-1][0]:+.2f}, {pos[-1][1]:+.2f}) px")
    return np.array(pos), np.array(errs), switches


# ---------- stage 3: which frames to trust, and how sure is a fitted speed? ----------
def robust_sigma(v):
    """Typical size of the scatter in v, ignoring a few wild values (MAD scaled to match a std)."""
    return 1.4826 * np.median(np.abs(v - np.median(v)))


def find_bad(ts, pos, errs):
    """Mark frames to leave out of the fits. A frame is bad if it is much worse than its NEIGHBOURS
    (the match error slowly grows during a run, so a fixed threshold would not work):
      - jump: its position sits far off the running median of 5 frames (bump, wind gust). The
        steady drift is subtracted first, else a fast drift spreads those 5 frames apart and
        the median partly swallows the jump.
      - poor match: its match error is far above the running median of 9 frames (cloud, blur)
    Returns (good mask, list of reasons)."""
    v = np.median(np.diff(pos, axis=0) / np.diff(ts)[:, None], axis=0)  # typical speed, ignores outliers
    flat = pos - ts[:, None] * v
    near = np.c_[median_filter(flat[:, 0], 5, mode="nearest"), median_filter(flat[:, 1], 5, mode="nearest")]
    jump = np.hypot(*(flat - near).T)
    jump_bad = jump > max(5 * robust_sigma(jump), 1.0)
    e = errs[1:] - median_filter(errs[1:], 9, mode="nearest")  # frame 0 is the reference: no error
    err_bad = np.r_[False, e > max(5 * robust_sigma(e), 0.05)]
    reasons = [("jump %.1f px" % jump[i] if jump_bad[i] else "") + (" poor match" if err_bad[i] else "")
               for i in range(len(pos))]
    return ~(jump_bad | err_bad), reasons


def fit_line(t, v):
    """Straight line v = k*t + b. Returns k, b and an honest 1-sigma uncertainty of the slope k.

    The textbook uncertainty assumes each point's error is independent. Ours are not: a slow
    wobble pushes many neighbouring points the same way, so there are fewer independent points
    than frames. We measure that with the lag-1 correlation rho of the leftovers and widen the
    uncertainty by sqrt((1+rho)/(1-rho)), e.g. rho 0.8 -> 3x wider.
    """
    k, b = np.polyfit(t, v, 1)
    r = v - (k * t + b)
    n = len(t)
    sk = np.sqrt((r @ r) / (n - 2) / ((t - t.mean()) @ (t - t.mean())))
    rho = float(np.clip((r[1:] @ r[:-1]) / (r @ r), 0.0, 0.98)) if r @ r > 0 else 0.0
    return k, b, sk * math.sqrt((1 + rho) / (1 - rho))


# ---------- stage 5/6: axes and advice ----------
def window_rates(t, v, width=30.0):
    """Speed in each back-to-back `width`-second piece of the run, in units per minute.
    A polar-alignment error gives the same speed in every piece; a slipping or jerky
    mount gives pieces that jump around, or even reverse."""
    starts = np.arange(t[0], t[-1] - width + 1e-9, width)
    return np.array([(np.interp(s + width, t, v) - np.interp(s, t, v)) * 60 / width for s in starts])


def trails(t, p, length):
    """How far the stars move during an exposure of `length` seconds, for an exposure starting
    at each frame of the run: the largest distance from where they were when it started.
    The real path is used, so wobbles and lurches count, not only the average drift."""
    out = []
    for i in range(len(t)):
        k = np.searchsorted(t, t[i] + length, side="right")
        if t[i] + length > t[-1]:
            break
        out.append(np.hypot(*(p[i:k] - p[i]).T).max())
    return np.array(out)


def exposure_report(t, p, speed, blur, scale=None):
    """Print how long one exposure can be before stars trail by more than `blur` pixels."""
    gap = np.median(np.diff(t))
    lengths = [L for L in (2, 5, 10, 20, 30, 60, 120, 300, 600)
               if L >= 1.5 * gap and L <= (t[-1] - t[0]) / 2]
    to_as = (lambda v: f" ({v * scale:.0f}\")") if scale else (lambda v: "")
    print(f"\nEXPOSURE LENGTH: how far stars trail in one exposure (limit {blur:g} px{to_as(blur)})")
    if speed > 0:
        print(f"  from the average drift alone: {blur / speed:.1f} s per {blur:g} px"
              f"   (5 min would trail {speed * 300:.0f} px{to_as(speed * 300)})")
    if not lengths:
        print("  run too short to measure real exposures; use the average-drift figure")
        return
    ok_typ = ok_bad = None
    print("  exposure   typical trail   bad case (1 in 20)")
    for L in lengths:
        tr = trails(t, p, L)
        typ, bad = np.median(tr), np.percentile(tr, 95)
        print(f"  {L:5d} s   {typ:8.1f} px{to_as(typ):9s}  {bad:8.1f} px{to_as(bad)}")
        ok_typ = L if typ <= blur else ok_typ
        ok_bad = L if bad <= blur else ok_bad
    step = np.diff(p, axis=0)                      # frame-to-frame moves, minus the typical move
    jitter = np.median(np.hypot(*(step - np.median(step, axis=0)).T))
    say = lambda L: f"{L} s" if L else f"under {lengths[0]} s"
    print(f"  -> longest exposure that stays under {blur:g} px: usually {say(ok_typ)}, "
          f"safely (19 times in 20) {say(ok_bad)}")
    if jitter > 0.5 * blur:
        print(f"  note: frame-to-frame jitter is {jitter:.2f} px (seeing + measurement), "
              "so short-exposure trails here are partly that noise")


def split_ra_dec(dx, dy, west_angle_deg, mirrored=False):
    """Components along west (RA) and north (Dec). Angle: direction of west, from +x towards +y (down).

    North is at a right angle to west, but which side depends on the picture: on the sky as you see it
    (not mirrored) north is west turned 90 degrees counter-clockwise on screen; in a mirror image it is
    90 degrees clockwise. A motor-off clip cannot tell the two apart, so it has to be told (--mirrored).
    """
    a = math.radians(west_angle_deg)
    wx, wy = math.cos(a), math.sin(a)
    nx, ny = math.sin(a), -math.cos(a)  # west turned 90 degrees counter-clockwise on screen
    if mirrored:
        nx, ny = -nx, -ny               # ... or clockwise in a mirror image
    return dx * wx + dy * wy, dx * nx + dy * ny


def advice(dec_rate, sigma, target):
    if abs(dec_rate) < 2 * sigma:  # could be zero: within 2 sigma of no drift at all
        return ("no clear Dec drift (smaller than 2x its uncertainty): polar alignment is good to this "
                "precision, or the run is too short - a longer run shrinks the uncertainty")
    north = dec_rate > 0
    if target == "meridian":
        return ("stars drift NORTH -> polar axis too far WEST: turn the mount head EAST (azimuth)"
                if north else
                "stars drift SOUTH -> polar axis too far EAST: turn the mount head WEST (azimuth)")
    if target == "east":
        return ("stars drift NORTH -> polar axis too HIGH: lower the altitude"
                if north else
                "stars drift SOUTH -> polar axis too LOW: raise the altitude")
    return ("stars drift NORTH -> polar axis too LOW: raise the altitude"
            if north else
            "stars drift SOUTH -> polar axis too HIGH: lower the altitude")


# ---------- where is the object in the sky? ----------
def sky_position(obj, coords, when_ts, lat, lon):
    """Return (dec_deg, target, altitude_deg) for an object at the given unix time.

    obj: a name SIMBAD knows ("Altair", "M42"); or coords: (ra_deg, dec_deg).
    target: "east", "meridian" or "west" (side of the meridian, for the drift rules).
    """
    from astropy import units as u
    from astropy.coordinates import AltAz, EarthLocation, SkyCoord
    from astropy.time import Time

    c = SkyCoord(ra=coords[0] * u.deg, dec=coords[1] * u.deg) if coords else SkyCoord.from_name(obj)
    loc = EarthLocation(lat=lat * u.deg, lon=lon * u.deg)
    t = Time(when_ts, format="unix")
    ha_h = (t.sidereal_time("apparent", longitude=loc.lon) - c.ra).wrap_at(12 * u.hourangle).hour
    alt = c.transform_to(AltAz(obstime=t, location=loc)).alt.deg
    target = "meridian" if abs(ha_h) < 1.5 else ("west" if ha_h > 0 else "east")
    return c.dec.deg, target, alt


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("folder", type=Path)
    ap.add_argument("--roi", type=int, nargs=4, metavar=("X0", "Y0", "X1", "Y1"),
                    help="region to track, in half-resolution pixels (default: centre 1000x800)")
    ap.add_argument("--every", type=int, default=1, help="use every Nth frame")
    ap.add_argument("--max-frames", type=int, help="only use the first N frames (after --every)")
    ap.add_argument("--scale", type=float, help="arcsec per half-resolution pixel")
    ap.add_argument("--blur", type=float, default=1.0,
                    help="how much trailing (half-resolution px) still counts as sharp, for the "
                         "exposure-length report (default 1)")
    ap.add_argument("--west-angle", type=float,
                    help="direction of west in the image (degrees, from +x towards +y/down)")
    ap.add_argument("--target", choices=["meridian", "east", "west"], default=None,
                    help="where the object is in the sky (for Dec advice); automatic with --object")
    ap.add_argument("--mirrored", action="store_true",
                    help="the picture is a mirror image of the sky (flips which side of west is north)")
    ap.add_argument("--motor-off", action="store_true",
                    help="calibration clip (~20 s, RA motor off): prints west angle and plate scale")
    ap.add_argument("--dec", type=float, default=None,
                    help="declination of the target in degrees (not needed with --object)")
    ap.add_argument("--object", help='name of what you shot, e.g. "Altair" or "M42" '
                    "(looked up online; sets --dec and --target automatically)")
    ap.add_argument("--coords", type=float, nargs=2, metavar=("RA_DEG", "DEC_DEG"),
                    help="use instead of --object when you are offline")
    ap.add_argument("--lat", type=float, help="your latitude (needed with --object/--coords)")
    ap.add_argument("--lon", type=float, help="your longitude, east positive (needed with --object/--coords)")
    a = ap.parse_args()

    dngs = [p for p in a.folder.iterdir() if p.suffix.lower() == ".dng"]
    files = sorted((p for p in dngs if has_time(p)), key=frame_time)
    if len(files) < len(dngs):
        print(f"  note: skipped {len(dngs) - len(files)} DNG(s) with no capture time in the name or EXIF")
    files = files[::a.every]
    if a.max_frames:
        files = files[:a.max_frames]
    if len(files) < 3:
        raise SystemExit("need at least 3 DNG frames with a capture time (in the file name or the EXIF)")
    _, source, precise = time_info(files[0])
    print(f"Frame times from the {source}" + ("" if precise else
          " (whole seconds only: speeds get a little noisier, long runs average it out)"))

    if (a.object or a.coords) and (a.lat is None or a.lon is None):
        raise SystemExit("--object/--coords need your location: pass --lat and --lon")
    if a.object or a.coords:
        mid = (frame_time(files[0]) + frame_time(files[-1])) / 2
        dec_obj, side, alt = sky_position(a.object, a.coords, mid, a.lat, a.lon)
        print(f"{a.object or a.coords}: Dec {dec_obj:+.2f} deg, {side} of the meridian, altitude {alt:.0f} deg")
        if alt < 20:
            print("  note: below 20 deg altitude, refraction will bend the drift numbers a little")
        if a.dec is None:
            a.dec = dec_obj
        if a.target is None:
            a.target = side
    if a.target is None:
        a.target = "meridian"
    if a.motor_off and a.dec is None:
        raise SystemExit("--motor-off needs the object's declination: pass --object NAME or --dec DEG")

    first = load_gray(files[0])
    h, w = first.shape
    roi = a.roi or (w // 2 - 500, h // 2 - 400, w // 2 + 500, h // 2 + 400)
    if not inside(roi, first.shape):
        raise SystemExit(f"--roi must lie inside the {w}x{h} half-resolution frame")

    ts = np.array([frame_time(f) for f in files])
    ts -= ts[0]
    images = itertools.chain([first], (load_gray(f) for f in files[1:]))
    pos, errs, switches = track(images, ts, roi)
    xs, ys = pos[:, 0], pos[:, 1]
    if switches:
        print(f"  (reference frame switched {switches} times as the stars crossed the picture)")

    # which frames to trust
    good, reasons = find_bad(ts, pos, errs)
    if (~good).any():
        print(f"\nleft out {(~good).sum()} of {len(ts)} frames:")
        for i in np.flatnonzero(~good):
            print(f"  frame {i} ({files[i].name}):{reasons[i]}")
    t, p = ts[good], pos[good]

    # stage 3: straight-line fit = steady drift; the leftovers are the wobble
    kx, bx, sx = fit_line(t, p[:, 0])
    ky, by, sy = fit_line(t, p[:, 1])
    rx, ry = xs - (kx * ts + bx), ys - (ky * ts + by)
    wx, wy = rx[good].std(), ry[good].std()

    print(f"\n{good.sum()} frames over {t[-1] - t[0]:.0f} s   "
          f"(typical match error {np.median(errs[1:]):.2f}; 0 = perfect, 1 = no match)")
    print(f"drift: x {kx*60:+.3f} ± {sx*60:.3f} px/min, y {ky*60:+.3f} ± {sy*60:.3f} px/min   (± = 1 sigma)")
    print(f"wobble about the lines: {wx:.2f}, {wy:.2f} px rms")
    for name, wob, k in (("x", wx, kx), ("y", wy, ky)):
        net = abs(k) * (t[-1] - t[0])
        if wob > 0.25 * max(net, 1.0):
            print(f"WARNING: {name} is not a steady line (wobble {wob:.1f} px vs net move {net:.1f} px): "
                  "the straight-line numbers for it are not reliable.")
    speed, angle = math.hypot(kx, ky), math.degrees(math.atan2(ky, kx))
    print(f"total drift {speed*60:.3f} px/min, direction {angle:.1f} deg (from +x towards +y)")

    if a.motor_off:
        # re-measure along the drift direction and across it: the speed along it gives the plate
        # scale; the speed across it (ideally 0) shows how well the direction is pinned down
        along, across = split_ra_dec(p[:, 0], p[:, 1], angle)
        ka, _, sa = fit_line(t, along)
        _, _, sc = fit_line(t, across)
        scale = SIDEREAL * math.cos(math.radians(a.dec)) / ka
        print(f"\nMOTOR-OFF CALIBRATION: west is {angle:.2f} ± {math.degrees(sc / ka):.2f} deg, "
              f"plate scale {scale:.3f} ± {scale * sa / ka:.3f} arcsec per pixel")
        print(f"Use next time:  --west-angle {angle:.1f} --scale {scale:.3f}" + (" --mirrored" if a.mirrored else ""))
    elif a.west_angle is not None:
        # turn every point into (west, north) first, then fit: the uncertainties come out right
        # even when the x and y wobbles are linked (as they are when the wobble runs along RA)
        w_s, n_s = split_ra_dec(p[:, 0], p[:, 1], a.west_angle, a.mirrored)
        n_ang = a.west_angle + (90 if a.mirrored else -90)
        print(f"\nnorth in the picture: {(n_ang + 180) % 360 - 180:.1f} deg "
              f"({'mirrored' if a.mirrored else 'not mirrored: add --mirrored if your picture is a mirror image'})")
        ra, _, sra = fit_line(t, w_s)
        dec, _, sdec = fit_line(t, n_s)
        print(f"\nalong west (RA): {ra*60:+.3f} ± {sra*60:.3f} px/min   "
              f"along north (Dec): {dec*60:+.3f} ± {sdec*60:.3f} px/min")
        if a.scale:
            print(f"  = RA {ra*a.scale*60:+.2f} ± {sra*a.scale*60:.2f} arcsec/min, "
                  f"Dec {dec*a.scale*60:+.2f} ± {sdec*a.scale*60:.2f} arcsec/min")
            # a motor that is f % off leaves stars drifting f % of the motor-off rate, 15.04" * cos(Dec)
            pct = a.scale / (SIDEREAL * (math.cos(math.radians(a.dec)) if a.dec is not None else 1.0)) * 100
            print(f"  motor speed error: {ra*pct:+.2f} ± {sra*pct:.2f} % of sidereal "
                  "(+ = stars drift west = motor too SLOW, - = too FAST)"
                  + ("" if a.dec is not None else "  [Dec unknown, assumed 0: pass --dec or --object]"))
        else:
            print("  (add --scale to convert to arcsec and a % speed error)")

        # Dec speed piece by piece: is the drift steady (alignment) or jumpy (mechanics)?
        unit, f = ("arcsec/min", a.scale) if a.scale else ("px/min", 1.0)
        wr = window_rates(t, n_s * f)
        if len(wr) >= 2:
            print(f"\nDec speed in each 30 s piece ({unit}, + = north):")
            for i in range(0, len(wr), 10):
                print("  " + " ".join(f"{r:+6.0f}" for r in wr[i:i + 10]))
            q1, med, q3 = np.percentile(wr, [25, 50, 75])
            same = int(np.sum(np.sign(wr) == np.sign(med)))
            print(f"  median {med:+.0f}, middle half {q1:+.0f} to {q3:+.0f}; "
                  f"{same} of {len(wr)} pieces go {'north' if med > 0 else 'south'}")
            if abs(med) < (q3 - q1):
                print("  -> pieces spread more than the drift itself: mostly jerks/slips, "
                      "not a clear alignment drift (check balance and clutches)")
            elif same < 0.8 * len(wr):
                print("  -> steady drift with some pieces reversing: alignment drift plus mechanical jerks")
            else:
                print("  -> steady drift in nearly every piece: looks like polar alignment")

        print("\nDec advice:", advice(dec, sdec, a.target))

    if not a.motor_off:
        exposure_report(t, p, speed, a.blur, a.scale)

    save_outputs(ts, pos, errs, good, (kx, bx), (ky, by))


def save_outputs(ts, pos, errs, good, line_x, line_y):
    xs, ys = pos[:, 0], pos[:, 1]
    np.savetxt("drift.csv", np.c_[ts, xs, ys, errs, good], delimiter=",", fmt="%.4f",
               header="t_s,x_px,y_px,match_err,good", comments="")
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        fig, ax = plt.subplots(3, 1, figsize=(9, 9), sharex=True,
                               gridspec_kw={"height_ratios": [3, 3, 1.5]})
        for v, (k, b), name in ((xs, line_x, "x"), (ys, line_y, "y")):
            ax[0].plot(ts[good], v[good], ".", ms=3, label=name)
            ax[0].plot(ts, k * ts + b, "k-", lw=0.8)
            ax[1].plot(ts[good], (v - (k * ts + b))[good], ".", ms=3)
            ax[0].plot(ts[~good], v[~good], "rx", ms=6)
            ax[1].plot(ts[~good], (v - (k * ts + b))[~good], "rx", ms=6)
        ax[0].set_ylabel("sky motion (px)")
        ax[0].legend(title="red x = left out")
        ax[1].set_ylabel("wobble after removing line (px)")
        ax[2].plot(ts[1:], errs[1:], "k.", ms=3)
        ax[2].set_ylabel("match error")
        ax[2].set_xlabel("time (s)")
        fig.tight_layout()
        fig.savefig("drift.png", dpi=110)
        print("saved drift.csv and drift.png")
    except Exception as e:  # plotting is optional
        print("plot skipped:", e)

if __name__ == "__main__":
    main()
// The page's logic: fill the forms, start drift.py jobs on the server, poll them, draw the results.
import { lineChart, barChart, pathChart } from "./charts.js";

const $ = (id) => document.getElementById(id);
const api = async (url, opts) => {
  const r = await fetch(url, opts);
  if (!r.ok) throw new Error((await r.text()).replace(/<[^>]+>/g, " ").trim().slice(0, 300));
  return r.json();
};
const sgn = (v, d = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d);

// small line icons (24x24, drawn with the current text colour)
const ICON = {
  target: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3"/>',
  updown: '<path d="M12 3v18M7 8l5-5 5 5M7 16l5 5 5-5"/>',
  gauge: '<path d="M4 17a8 8 0 1 1 16 0"/><path d="m12 17 4-6"/>',
  gear: '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/>',
  check: '<path d="m5 12.5 4.5 4.5L19 7.5"/>',
  alert: '<path d="M12 8v5M12 16.5v.5"/><path d="M10.3 3.9 2.6 17.5A2 2 0 0 0 4.3 20.5h15.4a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/>',
  compass: '<circle cx="12" cy="12" r="9"/><path d="m15.5 8.5-2 5-5 2 2-5z"/>',
  trash: '<path d="M4 7h16M9 7V4.5h6V7M6.5 7l1 13h9l1-13M10 11v6M14 11v6"/>',
  ruler: '<path d="M3 17 17 3l4 4L7 21z"/><path d="m7 13 2 2M10 10l2 2M13 7l2 2"/>',
};
const icon = (name, size = 18) =>
  `<svg viewBox="0 0 24 24" width="${size}" height="${size}" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${ICON[name]}</svg>`;

// ---------- 0. starry background (drawn once, redrawn on resize) ----------
function drawSky() {
  const c = $("sky"), dpr = window.devicePixelRatio || 1;
  c.width = innerWidth * dpr; c.height = innerHeight * dpr;
  const g = c.getContext("2d");
  let seed = 7; const rnd = () => ((seed = (seed * 16807) % 2147483647) / 2147483647);   // same sky every time
  for (let i = 0; i < (innerWidth * innerHeight) / 2600; i++) {
    const r = rnd() ** 3 * 1.3 + 0.25;
    g.globalAlpha = 0.25 + rnd() * 0.6;
    g.fillStyle = rnd() < 0.12 ? "#ffd9b0" : rnd() < 0.2 ? "#bcd3ff" : "#ffffff";
    g.beginPath(); g.arc(rnd() * c.width, rnd() * c.height, r * dpr, 0, 7); g.fill();
  }
}
drawSky();
addEventListener("resize", drawSky);

// ---------- 1. forms ----------
function setStep(n, done = []) {
  for (const li of $("stepper").children) {
    const s = +li.dataset.step;
    li.classList.toggle("active", s === n);
    li.classList.toggle("done", done.includes(s));
  }
}
setStep(1);

async function loadFolders() {
  const d = await api("/api/folders");
  const opts = d.folders.map((f) => `<option value="${f.name}">${f.label}  ·  ${f.start}  ·  ${f.n} frames, ${Math.round(f.seconds / 6) / 10} min</option>`).join("");
  for (const side of ["off", "on"]) {
    const sel = $(`${side}-folder`), keep = sel.value;
    sel.innerHTML = opts;
    if (keep) sel.value = keep;
  }
  // sensible defaults: newest short clip for calibration, newest long run for the measurement
  if (!$("off-folder").dataset.set) {
    const off = d.folders.find((f) => f.seconds < 150), on = d.folders.find((f) => f.seconds >= 150);
    if (off) $("off-folder").value = off.name;
    if (on) $("on-folder").value = on.name;
    $("off-folder").dataset.set = 1;
  }
  for (const s of document.querySelectorAll("select.star")) {
    if (s.options.length) continue;
    s.innerHTML = d.stars.map((n) => `<option>${n}</option>`).join("") + `<option value="custom">Other (RA/Dec)…</option>`;
    s.value = "Sirius";
    s.addEventListener("change", () => showCustom(s));
    showCustom(s);
  }
}
function showCustom(sel) {
  const side = sel.id.split("-")[0];
  for (const l of sel.closest(".card").querySelectorAll(".custom")) l.hidden = sel.value !== "custom";
  if (side === "off" && $("on-star").options.length) { $("on-star").value = sel.value; showCustom($("on-star")); }
}

const saved = JSON.parse(localStorage.getItem("drift-cal") || "{}");
if (saved.west != null) { $("on-west").value = saved.west; $("on-scale").value = saved.scale; setStep(2, [1]); }

$("night").addEventListener("change", (e) => document.body.classList.toggle("night", e.target.checked));

// ---------- observing location: found automatically, typed in only as a last resort ----------
// The server tries GPS in the frames first (per run), then the Mac's Location Services (desktop.py).
let site = null;
const SOURCE = { mac: "Mac location", photos: "from photos", manual: "typed in" };
const fmtSite = (s) => `${Math.abs(s.lat).toFixed(2)}° ${s.lat >= 0 ? "N" : "S"} · ${Math.abs(s.lon).toFixed(2)}° ${s.lon >= 0 ? "E" : "W"}`;

async function refreshSite() {
  const d = await api("/api/site");
  site = d.site;
  const chip = $("site");
  chip.classList.toggle("needs", !site && d.state !== "searching");
  if (site) chip.textContent = `${fmtSite(site)} · ${SOURCE[site.source] || site.source}`;
  else chip.textContent = d.state === "searching" ? "Finding your location…" : "Set location";
  if (d.state === "searching") setTimeout(refreshSite, 1500);          // wait for macOS to answer
  else if (!site && !$("site-dlg").open) openSite(d);                  // automatic failed: ask
  return d;
}

function openSite(d = {}) {
  $("site-lat").value = site?.lat ?? "";
  $("site-lon").value = site?.lon ?? "";
  $("site-why").textContent = d.state === "unavailable"
    ? "Automatic location only works in the built StarLock.app (macOS doesn't answer a plain Python run). Type it in once; it's remembered:"
    : d.state === "denied"
    ? "StarLock isn't allowed to use Location Services. Allow it in System Settings → Privacy & Security → Location Services, then click Detect. Or type it in:"
    : d.state === "failed" ? "macOS couldn't find the location just now (no Wi-Fi?). Try Detect again, or type it in:"
    : "StarLock finds this automatically from Location Services. You can also type it in:";
  $("site-detect").hidden = !d.auto || d.state === "unavailable";
  $("site-cancel").hidden = !site;
  $("site-dlg").showModal();
  if (!site && d.state !== "unavailable") waitInDialog();
}

// while the dialog is open, keep listening: if macOS answers late (e.g. the permission prompt was
// behind the window), use the real location and close the dialog
async function waitInDialog() {
  await new Promise((r) => setTimeout(r, 3000));
  if (!$("site-dlg").open || site) return;
  const d = await api("/api/site").catch(() => null);
  if (d?.site) { $("site-dlg").close(); refreshSite(); } else waitInDialog();
}
$("site").addEventListener("click", async () => openSite(await api("/api/site")));
$("site-cancel").addEventListener("click", () => $("site-dlg").close());
$("site-dlg").addEventListener("cancel", (e) => { if (!site) e.preventDefault(); });
$("site-detect").addEventListener("click", async () => {
  await api("/api/locate", { method: "POST" });
  $("site-dlg").close();
  $("site").textContent = "Finding your location…";
  setTimeout(refreshSite, 800);
});
$("site-form").addEventListener("submit", async (e) => {
  e.preventDefault();
  const s = { lat: +$("site-lat").value, lon: +$("site-lon").value };
  await api("/api/site", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(s) });
  $("site-dlg").close();
  refreshSite();
});

// "Choose…" asks Python (desktop.py) to open the macOS folder dialog, then selects that folder
document.querySelectorAll(".pick-btn").forEach((b) => b.addEventListener("click", async (e) => {
  e.preventDefault();
  const path = await window.pywebview?.api.pick_folder();
  if (!path) return;
  await loadFolders();
  const sel = $(`${b.dataset.side}-folder`);
  if ([...sel.options].some((o) => o.value === path)) sel.value = path;
  else alert("No DNG frames with a timestamp in their names were found in that folder.");
}));

// ---------- 2. jobs ----------
function request(side) {
  const star = $(`${side}-star`).value;
  const q = { kind: side, folder: $(`${side}-folder`).value, star, every: +$(`${side}-every`).value || 1 };
  if (star === "custom") { q.ra = +$(`${side}-ra`).value; q.dec = +$(`${side}-dec`).value; }
  if (side === "on") {
    q.west = parseFloat($("on-west").value); q.scale = parseFloat($("on-scale").value);
    if (!isFinite(q.west) || !isFinite(q.scale)) throw new Error("Run the calibration first, or type the west angle and plate scale.");
  }
  return q;
}

const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;

async function runJob(side, onDone) {
  const box = $(`${side}-job`), btn = $(`${side}-run`), card = $(side === "off" ? "step1" : "step2");
  box.hidden = false;
  try {
    const q = request(side);
    btn.disabled = true; card.classList.add("running");
    btn.querySelector("span").textContent = "Measuring…";
    const { id } = await api("/api/run", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(q) });
    const t0 = Date.now();
    for (;;) {
      const j = await api(`/api/job/${id}`);
      const secs = (Date.now() - t0) / 1000, p = j.progress;
      const eta = p > 0.05 && p < 1 ? ` · about ${mmss((secs / p) * (1 - p))} left` : "";
      const where = j.info ? `${q.star === "custom" ? "Star" : q.star} · HA ${sgn(j.info.ha)}° (${j.info.target}) · alt ${j.info.alt.toFixed(0)}°` : "";
      box.innerHTML = `<div class="prog-top"><span><b>${p > 0 ? Math.round(p * 100) + "%" : "Loading frames"}</b> · ${mmss(secs)}${eta}</span><span>${where}</span></div>
        <div class="bar-outer"><div class="bar-inner" style="width:${Math.max(3, p * 100).toFixed(0)}%"></div></div>`;
      if (j.status === "done") { box.hidden = true; onDone(j); history.replaceState(null, "", `#${side}=${id}`); refreshCount(); break; }
      if (j.status === "error") {
        box.innerHTML = `<div class="error">drift.py stopped: ${j.error}</div><details><summary>Full output</summary><pre>${j.log.join("\n")}</pre></details>`;
        break;
      }
      await new Promise((r) => setTimeout(r, 1500));
    }
  } catch (e) {
    box.innerHTML = `<div class="error">${e.message}</div>`;
  } finally {
    btn.disabled = false; card.classList.remove("running");
    btn.querySelector("span").textContent = side === "off" ? "Run calibration" : "Run measurement";
  }
}

$("off-run").addEventListener("click", () => runJob("off", showCalibration));
$("on-run").addEventListener("click", () => runJob("on", showMeasurement));

// ---------- 3. calibration result ----------
function showCalibration(j, scroll = true, box = $("off-result")) {
  const r = j.result, live = box.id === "off-result";
  const north = (((r.west - 90 + 180) % 360) + 360) % 360 - 180;
  box.hidden = false;
  box.classList.remove("fade-in"); void box.offsetWidth; box.classList.add("fade-in");
  box.innerHTML = `
    <div class="report-head">
      <h2>Calibration</h2>
      <div class="meta"><span class="chip">${j.folder}</span><span class="chip">${j.star === "custom" ? "custom star" : j.star}</span><span class="chip">${j.info.start}</span></div>
    </div>
    <div class="cal-grid">
      <div class="tiles">
        <div class="tile"><div class="tile-top">${icon("compass")} West in the picture</div>
          <div class="big">${r.west.toFixed(1)}<small>°</small></div>
          <div class="cap">± ${r.west_err.toFixed(2)}° · north at ${north.toFixed(1)}°</div></div>
        <div class="tile"><div class="tile-top">${icon("ruler")} Plate scale</div>
          <label class="pick"><input type="radio" name="sc" value="${r.scale20.toFixed(3)}" checked>
            <span><b>${r.scale20.toFixed(3)} ″/px</b><small>First 20 s · recommended</small></span></label>
          <label class="pick"><input type="radio" name="sc" value="${r.scale.toFixed(3)}">
            <span>${r.scale.toFixed(3)} ″/px<small>Whole clip · bent by lens distortion</small></span></label></div>
        <button class="primary" id="use-cal"><span>Use for step 2 →</span></button>
      </div>
      <div class="panel" style="margin-top:0">
        <div class="panel-head"><h3>Star path, motor off</h3>
          <div class="legend"><span><i class="box" style="background:var(--s1)"></i>one frame</span><span><i style="background:var(--text)"></i>west</span><span><i style="background:var(--s2)"></i>north</span></div></div>
        <div id="c-path"></div>
        <p class="note">The picture is rotated 180° by the Newtonian, not mirrored, so north is west turned 90° counter-clockwise.</p>
      </div>
    </div>`;
  pathChart(box.querySelector("#c-path"), { x: r.x, y: r.y, west: r.west });
  const use = () => {
    const sc = box.querySelector("input[name=sc]:checked").value;
    $("on-west").value = r.west.toFixed(1);
    $("on-scale").value = sc;
    localStorage.setItem("drift-cal", JSON.stringify({ west: r.west.toFixed(1), scale: sc }));
    setStep(2, [1]);
  };
  if (!live) {             // from History: the button also takes you back to the Analyse tab
    box.querySelector("#use-cal").addEventListener("click", () => { use(); showView("analyse"); $("step2").scrollIntoView({ behavior: "smooth", block: "center" }); });
    box.querySelectorAll("input[name=sc]").forEach((i) => i.addEventListener("change", use));
    if (scroll) box.scrollIntoView({ behavior: "smooth" });
    return;
  }
  use();
  box.querySelectorAll("input[name=sc]").forEach((i) => i.addEventListener("change", use));
  $("use-cal").addEventListener("click", () => { use(); $("step2").scrollIntoView({ behavior: "smooth", block: "center" }); });
  if (scroll) box.scrollIntoView({ behavior: "smooth" });
}

// ---------- 4. measurement result ----------
// Plain-language reading of the Dec drift. The same drift can mean azimuth or altitude depending on
// where the star is (hour angle), so we use the sensitivities the server computed.
function polarVerdict(r, info) {
  const p = r.polar, D = r.dec;
  const same = r.dec_pieces.filter((v) => Math.sign(v) === Math.sign(D)).length / Math.max(1, r.dec_pieces.length);
  const jerky = same < 0.7 ? " The 30 s pieces disagree in direction, so part of what's left is mechanical jerking, not alignment." : "";
  if (!p.significant) return { level: "good", head: "Polar alignment is good", text: `No clear north–south drift (${sgn(D)} ± ${r.dec_err.toFixed(1)}″/min). Leave the mount as it is.` };
  const az = p.if_all_az, alt = p.if_all_alt;
  const azMain = Math.abs(p.per_deg_east) >= 2 * Math.abs(p.per_deg_high);
  const altMain = Math.abs(p.per_deg_high) >= 2 * Math.abs(p.per_deg_east);
  const azWords = (d) => `${Math.abs(d).toFixed(2)}° too far ${d > 0 ? "east" : "west"}: turn the mount head <b>${d > 0 ? "WEST" : "EAST"}</b> (azimuth)`;
  const altWords = (d) => `${Math.abs(d).toFixed(2)}° too ${d > 0 ? "high" : "low"}: <b>${d > 0 ? "LOWER" : "RAISE"}</b> the altitude`;
  if (azMain) {
    return Math.abs(az) < 0.5
      ? { level: "good", head: "Polar alignment is good", text: `Azimuth is within ${Math.abs(az).toFixed(2)}° (slightly ${az > 0 ? "east" : "west"}). Leave it.${jerky}` }
      : { level: "fix", head: "Adjust the azimuth", text: `The polar axis is about ${azWords(az)}.${jerky}` };
  }
  if (altMain) {
    return Math.abs(alt) < 0.5
      ? { level: "good", head: "Polar alignment is good", text: `Altitude is within ${Math.abs(alt).toFixed(2)}° (slightly ${alt > 0 ? "high" : "low"}). Leave it.${jerky}` }
      : { level: "fix", head: "Adjust the altitude", text: `The polar axis is about ${altWords(alt)}.${jerky}` };
  }
  return { level: "mixed", head: "Azimuth and altitude both show here",
    text: `At hour angle ${sgn(info.ha)}° this drift means either ${az != null ? azWords(az) : "?"}, or ${alt != null ? altWords(alt) : "?"}, or some of each. Check a star on the meridian for azimuth alone.${jerky}` };
}

function motorVerdict(r) {
  const m = r.motor_clean ?? r.motor;
  if (Math.abs(m) < 1) return { m, pill: "good", word: "About right" };
  return { m, pill: "warn", word: m > 0 ? "Too slow · knob up a hair" : "Too fast · knob down a hair" };
}

function showMeasurement(j, scroll = true, box = $("on-result")) {
  const r = j.result, info = j.info;
  const pv = polarVerdict(r, info), mv = motorVerdict(r);
  const min = r.t.map((t) => t / 60);
  const lurchIdx = r.ra_pieces.map((_, i) => i).filter((i) => r.lurches.some(([a, b]) => i * 30 + r.t[0] >= a - 1 && i * 30 + r.t[0] < b - 1));
  const px = +j.scale;
  const cls = (v) => (v <= 1 ? "sharp" : v <= 3 ? "soft" : "blur");
  if (box.id === "on-result") setStep(3, [1, 2]);
  box.hidden = false;
  box.className = "card report fade-in";
  box.innerHTML = `
    <div class="report-head">
      <h2>Tracking report</h2>
      <div class="meta"><span class="chip">${j.folder}</span><span class="chip">${j.star === "custom" ? "custom star" : j.star}</span>
        <span class="chip">${info.start}</span><span class="chip">HA ${sgn(info.ha)}° · ${info.target}</span><span class="chip">alt ${info.alt.toFixed(0)}°</span><span class="chip">location: ${SOURCE[info.site_source] || info.site_source}</span>
        <span class="chip">${r.t.length} frames · ${(r.t.at(-1) / 60).toFixed(1)} min</span></div>
    </div>

    <div class="verdict ${pv.level}">
      <div class="ico">${icon(pv.level === "good" ? "check" : "alert", 24)}</div>
      <div><h3>${pv.head}</h3><p>${pv.text}</p></div>
    </div>

    <div class="tiles">
      <div class="tile"><div class="tile-top">${icon("updown")} Dec drift</div>
        <div class="big">${sgn(r.dec)}<small>″/min</small></div>
        <div class="cap">± ${r.dec_err.toFixed(1)} · ${r.dec > 0 ? "north" : "south"}</div>
        <span class="pill info">1° east = ${sgn(r.polar.per_deg_east)} · 1° high = ${sgn(r.polar.per_deg_high)}</span></div>
      <div class="tile"><div class="tile-top">${icon("gauge")} Motor speed</div>
        <div class="big">${sgn(mv.m, 2)}<small>%</small></div>
        <div class="cap">${r.motor_clean != null ? `Outside lurches · whole run ${sgn(r.motor, 2)} %` : `± ${r.motor_err.toFixed(2)} % · + slow, − fast`}</div>
        <span class="pill ${mv.pill}">${mv.word}</span></div>
      <div class="tile"><div class="tile-top">${icon("gear")} Worm lurch</div>
        <div class="big">${r.lurches.length || "None"}${r.lurches.length ? `<small>found</small>` : ""}</div>
        <div class="cap">${r.lurches.map(([a, b]) => `${(a / 60).toFixed(1)}–${(b / 60).toFixed(1)} min`).join(", ") || "RA moved smoothly"}</div>
        <span class="pill ${r.lurches.length ? "warn" : "good"}">${r.lurches.length ? "Drop these frames from stacks" : "Smooth"}</span></div>
    </div>

    <div class="panel">
      <div class="panel-head"><h3>East–west (RA) position</h3>
        <div class="legend"><span><i style="background:var(--s1)"></i>star</span><span><i class="dash"></i>straight-line fit</span>${r.lurches.length ? `<span><i class="box" style="background:rgba(245,196,81,.25)"></i>lurch</span>` : ""}</div></div>
      <div id="c-ra"></div>
      <p class="note">Sloping down = stars moving east = motor fast. A sudden drop is a lurch.</p>
    </div>
    <div class="panel">
      <div class="panel-head"><h3>North–south (Dec) position</h3>
        <div class="legend"><span><i style="background:var(--s2)"></i>star</span><span><i class="dash"></i>straight-line fit</span></div></div>
      <div id="c-dec"></div>
      <p class="note">A steady slope is the polar-alignment error; wiggles are mechanics and seeing.</p>
    </div>
    <div class="two">
      <div class="panel"><div class="panel-head"><h3>Dec speed, 30 s pieces</h3>
        <div class="legend"><span><i class="box" style="background:var(--north)"></i>north</span><span><i class="box" style="background:var(--south)"></i>south</span></div></div>
        <div id="c-decp"></div><p class="note">All one colour = real alignment drift. Mixed = jerks.</p></div>
      <div class="panel"><div class="panel-head"><h3>RA speed, 30 s pieces</h3>
        <div class="legend"><span><i class="box" style="background:var(--north)"></i>west (slow)</span><span><i class="box" style="background:var(--south)"></i>east (fast)</span></div></div>
        <div id="c-rap"></div><p class="note">Outlined bars are the lurch.</p></div>
    </div>

    ${r.exposure.length ? `<div class="panel"><div class="panel-head"><h3>How long can one exposure be?</h3>
      <div class="legend"><span>1 px ≈ ${px.toFixed(1)}″ · sharp stars need ≤ 1 px</span></div></div>
      <table><thead><tr><th>Exposure</th><th>Typical trail</th><th>Bad case (1 in 20)</th></tr></thead><tbody>
      ${r.exposure.map((e) => `<tr><td>${e.s} s</td><td class="${cls(e.typ)}">${e.typ} px</td><td class="${cls(e.bad)}">${e.bad} px</td></tr>`).join("")}
      </tbody></table></div>` : ""}

    <details class="panel"><summary>drift.py's own report</summary><pre>${j.log.filter((l) => !/^\s+frame \d+\//.test(l)).join("\n")}</pre>
      <p class="note"><a href="/runs/${j.id}/drift.png" target="_blank">drift.png</a> · <a href="/runs/${j.id}/drift.csv">drift.csv</a></p></details>`;
  const fmt = (arr, unit) => (i) => `<b>${min[i].toFixed(2)} min</b><br>${sgn(arr[i] / 60, 2)}′ ${unit}`;
  lineChart(box.querySelector("#c-ra"), { x: min, y: r.W.map((v) => v / 60), fit: [r.fit_ra[0], r.fit_ra[1] / 60],
    shade: r.lurches.map(([a, b]) => [a / 60, b / 60]), color: "#ffb26b",
    xLabel: "minutes", yLabel: "west (arcmin)", fmtTip: fmt(r.W, "west") });
  lineChart(box.querySelector("#c-dec"), { x: min, y: r.N.map((v) => v / 60), fit: [r.fit_dec[0], r.fit_dec[1] / 60],
    color: "#7cb6ff", xLabel: "minutes", yLabel: "north (arcmin)", fmtTip: fmt(r.N, "north") });
  barChart(box.querySelector("#c-decp"), { values: r.dec_pieces, colors: ["var(--north)", "var(--south)"], labels: ["north", "south"],
    unit: "″/min", xLabel: "minutes", yLabel: "″/min" });
  barChart(box.querySelector("#c-rap"), { values: r.ra_pieces, colors: ["var(--north)", "var(--south)"], labels: ["west (slow)", "east (fast)"],
    unit: "″/min", xLabel: "minutes", yLabel: "″/min", flag: lurchIdx });
  if (scroll) box.scrollIntoView({ behavior: "smooth" });
}

// ---------- 5. history ----------
function showView(name) {
  document.querySelectorAll(".tab").forEach((t) => t.classList.toggle("active", t.dataset.view === name));
  $("view-analyse").hidden = name !== "analyse";
  $("view-history").hidden = name !== "history";
  if (name === "history") loadHistory();
  scrollTo({ top: 0 });
}
document.querySelectorAll(".tab").forEach((t) => t.addEventListener("click", () => showView(t.dataset.view)));

let histKind = "all", histRuns = [];
document.querySelectorAll("#hist-filter button").forEach((b) => b.addEventListener("click", () => {
  histKind = b.dataset.kind;
  document.querySelectorAll("#hist-filter button").forEach((x) => x.classList.toggle("active", x === b));
  drawHistory();
}));

async function refreshCount() {
  const { runs } = await api("/api/history");
  $("hist-count").textContent = runs.length;
  $("hist-count").hidden = !runs.length;
  return runs;
}

async function loadHistory() {
  histRuns = await refreshCount();
  drawHistory();
}

function drawHistory() {
  const runs = histRuns.filter((r) => histKind === "all" || r.kind === histKind);
  const nOn = histRuns.filter((r) => r.kind === "on").length;
  $("hist-sub").textContent = histRuns.length
    ? `${nOn} tracking report${nOn === 1 ? "" : "s"} and ${histRuns.length - nOn} calibration${histRuns.length - nOn === 1 ? "" : "s"}, saved on this Mac.`
    : "Every finished run is saved on this Mac.";
  if (!runs.length) {
    $("hist-list").innerHTML = `<div class="empty">${histRuns.length ? "Nothing of this kind yet." : "No runs yet. Finished calibrations and reports will appear here."}</div>`;
    return;
  }
  let day = "", html = "";
  for (const r of runs) {
    const d = (r.when || "").split(" ").slice(0, 3).join(" ");           // night of the recording
    if (d !== day) { day = d; html += `<div class="hist-day">${d || "Unknown date"}</div>`; }
    const time = (r.when || "").split(" ")[3] || "";
    const star = r.star === "custom" ? "Custom star" : r.star;
    if (r.kind === "off") {
      html += `<div class="hist-row" data-id="${r.id}">
        <div class="hist-ico cal">${icon("compass", 20)}</div>
        <div><b>Calibration · ${star}</b><small>${time} · ${r.folder.split("/").pop()}</small></div>
        <div class="hide-sm"><span class="hist-num">West ${r.west.toFixed(1)}°</span><br><small>scale ${r.scale.toFixed(3)} ″/px</small></div>
        <div class="hide-sm"></div><div class="hide-sm"></div>
        <button class="hist-del" title="Delete this run" data-del="${r.id}">${icon("trash", 17)}</button></div>`;
    } else {
      const pv = polarVerdict({ dec: r.dec, dec_err: r.dec_err, polar: r.polar, dec_pieces: r.dec_pieces }, { ha: r.ha });
      const mv = motorVerdict({ motor: r.motor, motor_clean: null });
      html += `<div class="hist-row" data-id="${r.id}">
        <div class="hist-ico ${pv.level === "good" ? "good" : "warn"}">${icon(pv.level === "good" ? "check" : "alert", 20)}</div>
        <div><b>${star} · ${pv.head}</b><small>${time} · ${r.folder.split("/").pop()} · ${r.minutes} min · HA ${sgn(r.ha)}°</small></div>
        <div class="hide-sm"><span class="hist-num">${sgn(r.dec)}″/min</span><br><small>Dec drift</small></div>
        <div class="hide-sm"><span class="hist-num">${sgn(mv.m, 2)} %</span><br><small>motor · ${mv.word.split(" ·")[0].toLowerCase()}</small></div>
        <div class="hide-sm"><span class="hist-num">${r.lurches || "—"}</span><br><small>${r.lurches === 1 ? "lurch" : "lurches"}</small></div>
        <button class="hist-del" title="Delete this run" data-del="${r.id}">${icon("trash", 17)}</button></div>`;
    }
  }
  $("hist-list").innerHTML = html;
  $("hist-list").querySelectorAll(".hist-row").forEach((row) => row.addEventListener("click", () => openRun(row.dataset.id)));
  $("hist-list").querySelectorAll("[data-del]").forEach((b) => b.addEventListener("click", async (e) => {
    e.stopPropagation();
    if (!confirm("Delete this run from History? Its graphs and numbers will be gone.")) return;
    await api(`/api/job/${b.dataset.del}`, { method: "DELETE" });
    if ($("hist-report").dataset.id === b.dataset.del) $("hist-report").hidden = true;
    loadHistory();
  }));
}

async function openRun(id) {
  const j = await api(`/api/job/${id}`);
  const box = $("hist-report");
  box.hidden = false;
  box.dataset.id = id;
  document.querySelectorAll(".hist-row").forEach((r) => r.classList.toggle("open", r.dataset.id === id));
  if (j.kind === "off") { box.className = "card report fade-in"; showCalibration(j, true, box); }
  else showMeasurement(j, true, box);
  box.insertAdjacentHTML("afterbegin", `<button type="button" class="ghost-btn back-btn">← Back to list</button>`);
  box.querySelector(".back-btn").addEventListener("click", () => {
    box.hidden = true;
    document.querySelectorAll(".hist-row").forEach((r) => r.classList.remove("open"));
    scrollTo({ top: 0, behavior: "smooth" });
  });
}

// a link like #on=ab12cd34 shows that finished run again without re-running it (until the server restarts)
async function fromHash() {
  const h = location.hash.match(/^#history(?:=(\w+))?/);
  if (h) { showView("history"); if (h[1]) openRun(h[1]); return; }
  const m = location.hash.match(/^#(off|on)=(\w+)/);
  if (!m) return;
  const j = await api(`/api/job/${m[2]}`).catch(() => null);
  if (j && j.status === "done") (m[1] === "off" ? showCalibration : showMeasurement)(j, false);
}

refreshSite().catch(() => {});
refreshCount().catch(() => {});
loadFolders().then(fromHash).catch((e) => {
  document.querySelector("main").insertAdjacentHTML("afterbegin",
    `<div class="card error">StarLock's engine didn't start (${e.message}). Quit and reopen the app.</div>`);
});

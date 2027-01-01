// Everything the screens share, in one reactive object. Because it lives here (not inside a screen),
// a run keeps going and keeps its progress when you switch to History or Settings and back.
// `$state` makes it reactive: any component that reads a field redraws when that field changes.
import { api } from "./api.js";

export const app = $state({
  prefs: { theme: "amber", night: false },  // saved on disk by the engine (see /api/prefs)
  site: null,                               // { lat, lon, source } or null
  locState: "idle",                         // idle / searching / ok / denied / failed / unavailable
  auto: false,                              // true inside the app (macOS location available)
  siteDialog: false,
  folders: [],
  stars: [],
  historyCount: 0,
  step: 1,                                  // Analyse: 1 calibrate, 2 measure, 3 report
  forms: {
    off: { folder: "", star: "Sirius", every: 1, ra: "", dec: "" },
    on: { folder: "", star: "Sirius", every: 1, ra: "", dec: "" },
  },
  jobs: { off: null, on: null },            // the latest run of each kind (live while running)
  error: null,
});

// ---------- preferences ----------
export async function loadPrefs() {
  const p = await api("/api/prefs").catch(() => ({}));
  Object.assign(app.prefs, p);
}

export function savePrefs(patch) {
  Object.assign(app.prefs, patch);
  api("/api/prefs", { json: patch }).catch(() => {});
}

// ---------- location ----------
export async function refreshSite() {
  const d = await api("/api/site").catch(() => null);
  if (!d) return;
  app.site = d.site;
  app.locState = d.state;
  app.auto = d.auto;
  if (d.state === "searching" || (app.siteDialog && !d.site && d.state !== "unavailable")) {
    setTimeout(refreshSite, d.state === "searching" ? 1500 : 3000);   // keep listening for macOS
  }
  if (d.site && app.siteDialog && d.state === "ok" && d.site.source === "mac") app.siteDialog = false;  // macOS answered late
  if (!d.site && d.state !== "searching" && !app.siteDialog) app.siteDialog = true;
}

export async function detectAgain() {
  await api("/api/locate", { method: "POST" }).catch(() => {});
  app.locState = "searching";
  setTimeout(refreshSite, 800);
}

export async function saveManualSite(lat, lon) {
  await api("/api/site", { json: { lat, lon } });
  app.siteDialog = false;
  await refreshSite();
}

// ---------- folders & history count ----------
export async function loadFolders() {
  const d = await api("/api/folders");
  app.folders = d.folders;
  app.stars = d.stars;
  // sensible defaults: newest short clip for calibration, newest long run for the measurement
  if (!app.forms.off.folder) app.forms.off.folder = d.folders.find((f) => f.seconds < 150)?.name ?? "";
  if (!app.forms.on.folder) app.forms.on.folder = d.folders.find((f) => f.seconds >= 150)?.name ?? "";
}

export async function refreshCount() {
  const d = await api("/api/history").catch(() => ({ runs: [] }));
  app.historyCount = d.runs.length;
  return d.runs;
}

export async function pickFolder(kind) {
  const path = await window.pywebview?.api?.pick_folder();
  if (!path) return;
  await loadFolders();
  if (app.folders.some((f) => f.name === path)) app.forms[kind].folder = path;
  else app.error = "No DNG frames with a capture time were found in that folder (StarLock reads it from the EXIF or the file name).";
}

// ---------- runs ----------
export async function startRun(kind) {
  const f = app.forms[kind];
  const q = { kind, folder: f.folder, star: f.star, every: +f.every || 1 };
  if (f.star === "custom") { q.ra = +f.ra; q.dec = +f.dec; }
  if (kind === "on") {
    q.west = +app.prefs.west; q.scale = +app.prefs.scale;
    if (!isFinite(q.west) || !isFinite(q.scale) || !app.prefs.west) {
      app.jobs.on = { status: "error", error: "Run the calibration first, or type the west angle and plate scale." };
      return;
    }
  }
  app.jobs[kind] = { status: "starting", progress: 0, live: [], startedAt: Date.now(), request: q };
  try {
    const { id } = await api("/api/run", { json: q });
    poll(kind, id);
  } catch (e) {
    app.jobs[kind] = { status: "error", error: e.message };
  }
}

async function poll(kind, id) {
  const { startedAt = Date.now(), request } = app.jobs[kind] ?? {};
  for (;;) {
    let j;
    try { j = await api(`/api/job/${id}`); } catch (e) { app.jobs[kind] = { status: "error", error: e.message }; return; }
    app.jobs[kind] = { ...j, startedAt, request };   // keep what we asked for next to the server's view
    if (j.status === "done") {
      if (kind === "off") savePrefs({ west: +j.result.west.toFixed(1), scale: +j.result.scale20.toFixed(3) });
      else app.step = 3;
      refreshCount();
      return;
    }
    if (j.status === "error") return;
    await new Promise((r) => setTimeout(r, 1000));
  }
}

export const running = (kind) => ["starting", "running"].includes(app.jobs[kind]?.status);

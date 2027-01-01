<script>
  // Every finished run, grouped by night. Each night shows how the polar error changed from run to
  // run; click a run to reopen its full report.
  import { fly, slide } from "svelte/transition";
  import { flip } from "svelte/animate";
  import Icon from "../components/Icon.svelte";
  import CalibrationReport from "../components/CalibrationReport.svelte";
  import TrackingReport from "../components/TrackingReport.svelte";
  import { api } from "../lib/api.js";
  import { app, refreshCount } from "../lib/state.svelte.js";
  import { polarVerdict, motorVerdict } from "../lib/verdict.js";
  import { sgn, starName } from "../lib/format.js";
  let { id = null } = $props();

  let runs = $state([]), loaded = $state(false), kind = $state("all");
  let open = $state(null);          // the job shown when a run is clicked

  async function load() {
    runs = await refreshCount();
    loaded = true;
  }
  load();

  $effect(() => {
    if (id) api(`/api/job/${id}`).then((j) => (open = j)).catch(() => (open = null));
    else open = null;
  });

  // add the plain-language verdicts once, and group by the night the frames were recorded
  const rows = $derived(runs.map((r) => ({
    ...r,
    day: (r.when || "").split(" ").slice(0, 3).join(" ") || "Unknown date",
    time: (r.when || "").split(" ")[3] || "",
    pv: r.kind === "on" ? polarVerdict({ dec: r.dec, dec_err: r.dec_err, polar: r.polar, dec_pieces: r.dec_pieces }, { ha: r.ha }) : null,
    mv: r.kind === "on" ? motorVerdict({ motor: r.motor, motor_clean: null }) : null,
  })));
  const nights = $derived.by(() => {
    const out = [];
    for (const r of rows.filter((r) => kind === "all" || r.kind === kind)) {
      let n = out.at(-1);
      if (!n || n.day !== r.day) out.push((n = { day: r.day, runs: [] }));
      n.runs.push(r);
    }
    for (const n of out) {      // tiny per-night trend: polar error of each report, oldest first
      const pts = n.runs.filter((r) => r.kind === "on").reverse().map((r) => r.pv.deg);
      n.trend = pts.length >= 2 ? pts : null;
      n.mx = Math.max(1, ...pts);
    }
    return out;
  });
  const nOn = $derived(runs.filter((r) => r.kind === "on").length);

  async function del(ev, r) {
    ev.stopPropagation(); ev.preventDefault();
    if (!confirm("Delete this run from History? Its graphs and numbers will be gone.")) return;
    await api(`/api/job/${r.id}`, { method: "DELETE" });
    runs = runs.filter((x) => x.id !== r.id);
    app.historyCount = runs.length;
  }

</script>

{#if open}
  <div in:fly={{ x: 30, duration: 280 }}>
    <a class="btn ghost small back" href="#/history"><Icon name="back" size={15} /> History</a>
    <section class="card">
      {#if open.kind === "off"}<CalibrationReport job={open} onUse={() => { app.step = 2; location.hash = "#/analyse"; }} />
      {:else}<TrackingReport job={open} />{/if}
    </section>
  </div>
{:else}
  <header class="page-head">
    <div>
      <p class="eyebrow">History</p>
      <h1>Your nights under the sky</h1>
      <p class="muted">{runs.length ? `${nOn} tracking report${nOn === 1 ? "" : "s"} and ${runs.length - nOn} calibration${runs.length - nOn === 1 ? "" : "s"}, saved on this Mac.` : "Every finished run is saved on this Mac."}</p>
    </div>
    <div class="seg">
      {#each [["all", "All"], ["on", "Reports"], ["off", "Calibrations"]] as [k, label]}
        <button class={{ active: kind === k }} onclick={() => (kind = k)}>{label}</button>
      {/each}
    </div>
  </header>

  {#if loaded && !nights.length}
    <div class="card empty"><Icon name="history" size={32} /><h2>{runs.length ? "Nothing of this kind yet" : "No runs yet"}</h2>
      <p class="muted">Finished calibrations and reports will appear here.</p></div>
  {/if}

  {#each nights as night (night.day)}
    <section class="night" transition:slide={{ duration: 250 }}>
      <div class="night-head">
        <h3>{night.day}</h3>
        <span class="faint">{night.runs.length} run{night.runs.length === 1 ? "" : "s"}</span>
        {#if night.trend}
          <span class="trend" title="Polar error of each report that night, oldest first">
            <svg viewBox="0 0 {night.trend.length * 14} 24" width={night.trend.length * 14} height="24">
              <polyline points={night.trend.map((v, i) => `${i * 14 + 5},${22 - (v / night.mx) * 18}`).join(" ")} />
              {#each night.trend as v, i}<circle cx={i * 14 + 5} cy={22 - (v / night.mx) * 18} r="3" class={{ ok: v < 0.5 }} />{/each}
            </svg>
            <span class="faint">polar error {night.trend[0].toFixed(1)}° → {night.trend.at(-1).toFixed(1)}°</span>
          </span>
        {/if}
      </div>
      {#each night.runs as r (r.id)}
        <a class="row" href="#/history/{r.id}" animate:flip={{ duration: 250 }} out:fly={{ x: -30, duration: 200 }}>
          {#if r.kind === "off"}
            <span class="ico cal"><Icon name="compass" size={20} /></span>
            <span class="main"><b>Calibration · {starName(r.star)}</b><small>{r.time} · {r.folder.split("/").pop()}</small></span>
            <span class="stat"><b class="num">{r.west.toFixed(1)}°</b><small>west</small></span>
            <span class="stat"><b class="num">{r.scale.toFixed(3)}</b><small>″/px</small></span>
            <span class="stat hide-sm"></span>
          {:else}
            <span class="ico {r.pv.level === 'good' ? 'good' : 'warn'}"><Icon name={r.pv.level === "good" ? "check" : "alert"} size={20} /></span>
            <span class="main"><b>{starName(r.star)} · {r.pv.head}</b><small>{r.time} · {r.folder.split("/").pop()} · {r.minutes} min · HA {sgn(r.ha)}°</small></span>
            <span class="stat"><b class="num">{sgn(r.dec)}″</b><small>Dec /min</small></span>
            <span class="stat"><b class="num">{sgn(r.mv.m, 2)}%</b><small>motor</small></span>
            <span class="stat hide-sm"><b class="num">{r.lurches || "—"}</b><small>{r.lurches === 1 ? "lurch" : "lurches"}</small></span>
          {/if}
          <button class="del" title="Delete this run" onclick={(e) => del(e, r)}><Icon name="trash" size={16} /></button>
        </a>
      {/each}
    </section>
  {/each}
{/if}

<style>
  .page-head { display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; flex-wrap: wrap; margin-bottom: 22px; }
  .eyebrow { margin: 0 0 6px; font-size: 11.5px; letter-spacing: 2px; text-transform: uppercase; color: var(--accent); font-weight: 650; }
  h1 { font-size: clamp(26px, 3.2vw, 36px); letter-spacing: -1px; font-weight: 750; margin-bottom: 4px; }
  .page-head p { margin: 0; }
  .seg { display: flex; border: 1px solid var(--line-2); border-radius: 11px; overflow: hidden; background: var(--surface-2); }
  .seg button { border: 0; background: none; color: var(--muted); padding: 8px 15px; cursor: pointer; font-weight: 550; font-size: 13px; }
  .seg button + button { border-left: 1px solid var(--line-2); }
  .seg button.active { background: color-mix(in srgb, var(--accent) 14%, transparent); color: var(--text); }
  .night { margin-bottom: 22px; }
  .night-head { display: flex; align-items: center; gap: 12px; margin: 0 4px 10px; flex-wrap: wrap; }
  .night-head h3 { font-size: 13px; letter-spacing: 1px; text-transform: uppercase; color: var(--muted); }
  .trend { margin-left: auto; display: inline-flex; align-items: center; gap: 8px; font-size: 12px; }
  .trend polyline { fill: none; stroke: var(--faint); stroke-width: 1.5; }
  .trend circle { fill: var(--warn); } .trend circle.ok { fill: var(--good); }
  .row { display: grid; grid-template-columns: 42px 1.6fr 0.8fr 0.8fr 0.7fr 34px; gap: 14px; align-items: center; padding: 12px 14px; margin-bottom: 8px;
    border: 1px solid var(--line); border-radius: 13px; background: var(--surface); backdrop-filter: blur(12px); color: var(--text); text-decoration: none; transition: .18s; }
  .row:hover { border-color: var(--line-2); transform: translateX(3px); background: color-mix(in srgb, var(--accent) 5%, var(--surface)); }
  .ico { width: 42px; height: 42px; border-radius: 11px; display: grid; place-items: center; }
  .ico.good { background: color-mix(in srgb, var(--good) 15%, transparent); color: var(--good); }
  .ico.warn { background: color-mix(in srgb, var(--warn) 15%, transparent); color: var(--warn); }
  .ico.cal { background: color-mix(in srgb, var(--accent) 13%, transparent); color: var(--accent); }
  .main b, .stat b { display: block; font-size: 14.5px; }
  .main small, .stat small { color: var(--faint); font-size: 12px; }
  .del { border: 0; background: none; color: var(--faint); cursor: pointer; padding: 7px; border-radius: 8px; opacity: 0; transition: .15s; }
  .row:hover .del { opacity: 1; }
  .del:hover { color: var(--bad); background: color-mix(in srgb, var(--bad) 12%, transparent); }
  .back { margin-bottom: 14px; text-decoration: none; }
  .empty { text-align: center; padding: 50px 20px; display: flex; flex-direction: column; align-items: center; gap: 8px; color: var(--accent); }
  .empty h2 { color: var(--text); } .empty p { margin: 0; }
  @media (max-width: 900px) { .row { grid-template-columns: 42px 1fr 0.8fr 34px; } .stat:nth-of-type(n+2), .hide-sm { display: none; } }
</style>

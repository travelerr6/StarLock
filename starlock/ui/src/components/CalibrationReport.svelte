<script>
  import Icon from "./Icon.svelte";
  import CountUp from "./CountUp.svelte";
  import PathChart from "./PathChart.svelte";
  import { app, savePrefs } from "../lib/state.svelte.js";
  import { starName } from "../lib/format.js";
  let { job, onUse } = $props();
  const r = $derived(job.result);
  const north = $derived((((r.west - 90 + 180) % 360) + 360) % 360 - 180);
  let pick = $state("first");
  const chosenScale = $derived(pick === "first" ? r.scale20 : r.scale);
  function use() {
    savePrefs({ west: +r.west.toFixed(1), scale: +chosenScale.toFixed(3) });
    onUse?.();
  }
</script>

<div class="head">
  <h2>Calibration</h2>
  <div class="chips"><span class="chip">{job.folder.split("/").pop()}</span><span class="chip">{starName(job.star)}</span><span class="chip">{job.info.start}</span></div>
</div>

<div class="grid stagger">
  <div class="side">
    <div class="panel tile">
      <div class="lab"><Icon name="compass" size={16} /> West in the picture</div>
      <div class="big"><CountUp value={r.west} digits={1} /><small>°</small></div>
      <div class="muted">± {r.west_err.toFixed(2)}° · north at {north.toFixed(1)}°</div>
    </div>
    <div class="panel tile">
      <div class="lab"><Icon name="ruler" size={16} /> Plate scale</div>
      <label class={["pick", { on: pick === "first" }]}><input type="radio" bind:group={pick} value="first" />
        <span><b>{r.scale20.toFixed(3)} ″/px</b><small>First 20 s · recommended</small></span></label>
      <label class={["pick", { on: pick === "whole" }]}><input type="radio" bind:group={pick} value="whole" />
        <span>{r.scale.toFixed(3)} ″/px<small>Whole clip · bent by lens distortion</small></span></label>
    </div>
    <button class="btn primary" onclick={use}>Use for the measurement <Icon name="arrow" size={16} /></button>
  </div>
  <div class="panel">
    <div class="ph"><h3>Star path, motor off</h3><span class="muted small">each dot is one frame</span></div>
    <PathChart x={r.x} y={r.y} west={r.west} />
    <p class="faint small">The picture is rotated 180° by the Newtonian, not mirrored, so north is west turned 90° counter-clockwise.</p>
  </div>
</div>

<style>
  .head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
  .head h2 { font-size: 20px; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .grid { display: grid; grid-template-columns: 290px 1fr; gap: 16px; align-items: start; }
  .side { display: flex; flex-direction: column; gap: 14px; }
  .lab { display: flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 650; letter-spacing: .6px; text-transform: uppercase; color: var(--muted); }
  .lab :global(svg) { color: var(--accent); }
  .big { font-size: 34px; font-weight: 750; letter-spacing: -1px; margin: 6px 0 2px; }
  .big small { font-size: 16px; color: var(--muted); }
  .pick { display: flex; align-items: center; gap: 10px; padding: 10px 12px; border: 1px solid var(--line); border-radius: 10px; margin-top: 8px; cursor: pointer; transition: .15s; }
  .pick.on { border-color: var(--accent); background: color-mix(in srgb, var(--accent) 8%, transparent); }
  .pick input { accent-color: var(--accent); }
  .pick small { display: block; color: var(--faint); font-size: 12px; }
  .ph { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; }
  h3 { font-size: 14.5px; }
  .small { font-size: 12.5px; }
  p { margin: 6px 0 0; }
  @media (max-width: 980px) { .grid { grid-template-columns: 1fr; } }
</style>

<script>
  // The inputs for one run. kind "off" = calibration clip, "on" = motor-on measurement.
  import Icon from "./Icon.svelte";
  import { app, startRun, pickFolder, running, savePrefs } from "../lib/state.svelte.js";
  let { kind } = $props();
  const f = $derived(app.forms[kind]);
  const busy = $derived(running(kind));
  const inApp = typeof window !== "undefined" && !!window.pywebview;
  const chosen = $derived(app.folders.find((x) => x.name === f.folder));
</script>

<div class="form">
  <label class="field wide">Frames folder
    <span class="with-btn">
      <select class="input" bind:value={app.forms[kind].folder}>
        {#each app.folders as fo}<option value={fo.name}>{fo.label} · {fo.start} · {fo.n} frames</option>{/each}
      </select>
      {#if inApp}<button type="button" class="btn ghost small" onclick={() => pickFolder(kind)}><Icon name="folder" size={15} /> Choose…</button>{/if}
    </span>
    {#if chosen}<span class="hint">{chosen.n} frames over {Math.round(chosen.seconds / 6) / 10} min, recorded {chosen.start}</span>{/if}
  </label>
  <label class="field">Star
    <select class="input" bind:value={app.forms[kind].star}>
      {#each app.stars as s}<option>{s}</option>{/each}
      <option value="custom">Other (RA/Dec)…</option>
    </select>
  </label>
  <label class="field">Every Nth frame
    <input class="input" type="number" min="1" bind:value={app.forms[kind].every} title="2 = twice as fast, slightly noisier" />
  </label>
  {#if f.star === "custom"}
    <label class="field">RA <span class="unit-in"><input class="input" type="number" step="0.001" bind:value={app.forms[kind].ra} /><i>°</i></span></label>
    <label class="field">Dec <span class="unit-in"><input class="input" type="number" step="0.001" bind:value={app.forms[kind].dec} /><i>°</i></span></label>
  {/if}
  {#if kind === "on"}
    <label class="field">West angle <span class="unit-in">
      <input class="input" type="number" step="0.1" value={app.prefs.west ?? ""} onchange={(e) => savePrefs({ west: +e.currentTarget.value })} /><i>°</i></span></label>
    <label class="field">Plate scale <span class="unit-in">
      <input class="input" type="number" step="0.001" value={app.prefs.scale ?? ""} onchange={(e) => savePrefs({ scale: +e.currentTarget.value })} /><i>″/px</i></span></label>
  {/if}
</div>

<button class="btn primary go" disabled={busy || !f.folder} onclick={() => startRun(kind)}>
  {#if busy}<span class="spinner"></span> Measuring…{:else}<Icon name="play" size={15} /> {kind === "off" ? "Run calibration" : "Run measurement"}{/if}
</button>

<style>
  .form { display: grid; grid-template-columns: 1fr 1fr; gap: 14px 16px; }
  .wide { grid-column: 1 / -1; }
  .with-btn { display: flex; gap: 8px; }
  .with-btn select { flex: 1; min-width: 0; }
  .hint { color: var(--faint); font-size: 12px; font-weight: 400; }
  .go { margin-top: 20px; width: 100%; padding: 13px; font-size: 15px; }
  .spinner { width: 15px; height: 15px; border: 2px solid currentColor; border-right-color: transparent; border-radius: 50%; animation: spin .8s linear infinite; }
</style>

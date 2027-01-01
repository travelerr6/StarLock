<script>
  // Only appears when the location couldn't be found automatically (or when asked from Settings).
  import { app, detectAgain, saveManualSite } from "../lib/state.svelte.js";
  let dlg;
  let lat = $state(""), lon = $state(""), err = $state("");

  $effect(() => {
    if (app.siteDialog && !dlg.open) { lat = app.site?.lat ?? ""; lon = app.site?.lon ?? ""; err = ""; dlg.showModal(); }
    if (!app.siteDialog && dlg.open) dlg.close();
  });

  const why = $derived(
    app.locState === "unavailable" ? "Automatic location only works in the built StarLock.app (macOS doesn't answer a plain Python run). Type it in once; it's remembered."
    : app.locState === "denied" ? "StarLock isn't allowed to use Location Services. Allow it in System Settings → Privacy & Security → Location Services, then click Detect. Or type it in."
    : app.locState === "failed" ? "macOS couldn't find the location just now (no Wi-Fi?). Try Detect again, or type it in."
    : "StarLock finds this automatically from Location Services. You can also type it in.");

  async function save(e) {
    e.preventDefault();
    try { await saveManualSite(+lat, +lon); } catch (x) { err = x.message; }
  }
</script>

<dialog bind:this={dlg} oncancel={(e) => { if (!app.site) e.preventDefault(); else app.siteDialog = false; }}>
  <form onsubmit={save}>
    <h3>Observing location</h3>
    <p>{why}</p>
    <div class="row">
      <label class="field">Latitude <span class="unit-in"><input class="input" type="number" step="0.01" min="-90" max="90" required placeholder="e.g. 51.48" bind:value={lat} /><i>° N</i></span></label>
      <label class="field">Longitude <span class="unit-in"><input class="input" type="number" step="0.01" min="-180" max="180" required placeholder="e.g. -0.01" bind:value={lon} /><i>° E</i></span></label>
    </div>
    <p class="note">South and west are negative. Saved only on this Mac.</p>
    {#if err}<div class="error">{err}</div>{/if}
    <div class="btns">
      {#if app.auto && app.locState !== "unavailable"}<button type="button" class="btn ghost small" onclick={() => { app.siteDialog = false; detectAgain(); }}>Detect</button>{/if}
      {#if app.site}<button type="button" class="btn ghost small" onclick={() => (app.siteDialog = false)}>Cancel</button>{/if}
      <button class="btn primary small">Save</button>
    </div>
  </form>
</dialog>

<style>
  dialog { border: 1px solid var(--line-2); border-radius: var(--radius); background: var(--bg1); color: var(--text); padding: 24px; width: min(440px, 92vw); box-shadow: 0 30px 80px rgba(0,0,0,.7); }
  dialog::backdrop { background: rgba(0,0,0,.65); backdrop-filter: blur(4px); }
  h3 { font-size: 18px; margin-bottom: 6px; }
  p { margin: 0 0 16px; color: var(--muted); }
  .row { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
  .note { margin: 10px 0 0; font-size: 12.5px; color: var(--faint); }
  .btns { display: flex; justify-content: flex-end; gap: 10px; margin-top: 18px; }
  .error { margin-top: 10px; }
</style>

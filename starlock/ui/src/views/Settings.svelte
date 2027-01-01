<script>
  import Icon from "../components/Icon.svelte";
  import { app, savePrefs, detectAgain } from "../lib/state.svelte.js";
  import { THEMES } from "../lib/themes.js";
  import { fmtSite, SOURCE } from "../lib/format.js";
  import { api } from "../lib/api.js";
  let about = $state(null);
  api("/api/about").then((a) => (about = a)).catch(() => {});
  const stateText = { searching: "Finding your location…", denied: "Location Services is off for StarLock", failed: "Couldn't get a fix just now",
    unavailable: "Automatic location needs the built app", ok: "Up to date", idle: "" };
</script>

<header class="page-head">
  <p class="eyebrow">Settings</p>
  <h1>Make it yours</h1>
</header>

<section class="card block">
  <h2>Theme</h2>
  <p class="muted">Changes the whole app instantly.</p>
  <div class="themes">
    {#each THEMES as t}
      <button class={["theme", { on: (app.prefs.theme ?? "amber") === t.id }]} onclick={() => savePrefs({ theme: t.id })}>
        <span class="preview" style:background={t.swatch[0]}>
          <span class="sky"></span>
          <span class="bar" style:background={t.swatch[1]}></span>
          <span class="bar short" style:background={t.swatch[3]}></span>
          <span class="blob" style:background="radial-gradient(circle at 30% 30%, {t.swatch[1]}, {t.swatch[2]})"></span>
        </span>
        <span class="name"><b>{t.name}</b>{#if (app.prefs.theme ?? "amber") === t.id}<Icon name="check" size={15} />{/if}</span>
        <small>{t.blurb}</small>
      </button>
    {/each}
  </div>
</section>

<section class="card block">
  <div class="line">
    <div><h2>Night mode</h2><p class="muted">Turns everything deep red, so your eyes stay dark-adapted at the telescope.</p></div>
    <button class={["toggle", { on: app.prefs.night }]} aria-label="Night mode" onclick={() => savePrefs({ night: !app.prefs.night })}><span></span></button>
  </div>
</section>

<section class="card block">
  <h2>Observing location</h2>
  <p class="muted">Found automatically: from GPS in your frames if the camera saved it, otherwise from the Mac's Location Services. It never leaves this Mac.</p>
  <div class="loc">
    <Icon name="pin" size={20} />
    <div>
      <b class="num">{app.site ? fmtSite(app.site) : "Not set"}</b>
      <small class="muted">{app.site ? SOURCE[app.site.source] ?? app.site.source : ""}{app.site && stateText[app.locState] ? " · " : ""}{stateText[app.locState]}</small>
    </div>
    <div class="btns">
      {#if app.auto && app.locState !== "unavailable"}<button class="btn ghost small" onclick={detectAgain}><Icon name="locate" size={15} /> Detect again</button>{/if}
      <button class="btn ghost small" onclick={() => (app.siteDialog = true)}>Set manually</button>
    </div>
  </div>
</section>

<section class="card block about">
  <h2>About</h2>
  <p class="muted">StarLock {about?.version ?? ""} · free software under the GNU GPL v3 ·
    <a href="https://github.com/travelerr6/StarLock" target="_blank" rel="noreferrer">github.com/travelerr6/StarLock</a></p>
  {#if about?.data}<p class="faint">Runs and settings are kept in <code>{about.data}</code></p>{/if}
</section>

<style>
  .page-head { margin-bottom: 22px; }
  .eyebrow { margin: 0 0 6px; font-size: 11.5px; letter-spacing: 2px; text-transform: uppercase; color: var(--accent); font-weight: 650; }
  h1 { font-size: clamp(26px, 3.2vw, 36px); letter-spacing: -1px; font-weight: 750; }
  .block { margin-bottom: 16px; }
  .block h2 { font-size: 17px; margin-bottom: 4px; }
  .block p { margin: 0; }
  .themes { display: grid; grid-template-columns: repeat(4, 1fr); gap: 14px; margin-top: 16px; }
  .theme { display: flex; flex-direction: column; gap: 8px; text-align: left; padding: 10px; border-radius: 14px; border: 1px solid var(--line); background: var(--surface-2); cursor: pointer; transition: .2s; }
  .theme:hover { border-color: var(--line-2); transform: translateY(-2px); }
  .theme.on { border-color: var(--accent); box-shadow: 0 0 0 3px color-mix(in srgb, var(--accent) 20%, transparent); }
  .preview { position: relative; height: 92px; border-radius: 10px; overflow: hidden; display: block; }
  .sky { position: absolute; inset: 0; background-image: radial-gradient(1px 1px at 20% 30%, #fff8, transparent), radial-gradient(1px 1px at 70% 20%, #fff9, transparent),
    radial-gradient(1.5px 1.5px at 40% 70%, #fff7, transparent), radial-gradient(1px 1px at 85% 65%, #fff8, transparent); }
  .bar { position: absolute; left: 12px; bottom: 30px; height: 7px; width: 55%; border-radius: 99px; }
  .bar.short { bottom: 16px; width: 32%; opacity: .9; }
  .blob { position: absolute; right: 12px; top: 12px; width: 30px; height: 30px; border-radius: 50%; }
  .name { display: flex; justify-content: space-between; align-items: center; font-size: 13.5px; color: var(--text); }
  .name :global(svg) { color: var(--accent); }
  .theme small { color: var(--faint); font-size: 12px; line-height: 1.4; }
  .line { display: flex; justify-content: space-between; align-items: center; gap: 20px; }
  .toggle { flex: none; width: 50px; height: 28px; border-radius: 99px; border: 1px solid var(--line-2); background: var(--surface-2); position: relative; cursor: pointer; transition: .2s; }
  .toggle span { position: absolute; top: 3px; left: 3px; width: 20px; height: 20px; border-radius: 50%; background: var(--text); transition: .2s; }
  .toggle.on { background: #a32a2a; border-color: #c33; } .toggle.on span { left: 25px; }
  .loc { display: flex; align-items: center; gap: 14px; margin-top: 16px; padding: 14px; border: 1px solid var(--line); border-radius: 12px; background: rgba(0,0,0,.2); }
  .loc :global(svg) { color: var(--accent); flex: none; }
  .loc b { display: block; font-size: 15px; }
  .btns { margin-left: auto; display: flex; gap: 8px; }
  .about p + p { margin-top: 6px; font-size: 12.5px; }
  @media (max-width: 1000px) { .themes { grid-template-columns: 1fr 1fr; } .loc { flex-wrap: wrap; } .btns { margin-left: 0; } }
</style>

<script>
  import Icon from "./Icon.svelte";
  import Logo from "./Logo.svelte";
  import { app, savePrefs, running } from "../lib/state.svelte.js";
  import { fmtSite } from "../lib/format.js";
  let { view } = $props();
  const busy = $derived(running("off") || running("on"));
  const items = [
    { id: "analyse", label: "Analyse", icon: "scope" },
    { id: "history", label: "History", icon: "history" },
    { id: "settings", label: "Settings", icon: "settings" },
  ];
</script>

<aside>
  <div class="brand"><Logo size={28} /><span>Star<b>Lock</b></span></div>

  <nav>
    {#each items as it}
      <a href="#/{it.id}" class={{ active: view === it.id }}>
        <Icon name={it.icon} size={18} /> <span>{it.label}</span>
        {#if it.id === "history" && app.historyCount}<em class="count">{app.historyCount}</em>{/if}
        {#if it.id === "analyse" && busy}<em class="live" title="A run is in progress"></em>{/if}
      </a>
    {/each}
  </nav>

  <div class="bottom">
    <a class="loc" href="#/settings" title="Observing location">
      <Icon name="pin" size={15} />
      {#if app.site}<span>{fmtSite(app.site)}</span>
      {:else if app.locState === "searching"}<span class="searching">Finding location…</span>
      {:else}<span class="needs">Set location</span>{/if}
    </a>
    <button class={["night", { on: app.prefs.night }]} onclick={() => savePrefs({ night: !app.prefs.night })} title="Red light keeps your eyes dark-adapted">
      <Icon name="moon" size={15} /> Night mode
    </button>
  </div>
</aside>

<style>
  aside { position: sticky; top: 0; height: 100vh; width: 228px; flex: none; display: flex; flex-direction: column; gap: 22px;
    padding: 22px 14px; border-right: 1px solid var(--line); background: color-mix(in srgb, var(--bg0) 55%, transparent); backdrop-filter: blur(16px); }
  .brand { display: flex; align-items: center; gap: 10px; font-size: 19px; padding: 0 10px; }
  .brand b { color: var(--accent); }
  nav { display: flex; flex-direction: column; gap: 3px; }
  nav a { position: relative; display: flex; align-items: center; gap: 11px; padding: 10px 12px; border-radius: 10px;
    color: var(--muted); text-decoration: none; font-weight: 550; transition: background .15s, color .15s; }
  nav a:hover { color: var(--text); background: var(--surface-2); }
  nav a.active { color: var(--text); background: color-mix(in srgb, var(--accent) 13%, transparent); }
  nav a.active::before { content: ""; position: absolute; left: -14px; top: 9px; bottom: 9px; width: 3px; border-radius: 0 3px 3px 0; background: var(--accent); }
  .count { margin-left: auto; font-style: normal; font-size: 11px; padding: 1px 8px; border-radius: 99px; background: var(--surface-2); border: 1px solid var(--line); color: var(--muted); }
  .live { margin-left: auto; width: 8px; height: 8px; border-radius: 50%; background: var(--accent); animation: pulse 1.2s infinite; }
  .bottom { margin-top: auto; display: flex; flex-direction: column; gap: 8px; }
  .loc, .night { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); padding: 8px 10px;
    border-radius: 10px; border: 1px solid var(--line); background: var(--surface-2); text-decoration: none; cursor: pointer; text-align: left; }
  .loc:hover, .night:hover { color: var(--text); border-color: var(--line-2); }
  .needs { color: var(--warn); } .searching { animation: pulse 1.4s infinite; }
  .night.on { color: #ff8a8a; border-color: #803030; background: rgba(160, 30, 30, .2); }
  @media (max-width: 900px) { aside { width: 72px; } .brand span, nav a span, .loc span, .night { display: none; } nav a { justify-content: center; } .count { display: none; } }
</style>

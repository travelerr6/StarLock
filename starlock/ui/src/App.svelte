<script>
  // The app shell: animated sky, sidebar, and whichever screen the address (#/analyse, #/history,
  // #/history/<id>, #/settings) points to. Screens fade/slide in when you switch.
  import { onMount } from "svelte";
  import { fly } from "svelte/transition";
  import Sky from "./components/Sky.svelte";
  import Sidebar from "./components/Sidebar.svelte";
  import Tooltip from "./components/Tooltip.svelte";
  import LocationDialog from "./components/LocationDialog.svelte";
  import Analyse from "./views/Analyse.svelte";
  import History from "./views/History.svelte";
  import Settings from "./views/Settings.svelte";
  import { app, loadPrefs, refreshSite, loadFolders, refreshCount } from "./lib/state.svelte.js";

  const parse = () => {
    const [, view = "analyse", id = null] = location.hash.replace(/^#\/?/, "").split("/").reduce((a, p) => [...a, p], [""]);
    return { view: ["analyse", "history", "settings"].includes(view) ? view : "analyse", id };
  };
  let route = $state(parse());

  onMount(() => {
    const onHash = () => { route = parse(); document.querySelector(".content")?.scrollTo({ top: 0 }); };
    addEventListener("hashchange", onHash);
    loadPrefs();
    refreshSite();
    refreshCount();
    loadFolders().catch((e) => (app.error = `StarLock's engine didn't answer (${e.message}). Quit and reopen the app.`));
    return () => removeEventListener("hashchange", onHash);
  });

  // theme and night mode follow the saved preferences
  $effect(() => { document.documentElement.dataset.theme = app.prefs.theme || "amber"; });
  $effect(() => { document.body.classList.toggle("night", !!app.prefs.night); });
</script>

<Sky />
<div class="shell">
  <Sidebar view={route.view} />
  <main class="content">
    {#if app.error}
      <div class="error top-error">{app.error} <button class="x" onclick={() => (app.error = null)}>×</button></div>
    {/if}
    {#key route.view + (route.id ?? "")}
      <div class="view" in:fly={{ y: 14, duration: 280 }}>
        {#if route.view === "history"}<History id={route.id} />
        {:else if route.view === "settings"}<Settings />
        {:else}<Analyse />{/if}
      </div>
    {/key}
    <footer>StarLock · runs on this Mac · your frames never leave it</footer>
  </main>
</div>
<LocationDialog />
<Tooltip />

<style>
  .shell { display: flex; min-height: 100vh; }
  .content { flex: 1; min-width: 0; height: 100vh; overflow-y: auto; padding: 34px clamp(18px, 3.5vw, 48px) 20px; }
  .view { max-width: 1180px; margin: 0 auto; }
  footer { max-width: 1180px; margin: 30px auto 0; text-align: center; color: var(--faint); font-size: 12px; }
  .top-error { max-width: 1180px; margin: 0 auto 16px; display: flex; justify-content: space-between; align-items: center; }
  .x { background: none; border: 0; cursor: pointer; font-size: 18px; color: inherit; }
</style>

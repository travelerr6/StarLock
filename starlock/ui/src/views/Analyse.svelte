<script>
  // New analysis: a guided three-step flow. Each step slides in; runs keep going if you leave.
  import { fly } from "svelte/transition";
  import Icon from "../components/Icon.svelte";
  import RunForm from "../components/RunForm.svelte";
  import JobProgress from "../components/JobProgress.svelte";
  import CalibrationReport from "../components/CalibrationReport.svelte";
  import TrackingReport from "../components/TrackingReport.svelte";
  import { app, running } from "../lib/state.svelte.js";

  const steps = [
    { n: 1, title: "Calibrate", sub: "Motor off · 30–60 s" },
    { n: 2, title: "Measure", sub: "Motor on · 10–20 min" },
    { n: 3, title: "Report", sub: "What to adjust" },
  ];
  const done = (n) => (n === 1 ? app.jobs.off?.status === "done" || !!app.prefs.west : n === 2 ? app.jobs.on?.status === "done" : false);
  let dir = $state(1);
  function go(n) { dir = n > app.step ? 1 : -1; app.step = n; }
</script>

<header class="page-head">
  <div>
    <p class="eyebrow">New analysis</p>
    <h1>Lock your stars in place.</h1>
  </div>
</header>

<ol class="stepper">
  {#each steps as s}
    <li>
      <button class={{ active: app.step === s.n, done: done(s.n) }} onclick={() => go(s.n)}>
        <span class="dot">{#if done(s.n) && app.step !== s.n}<Icon name="check" size={14} />{:else}{s.n}{/if}</span>
        <span class="txt"><b>{s.title}</b><small>{s.sub}</small></span>
        {#if (s.n === 1 && running("off")) || (s.n === 2 && running("on"))}<span class="busy"></span>{/if}
      </button>
    </li>
  {/each}
</ol>

{#key app.step}
  <div class="stage" in:fly={{ x: 40 * dir, duration: 320, delay: 60 }}>
    {#if app.step === 1}
      <section class="card">
        <div class="intro"><span class="badge">1</span><div><h2>Calibrate</h2>
          <p>Switch the RA motor <b>off</b> and record 30–60 s of a bright star. It drifts exactly west, so StarLock learns which way west points in your picture and how big one pixel is on the sky.</p></div></div>
        <RunForm kind="off" />
        <JobProgress kind="off" />
      </section>
      {#if app.jobs.off?.status === "done"}
        <section class="card"><CalibrationReport job={app.jobs.off} onUse={() => go(2)} /></section>
      {/if}
    {:else if app.step === 2}
      <section class="card">
        <div class="intro"><span class="badge">2</span><div><h2>Measure</h2>
          <p>Motor <b>on</b>, same star, 10–20 minutes. North–south drift shows the polar-alignment error; east–west drift shows the motor speed and any worm lurch.</p></div></div>
        {#if !app.prefs.west}<div class="warn-note"><Icon name="alert" size={16} /> No calibration yet: run step 1 first, or type the west angle and plate scale.</div>{/if}
        <RunForm kind="on" />
        <JobProgress kind="on" />
      </section>
    {:else}
      {#if app.jobs.on?.status === "done"}
        <section class="card"><TrackingReport job={app.jobs.on} /></section>
      {:else}
        <section class="card empty">
          <Icon name="sparkle" size={34} />
          <h2>No report yet</h2>
          <p class="muted">{running("on") ? "The measurement is running: the report appears here when it's done." : "Run a measurement in step 2, or open an earlier one from History."}</p>
          <div class="row"><button class="btn ghost" onclick={() => go(2)}>Go to Measure</button><a class="btn ghost" href="#/history">Open History</a></div>
        </section>
      {/if}
    {/if}
  </div>
{/key}

<style>
  .page-head { margin-bottom: 22px; }
  .eyebrow { margin: 0 0 6px; font-size: 11.5px; letter-spacing: 2px; text-transform: uppercase; color: var(--accent); font-weight: 650; }
  h1 { font-size: clamp(28px, 3.6vw, 40px); letter-spacing: -1px; font-weight: 750; }
  .stepper { list-style: none; padding: 0; margin: 0 0 20px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }
  .stepper button { position: relative; width: 100%; display: flex; align-items: center; gap: 12px; padding: 12px 14px; border-radius: 13px; cursor: pointer;
    border: 1px solid var(--line); background: var(--surface-2); text-align: left; transition: .2s; }
  .stepper button:hover { border-color: var(--line-2); }
  .stepper button.active { border-color: color-mix(in srgb, var(--accent) 60%, transparent); background: color-mix(in srgb, var(--accent) 9%, transparent); }
  .dot { flex: none; display: grid; place-items: center; width: 28px; height: 28px; border-radius: 50%; font-size: 13px; font-weight: 700; border: 1px solid var(--line-2); color: var(--muted); }
  .active .dot { background: var(--accent); color: var(--ink); border: 0; }
  .done:not(.active) .dot { background: var(--good); color: var(--bg0); border: 0; }
  .txt small { display: block; color: var(--faint); font-size: 12px; }
  .busy { position: absolute; right: 12px; width: 8px; height: 8px; border-radius: 50%; background: var(--accent); animation: pulse 1.2s infinite; }
  .stage { display: flex; flex-direction: column; gap: 18px; }
  .intro { display: flex; gap: 14px; margin-bottom: 20px; }
  .intro h2 { font-size: 19px; margin-bottom: 4px; }
  .intro p { margin: 0; color: var(--muted); max-width: 720px; }
  .intro b { color: var(--text); }
  .badge { flex: none; display: grid; place-items: center; width: 36px; height: 36px; border-radius: 11px; font-weight: 750; background: var(--accent); color: var(--ink); }
  .warn-note { display: flex; gap: 8px; align-items: center; color: var(--warn); font-size: 13px; margin: -6px 0 16px; }
  .empty { text-align: center; padding: 50px 20px; display: flex; flex-direction: column; align-items: center; gap: 10px; color: var(--accent); }
  .empty h2 { color: var(--text); }
  .empty p { margin: 0; }
  .row { display: flex; gap: 10px; margin-top: 8px; }
  .row a { text-decoration: none; }
  @media (max-width: 760px) { .stepper { grid-template-columns: 1fr; } }
</style>

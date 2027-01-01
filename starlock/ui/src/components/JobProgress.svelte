<script>
  // A run in progress: progress bar, time left, and the star's path drawn live as drift.py reports it.
  import { onMount } from "svelte";
  import { fly } from "svelte/transition";
  import PathChart from "./PathChart.svelte";
  import LineChart from "./LineChart.svelte";
  import { app } from "../lib/state.svelte.js";
  import { sgn, mmss, starName } from "../lib/format.js";
  let { kind } = $props();

  const job = $derived(app.jobs[kind]);
  let now = $state(Date.now());
  onMount(() => { const t = setInterval(() => (now = Date.now()), 500); return () => clearInterval(t); });

  const secs = $derived(job ? (now - job.startedAt) / 1000 : 0);
  const p = $derived(job?.progress ?? 0);
  const eta = $derived(p > 0.05 && p < 1 ? mmss((secs / p) * (1 - p)) : null);
  const live = $derived(job?.live ?? []);

  // motor-on: turn the live camera x/y into sky directions (arcmin), with the calibration
  const sky = $derived.by(() => {
    const west = +(job?.west ?? job?.request?.west), scale = +(job?.scale ?? job?.request?.scale);
    if (kind !== "on" || !isFinite(west) || !isFinite(scale)) return null;
    const a = (west * Math.PI) / 180, s = scale / 60;
    return {
      i: live.map((q) => q[0]),
      W: live.map((q) => (q[1] * Math.cos(a) + q[2] * Math.sin(a)) * s),
      N: live.map((q) => (q[1] * Math.sin(a) - q[2] * Math.cos(a)) * s),
    };
  });
</script>

{#if job && ["starting", "running"].includes(job.status)}
  <div class="prog" transition:fly={{ y: 10, duration: 250 }}>
    <div class="top">
      <span><b class="num">{p > 0 ? Math.round(p * 100) + "%" : "Loading frames"}</b> · {mmss(secs)}{#if eta} · about {eta} left{/if}</span>
      {#if job.info}<span class="muted">{starName(job.request?.star ?? job.star)} · HA {sgn(job.info.ha)}° ({job.info.target}) · alt {job.info.alt.toFixed(0)}°</span>{/if}
    </div>
    <div class="bar"><div class="fill" style:width="{Math.max(3, p * 100)}%"></div></div>

    {#if live.length >= 2}
      <div class="live">
        {#if kind === "off"}
          <div class="lbl"><span class="dot"></span> Star path so far (pixels)</div>
          <PathChart x={live.map((q) => q[1])} y={live.map((q) => q[2])} west={null} live />
        {:else if sky}
          <div class="two">
            <div><div class="lbl"><span class="dot"></span> North–south so far (arcmin)</div>
              <LineChart x={sky.i} y={sky.N} color="var(--s2)" height={150} xLabel="frame" animate={false} tipText={(i) => [`frame ${sky.i[i]}`, `${sgn(sky.N[i], 2)}′ north`]} /></div>
            <div><div class="lbl"><span class="dot"></span> East–west so far (arcmin)</div>
              <LineChart x={sky.i} y={sky.W} color="var(--s1)" height={150} xLabel="frame" animate={false} tipText={(i) => [`frame ${sky.i[i]}`, `${sgn(sky.W[i], 2)}′ west`]} /></div>
          </div>
        {/if}
      </div>
    {/if}
  </div>
{:else if job?.status === "error"}
  <div class="error" transition:fly={{ y: 10, duration: 250 }}>
    drift.py stopped: {job.error}
    {#if job.log?.length}<details><summary>Full output</summary><pre>{job.log.join("\n")}</pre></details>{/if}
  </div>
{/if}

<style>
  .prog { margin-top: 18px; }
  .top { display: flex; justify-content: space-between; gap: 12px; flex-wrap: wrap; font-size: 13px; color: var(--muted); margin-bottom: 8px; }
  .top b { color: var(--text); }
  .bar { height: 6px; border-radius: 99px; background: rgba(255,255,255,.07); overflow: hidden; }
  .fill { height: 100%; border-radius: 99px; transition: width .6s; background: linear-gradient(90deg, var(--accent), var(--accent-2), var(--accent));
    background-size: 200% 100%; animation: sweep 1.6s linear infinite; }
  @keyframes sweep { to { background-position: -200% 0; } }
  .live { margin-top: 16px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
  .lbl { display: flex; align-items: center; gap: 8px; font-size: 12px; color: var(--muted); margin-bottom: 4px; }
  .dot { width: 7px; height: 7px; border-radius: 50%; background: var(--accent); animation: pulse 1.2s infinite; }
  .error { margin-top: 16px; }
  @media (max-width: 900px) { .two { grid-template-columns: 1fr; } }
</style>

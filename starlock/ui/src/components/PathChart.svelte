<script>
  // Where the star went across the picture (x right, y down, equal scale on both axes),
  // with a compass showing the measured west and the north it implies.
  import { range, ticks } from "../lib/chart.js";
  let { x, y, west, live = false } = $props();

  let W = $state(500);
  const H = 260, m = { l: 46, r: 12, t: 12, b: 34 };
  const xr = $derived(range(x, 0.15)), yr = $derived(range(y, 0.15));
  const k = $derived(Math.min((W - m.l - m.r) / (xr[1] - xr[0]), (H - m.t - m.b) / (yr[1] - yr[0])));
  const cx = $derived((xr[0] + xr[1]) / 2), cy = $derived((yr[0] + yr[1]) / 2);
  const xs = $derived((v) => (m.l + W - m.r) / 2 + (v - cx) * k);
  const ys = $derived((v) => (m.t + H - m.b) / 2 + (v - cy) * k);
  const xv = $derived([cx - (W - m.l - m.r) / 2 / k, cx + (W - m.l - m.r) / 2 / k]);
  const yv = $derived([cy - (H - m.t - m.b) / 2 / k, cy + (H - m.t - m.b) / 2 / k]);
  const d = $derived(x.map((v, i) => `${i ? "L" : "M"}${xs(v).toFixed(1)},${ys(y[i]).toFixed(1)}`).join(""));
  const C = $derived([W - m.r - 52, m.t + 52]);
  const w = $derived(dir(west, 32)), n = $derived(dir(west - 90, 32)), wl = $derived(dir(west, 42)), nl = $derived(dir(west - 90, 42));
  function dir(deg, L) { return  [C[0] + L * Math.cos((deg * Math.PI) / 180), C[1] + L * Math.sin((deg * Math.PI) / 180)]; }
</script>

<div bind:clientWidth={W}>
  <svg viewBox="0 0 {W} {H}" width="100%" height={H} class="chart">
    <defs>
      <marker id="ah" markerWidth="8" markerHeight="8" refX="6" refY="4" orient="auto"><path d="M0,0 L8,4 L0,8 z" fill="var(--text)" /></marker>
    </defs>
    <g class="grid">
      {#each ticks(...yv) as v}<line x1={m.l} x2={W - m.r} y1={ys(v)} y2={ys(v)} /><text x={m.l - 8} y={ys(v) + 4} class="tick" text-anchor="end">{v}</text>{/each}
      {#each ticks(...xv) as v}<text x={xs(v)} y={H - m.b + 17} class="tick" text-anchor="middle">{v}</text>{/each}
    </g>
    <path {d} class={["series", { draw: !live }]} stroke="var(--s1)" pathLength="1" />
    {#each x as v, i}<circle cx={xs(v)} cy={ys(y[i])} r="2.4" fill="var(--s1)" opacity="0.8" />{/each}
    {#if live && x.length}<circle cx={xs(x.at(-1))} cy={ys(y.at(-1))} r="6" class="now" />{/if}
    {#if west != null}
      <circle cx={C[0]} cy={C[1]} r="46" class="compass" />
      <line x1={C[0]} y1={C[1]} x2={w[0]} y2={w[1]} stroke="var(--text)" stroke-width="2" marker-end="url(#ah)" />
      <line x1={C[0]} y1={C[1]} x2={n[0]} y2={n[1]} stroke="var(--s2)" stroke-width="2" marker-end="url(#ah)" />
      <text x={wl[0]} y={wl[1] + 4} class="lab" text-anchor="middle">W</text>
      <text x={nl[0]} y={nl[1] + 4} class="lab" text-anchor="middle">N</text>
    {/if}
  </svg>
</div>

<style>
  .compass { fill: rgba(0,0,0,.35); stroke: var(--line-2); }
  .lab { fill: var(--text); font-size: 12px; font-weight: 700; }
  .now { fill: var(--accent); opacity: .85; animation: pulse 1.2s ease-in-out infinite; }
</style>

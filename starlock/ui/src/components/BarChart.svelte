<script>
  // Back-to-back pieces (e.g. 30 s speeds) as bars that grow up/down from zero, one after another.
  import { scale, range, ticks } from "../lib/chart.js";
  import { showTip, hideTip } from "../lib/tip.svelte.js";
  let { values, width = 30, colors = ["var(--pos)", "var(--neg)"], labels = ["", ""], unit = "", flag = [], xLabel = "minutes", yLabel = "" } = $props();

  let W = $state(400);
  const H = 200, m = { l: 48, r: 10, t: 12, b: 36 };
  const n = $derived(values.length);
  const xr = $derived([0, (n * width) / 60]);
  const yr = $derived(range([0, ...values], 0.1));
  const xs = $derived(scale(...xr, m.l, W - m.r));
  const ys = $derived(scale(...yr, H - m.b, m.t));
  const bw = $derived((W - m.l - m.r) / Math.max(1, n));
  let hover = $state(-1);

  function move(ev) {
    const r = ev.currentTarget.ownerSVGElement.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    hover = Math.min(n - 1, Math.max(0, Math.floor((px - m.l) / bw)));
    const v = values[hover];
    showTip(ev, `${((hover * width) / 60).toFixed(1)}–${(((hover + 1) * width) / 60).toFixed(1)} min`,
      [`${v > 0 ? "+" : ""}${v.toFixed(1)} ${unit} ${v >= 0 ? labels[0] : labels[1]}`]);
  }
</script>

<div bind:clientWidth={W}>
  <svg viewBox="0 0 {W} {H}" width="100%" height={H} class="chart">
    <g class="grid">
      {#each ticks(...yr) as v}
        <line x1={m.l} x2={W - m.r} y1={ys(v)} y2={ys(v)} class={{ zero: v === 0 }} />
        <text x={m.l - 8} y={ys(v) + 4} class="tick" text-anchor="end">{+v.toFixed(1)}</text>
      {/each}
      {#each ticks(...xr, 5) as v}<text x={xs(v)} y={H - m.b + 17} class="tick" text-anchor="middle">{v}</text>{/each}
    </g>
    <text x={m.l + (W - m.l - m.r) / 2} y={H - 3} class="axis-label" text-anchor="middle">{xLabel}</text>
    {#if yLabel}<text x="11" y={m.t + (H - m.t - m.b) / 2} class="axis-label" text-anchor="middle" transform="rotate(-90 11 {m.t + (H - m.t - m.b) / 2})">{yLabel}</text>{/if}
    {#each values as v, i}
      <rect x={m.l + i * bw + 1.5} y={ys(Math.max(v, 0))} width={Math.max(1, bw - 3)} height={Math.max(1, ys(Math.min(v, 0)) - ys(Math.max(v, 0)))} rx="2.5"
        fill={v >= 0 ? colors[0] : colors[1]} class={["bar", { flagged: flag.includes(i), dim: hover >= 0 && hover !== i }]} style:transform-origin="0 {ys(0)}px" style:animation-delay="{i * 35}ms" />
    {/each}
    <rect x={m.l} y={m.t} width={Math.max(0, W - m.l - m.r)} height={H - m.t - m.b} fill="transparent" role="presentation"
      onmousemove={move} onmouseleave={() => { hover = -1; hideTip(); }} />
  </svg>
</div>

<style>
  .bar { animation: rise .6s cubic-bezier(.3,.7,.3,1) both; transform-box: view-box; transition: opacity .15s; }
  .bar.flagged { stroke: var(--warn); stroke-width: 1.6; }
  .bar.dim { opacity: .45; }
</style>

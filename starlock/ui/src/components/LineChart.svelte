<script>
  // Position over time: the line draws itself in; a dashed straight-line fit; shaded lurch bands;
  // hover shows the value under the mouse.
  import { scale, range, ticks, nearest } from "../lib/chart.js";
  import { showTip, hideTip } from "../lib/tip.svelte.js";
  let { x, y, fit = null, shade = [], color = "var(--s1)", xLabel = "", yLabel = "", height = 250, tipText, animate = true } = $props();

  let W = $state(600);
  const m = { l: 52, r: 14, t: 14, b: 38 };
  const H = $derived(height);
  const fitY = $derived(fit ? x.map((v) => fit[0] * v + fit[1]) : []);
  const xr = $derived([Math.min(...x), Math.max(...x)]);
  const yr = $derived(range([...y, ...fitY]));
  const xs = $derived(scale(...xr, m.l, W - m.r));
  const ys = $derived(scale(...yr, H - m.b, m.t));
  const d = $derived(x.map((v, i) => `${i ? "L" : "M"}${xs(v).toFixed(1)},${ys(y[i]).toFixed(1)}`).join(""));
  const area = $derived(`${d}L${xs(x.at(-1))},${H - m.b}L${xs(x[0])},${H - m.b}Z`);
  const gid = "g" + Math.random().toString(36).slice(2, 8);
  let hover = $state(-1);

  function move(ev) {
    const r = ev.currentTarget.ownerSVGElement.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    hover = nearest(x.map(xs), px);
    const [title, ...lines] = tipText(hover);
    showTip(ev, title, lines);
  }
</script>

<div bind:clientWidth={W}>
  <svg viewBox="0 0 {W} {H}" width="100%" height={H} class="chart">
    <defs>
      <linearGradient id={gid} x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color={color} stop-opacity="0.24" /><stop offset="1" stop-color={color} stop-opacity="0" />
      </linearGradient>
    </defs>
    {#each shade as [a, b]}
      <rect x={xs(a)} y={m.t} width={Math.max(2, xs(b) - xs(a))} height={H - m.t - m.b} class="shade" />
      <line x1={xs(a)} x2={xs(a)} y1={m.t} y2={H - m.b} class="shade-edge" />
      <line x1={xs(b)} x2={xs(b)} y1={m.t} y2={H - m.b} class="shade-edge" />
      <text x={xs(a) + 6} y={m.t + 13} class="shade-label">LURCH</text>
    {/each}
    <g class="grid">
      {#each ticks(...yr) as v}
        <line x1={m.l} x2={W - m.r} y1={ys(v)} y2={ys(v)} class={{ zero: v === 0 }} />
        <text x={m.l - 8} y={ys(v) + 4} class="tick" text-anchor="end">{+v.toFixed(2)}</text>
      {/each}
      {#each ticks(...xr, Math.max(3, Math.floor((W - m.l) / 80))) as v}
        <text x={xs(v)} y={H - m.b + 17} class="tick" text-anchor="middle">{v}</text>
      {/each}
    </g>
    {#if xLabel}<text x={m.l + (W - m.l - m.r) / 2} y={H - 3} class="axis-label" text-anchor="middle">{xLabel}</text>{/if}
    {#if yLabel}<text x="11" y={m.t + (H - m.t - m.b) / 2} class="axis-label" text-anchor="middle" transform="rotate(-90 11 {m.t + (H - m.t - m.b) / 2})">{yLabel}</text>{/if}
    <path d={area} fill="url(#{gid})" class={{ area: animate }} />
    {#if fit}<line x1={xs(xr[0])} y1={ys(fitY[0])} x2={xs(xr[1])} y2={ys(fitY.at(-1))} class="fit" />{/if}
    <path {d} class={["series", { draw: animate }]} stroke={color} pathLength="1" />
    {#if hover >= 0}
      <line x1={xs(x[hover])} x2={xs(x[hover])} y1={m.t} y2={H - m.b} class="cross" />
      <circle cx={xs(x[hover])} cy={ys(y[hover])} r="5" class="hover-dot" />
    {/if}
    <rect x={m.l} y={m.t} width={Math.max(0, W - m.l - m.r)} height={H - m.t - m.b} fill="transparent" role="presentation"
      onmousemove={move} onmouseleave={() => { hover = -1; hideTip(); }} />
  </svg>
</div>

<style>
  .area { animation: fade-up 1.2s ease both; }
</style>

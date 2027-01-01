<script>
  // A half-circle dial with a needle that swings to the value.
  // zones: [[from, to, "good" | "warn" | "bad"], ...] in the gauge's own units.
  import { Tween } from "svelte/motion";
  import { cubicOut } from "svelte/easing";
  import { untrack } from "svelte";
  let { value, min, max, zones = [], unit = "", label = "", ticks = [], signed = false, digits = 1 } = $props();

  const R = 70, cx = 90, cy = 86;
  const clamp = (v) => Math.max(min, Math.min(max, v));
  const ang = (v) => Math.PI * (1 - (clamp(v) - min) / (max - min));     // min = left, max = right
  const pt = (v, r = R) => [cx + r * Math.cos(ang(v)), cy - r * Math.sin(ang(v))];
  const arc = (a, b, r = R) => {
    const [x0, y0] = pt(a, r), [x1, y1] = pt(b, r);
    return `M${x0},${y0} A${r},${r} 0 0 1 ${x1},${y1}`;
  };
  const needle = new Tween(untrack(() => min), {   // start at the left end, then swing over
   duration: 1100, easing: cubicOut });
  $effect(() => { needle.target = clamp(value); });
  const tip = $derived(pt(needle.current, R - 14));
  const shown = $derived((signed && value > 0 ? "+" : value < 0 ? "−" : "") + Math.abs(value).toFixed(digits));
</script>

<svg viewBox="0 0 180 {label ? 126 : 112}" class="gauge">
  <path d={arc(min, max)} class="track" />
  {#each zones as [a, b, kind]}<path d={arc(a, b)} class="zone {kind}" />{/each}
  {#each ticks as t}
    <line x1={pt(t, R + 6)[0]} y1={pt(t, R + 6)[1]} x2={pt(t, R + 11)[0]} y2={pt(t, R + 11)[1]} class="tickline" />
  {/each}
  <line x1={cx} y1={cy} x2={tip[0]} y2={tip[1]} class="needle" />
  <circle cx={cx} cy={cy} r="5" class="hub" />
  <text x={cx} y={cy + 22} class="val">{shown}<tspan class="unit">{unit}</tspan></text>
  {#if label}<text x={cx} y={cy + 38} class="lbl">{label}</text>{/if}
</svg>

<style>
  .gauge { width: 100%; max-width: 220px; display: block; margin: 0 auto; overflow: visible; }
  .track { fill: none; stroke: var(--line-2); stroke-width: 10; stroke-linecap: round; }
  .zone { fill: none; stroke-width: 10; opacity: .8; }
  .zone.good { stroke: var(--good); } .zone.warn { stroke: var(--warn); } .zone.bad { stroke: var(--bad); }
  .tickline { stroke: var(--faint); stroke-width: 1.2; }
  .needle { stroke: var(--text); stroke-width: 3; stroke-linecap: round; filter: drop-shadow(0 0 6px color-mix(in srgb, var(--text) 40%, transparent)); }
  .hub { fill: var(--text); }
  .val { fill: var(--text); font-size: 17px; font-weight: 700; text-anchor: middle; font-variant-numeric: tabular-nums; }
  .unit { fill: var(--muted); font-size: 11px; font-weight: 500; }
  .lbl { fill: var(--faint); font-size: 10px; text-anchor: middle; letter-spacing: .6px; text-transform: uppercase; }
</style>

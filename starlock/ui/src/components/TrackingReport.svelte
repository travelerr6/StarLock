<script>
  import Icon from "./Icon.svelte";
  import CountUp from "./CountUp.svelte";
  import Gauge from "./Gauge.svelte";
  import LineChart from "./LineChart.svelte";
  import BarChart from "./BarChart.svelte";
  import { polarVerdict, motorVerdict } from "../lib/verdict.js";
  import { sgn, starName, SOURCE } from "../lib/format.js";
  let { job } = $props();

  const r = $derived(job.result);
  const info = $derived(job.info);
  const pv = $derived(polarVerdict(r, info));
  const mv = $derived(motorVerdict(r));
  const min = $derived(r.t.map((t) => t / 60));
  const lurchIdx = $derived(r.ra_pieces.map((_, i) => i).filter((i) => r.lurches.some(([a, b]) => i * 30 + r.t[0] >= a - 1 && i * 30 + r.t[0] < b - 1)));
  const px = $derived(+job.scale);
  const cls = (v) => (v <= 1 ? "sharp" : v <= 3 ? "soft" : "blur");
  const tipFor = (arr, word) => (i) => [`${min[i].toFixed(2)} min`, `${sgn(arr[i] / 60, 2)}′ ${word}`];
</script>

<div class="head">
  <h2>Tracking report</h2>
  <div class="chips">
    <span class="chip">{job.folder.split("/").pop()}</span><span class="chip">{starName(job.star)}</span><span class="chip">{info.start}</span>
    <span class="chip">HA {sgn(info.ha)}° · {info.target}</span><span class="chip">alt {info.alt.toFixed(0)}°</span>
    <span class="chip">{r.t.length} frames · {(r.t.at(-1) / 60).toFixed(1)} min</span>
    {#if info.site_source}<span class="chip">location: {SOURCE[info.site_source] ?? info.site_source}</span>{/if}
  </div>
</div>

<div class="stagger">
  <div class="verdict {pv.level}">
    <div class="ico"><Icon name={pv.level === "good" ? "check" : "alert"} size={26} /></div>
    <div class="vt"><h3>{pv.head}</h3><p>{pv.text}</p></div>
    <div class="vg">
      <Gauge value={pv.deg} min={0} max={3} unit="°" label="polar error" digits={2}
        zones={[[0, 0.5, "good"], [0.5, 1.5, "warn"], [1.5, 3, "bad"]]} ticks={[0, 0.5, 1, 1.5, 2, 2.5, 3]} />
    </div>
  </div>

  <div class="tiles">
    <div class="panel tile">
      <div class="lab"><Icon name="updown" size={16} /> Dec drift</div>
      <div class="big"><CountUp value={r.dec} signed /><small>″/min</small></div>
      <div class="muted">± {r.dec_err.toFixed(1)} · {r.dec > 0 ? "north" : "south"}</div>
      <span class="pill info">1° east = {sgn(r.polar.per_deg_east)} · 1° high = {sgn(r.polar.per_deg_high)}</span>
    </div>
    <div class="panel tile gauge-tile">
      <div class="lab"><Icon name="gauge" size={16} /> Motor speed {r.motor_clean != null ? "· outside lurches" : ""}</div>
      <Gauge value={mv.m} min={-5} max={5} unit="%" signed digits={2}
        zones={[[-5, -1, "warn"], [-1, 1, "good"], [1, 5, "warn"]]} ticks={[-5, -2.5, 0, 2.5, 5]} />
      <div class="under"><span class="faint">fast</span><span class="pill {mv.level}">{mv.word}</span><span class="faint">slow</span></div>
    </div>
    <div class="panel tile">
      <div class="lab"><Icon name="gear" size={16} /> Worm lurch</div>
      <div class="big">{#if r.lurches.length}<CountUp value={r.lurches.length} digits={0} /><small>found</small>{:else}None{/if}</div>
      <div class="muted">{r.lurches.map(([a, b]) => `${(a / 60).toFixed(1)}–${(b / 60).toFixed(1)} min`).join(", ") || "RA moved smoothly"}</div>
      <span class="pill {r.lurches.length ? 'warn' : 'good'}">{r.lurches.length ? "Drop these frames from stacks" : "Smooth"}</span>
    </div>
  </div>

  <div class="panel">
    <div class="ph"><h3>East–west (RA) position</h3>
      <div class="legend"><span><i style:background="var(--s1)"></i>star</span><span><i class="dash"></i>straight-line fit</span>{#if r.lurches.length}<span><i class="box"></i>lurch</span>{/if}</div></div>
    <LineChart x={min} y={r.W.map((v) => v / 60)} fit={[r.fit_ra[0], r.fit_ra[1] / 60]} shade={r.lurches.map(([a, b]) => [a / 60, b / 60])}
      color="var(--s1)" xLabel="minutes" yLabel="west (arcmin)" tipText={tipFor(r.W, "west")} />
    <p class="note">Sloping down = stars moving east = motor fast. A sudden drop is a lurch.</p>
  </div>

  <div class="panel">
    <div class="ph"><h3>North–south (Dec) position</h3>
      <div class="legend"><span><i style:background="var(--s2)"></i>star</span><span><i class="dash"></i>straight-line fit</span></div></div>
    <LineChart x={min} y={r.N.map((v) => v / 60)} fit={[r.fit_dec[0], r.fit_dec[1] / 60]} color="var(--s2)" xLabel="minutes" yLabel="north (arcmin)" tipText={tipFor(r.N, "north")} />
    <p class="note">A steady slope is the polar-alignment error; wiggles are mechanics and seeing.</p>
  </div>

  <div class="two">
    <div class="panel">
      <div class="ph"><h3>Dec speed, 30 s pieces</h3><div class="legend"><span><i class="box" style:background="var(--pos)"></i>north</span><span><i class="box" style:background="var(--neg)"></i>south</span></div></div>
      <BarChart values={r.dec_pieces} labels={["north", "south"]} unit="″/min" yLabel="″/min" />
      <p class="note">All one colour = real alignment drift. Mixed = jerks.</p>
    </div>
    <div class="panel">
      <div class="ph"><h3>RA speed, 30 s pieces</h3><div class="legend"><span><i class="box" style:background="var(--pos)"></i>west (slow)</span><span><i class="box" style:background="var(--neg)"></i>east (fast)</span></div></div>
      <BarChart values={r.ra_pieces} labels={["west (slow)", "east (fast)"]} unit="″/min" yLabel="″/min" flag={lurchIdx} />
      <p class="note">Outlined bars are the lurch.</p>
    </div>
  </div>

  {#if r.exposure.length}
    <div class="panel">
      <div class="ph"><h3>How long can one exposure be?</h3><span class="muted small">1 px ≈ {px.toFixed(1)}″ · sharp stars need ≤ 1 px</span></div>
      <table>
        <thead><tr><th>Exposure</th><th>Typical trail</th><th>Bad case (1 in 20)</th></tr></thead>
        <tbody>{#each r.exposure as e}<tr><td>{e.s} s</td><td class={cls(e.typ)}>{e.typ} px</td><td class={cls(e.bad)}>{e.bad} px</td></tr>{/each}</tbody>
      </table>
    </div>
  {/if}

  <details class="panel"><summary>drift.py's own report</summary><pre>{job.log.filter((l) => !/^\s+frame \d+\//.test(l)).join("\n")}</pre></details>
</div>

<style>
  .head { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 16px; }
  .head h2 { font-size: 20px; }
  .chips { display: flex; gap: 6px; flex-wrap: wrap; }
  .stagger { display: flex; flex-direction: column; gap: 14px; }
  .verdict { display: grid; grid-template-columns: auto 1fr 200px; gap: 18px; align-items: center; padding: 18px 20px; border-radius: 14px; border: 1px solid; }
  .verdict .ico { width: 50px; height: 50px; border-radius: 14px; display: grid; place-items: center; }
  .verdict h3 { font-size: 21px; margin-bottom: 4px; }
  .verdict p { margin: 0; color: var(--muted); }
  .verdict.good { border-color: color-mix(in srgb, var(--good) 40%, transparent); background: linear-gradient(135deg, color-mix(in srgb, var(--good) 13%, transparent), transparent); }
  .verdict.good .ico { background: color-mix(in srgb, var(--good) 17%, transparent); color: var(--good); } .verdict.good h3 { color: var(--good); }
  .verdict.fix, .verdict.mixed { border-color: color-mix(in srgb, var(--warn) 40%, transparent); background: linear-gradient(135deg, color-mix(in srgb, var(--warn) 13%, transparent), transparent); }
  .verdict.fix .ico, .verdict.mixed .ico { background: color-mix(in srgb, var(--warn) 17%, transparent); color: var(--warn); } .verdict.fix h3, .verdict.mixed h3 { color: var(--warn); }
  .tiles { display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
  .tile { display: flex; flex-direction: column; gap: 4px; }
  .lab { display: flex; align-items: center; gap: 8px; font-size: 11.5px; font-weight: 650; letter-spacing: .6px; text-transform: uppercase; color: var(--muted); }
  .lab :global(svg) { color: var(--accent); }
  .big { font-size: 32px; font-weight: 750; letter-spacing: -1px; line-height: 1.15; margin-top: 6px; }
  .big small { font-size: 14px; color: var(--muted); font-weight: 500; letter-spacing: 0; margin-left: 3px; }
  .tile .pill { align-self: flex-start; margin-top: 6px; }
  .gauge-tile { align-items: stretch; }
  .under { display: flex; justify-content: space-between; align-items: center; font-size: 11.5px; }
  .ph { display: flex; justify-content: space-between; align-items: baseline; gap: 12px; flex-wrap: wrap; margin-bottom: 6px; }
  h3 { font-size: 14.5px; }
  .legend { display: flex; gap: 14px; font-size: 12px; color: var(--muted); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
  .legend i { display: inline-block; width: 14px; height: 3px; border-radius: 2px; }
  .legend i.dash { height: 0; border-top: 2px dashed var(--muted); }
  .legend i.box { width: 11px; height: 11px; border-radius: 3px; background: color-mix(in srgb, var(--warn) 30%, transparent); }
  .note { margin: 8px 0 0; color: var(--faint); font-size: 12.5px; }
  .small { font-size: 12.5px; }
  .two { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }
  table { width: 100%; border-collapse: collapse; }
  th, td { padding: 9px 10px; text-align: left; border-bottom: 1px solid var(--line); font-variant-numeric: tabular-nums; }
  th { color: var(--faint); font-weight: 600; font-size: 11.5px; text-transform: uppercase; letter-spacing: .5px; }
  tr:last-child td { border-bottom: 0; }
  td.sharp { color: var(--good); } td.soft { color: var(--warn); } td.blur { color: var(--bad); }
  @media (max-width: 1100px) { .tiles { grid-template-columns: 1fr 1fr; } .verdict { grid-template-columns: auto 1fr; } .vg { grid-column: 1 / -1; max-width: 240px; } }
  @media (max-width: 800px) { .tiles, .two { grid-template-columns: 1fr; } }
</style>

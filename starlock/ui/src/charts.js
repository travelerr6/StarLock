// Small hand-made SVG charts (no chart library), so you can see how a graph is built:
// 1) pick the data range, 2) make scale functions data -> pixels, 3) draw grid, marks and labels,
// 4) add an invisible layer that finds the nearest point under the mouse and shows a tooltip.

const NS = "http://www.w3.org/2000/svg";
const tip = () => document.getElementById("tip");

function el(name, attrs = {}, parent) {
  const e = document.createElementNS(NS, name);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (parent) parent.appendChild(e);
  return e;
}

// "nice" tick values (1, 2, 5 x 10^n steps) covering [lo, hi]
function ticks(lo, hi, count = 5) {
  const raw = (hi - lo) / count;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) || mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

function frame(host, { height = 260, xLabel, yLabel }) {
  host.innerHTML = "";
  const W = Math.max(host.clientWidth, 320), H = height;
  const m = { l: 52, r: 14, t: 12, b: 38 };
  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, class: "chart" }, host);
  const text = (x, y, s, cls, extra = {}) => {
    const t = el("text", { x, y, class: cls, ...extra }, svg);
    t.textContent = s;
    return t;
  };
  if (xLabel) text(m.l + (W - m.l - m.r) / 2, H - 4, xLabel, "axis-label", { "text-anchor": "middle" });
  if (yLabel) text(12, m.t + (H - m.t - m.b) / 2, yLabel, "axis-label",
    { "text-anchor": "middle", transform: `rotate(-90 12 ${m.t + (H - m.t - m.b) / 2})` });
  return { svg, W, H, m, text };
}

function axes(f, xs, ys, xr, yr, fmtX = (v) => v, fmtY = (v) => v) {
  const { svg, W, H, m, text } = f;
  const grid = el("g", { class: "grid" }, svg);
  for (const v of ticks(...yr)) {
    el("line", { x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v), class: v === 0 ? "zero" : "" }, grid);
    text(m.l - 6, ys(v) + 4, fmtY(v), "tick", { "text-anchor": "end" });
  }
  for (const v of ticks(...xr, Math.max(3, Math.floor((W - m.l) / 80)))) {
    text(xs(v), H - m.b + 16, fmtX(v), "tick", { "text-anchor": "middle" });
  }
}

const scale = (d0, d1, p0, p1) => (v) => p0 + ((v - d0) / (d1 - d0 || 1)) * (p1 - p0);
const range = (arr, pad = 0.06) => {
  let lo = Math.min(...arr), hi = Math.max(...arr);
  if (lo === hi) { lo -= 1; hi += 1; }
  const p = (hi - lo) * pad;
  return [lo - p, hi + p];
};

function hover(f, onMove) {
  const { svg, W, H, m } = f;
  const cross = el("line", { y1: m.t, y2: H - m.b, class: "cross", visibility: "hidden" }, svg);
  const dot = el("circle", { r: 5, class: "hover-dot", visibility: "hidden" }, svg);
  const hit = el("rect", { x: m.l, y: m.t, width: W - m.l - m.r, height: H - m.t - m.b, fill: "transparent" }, svg);
  const T = tip();
  hit.addEventListener("mousemove", (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const res = onMove(px);
    if (!res) return;
    cross.setAttribute("x1", res.x); cross.setAttribute("x2", res.x);
    cross.setAttribute("visibility", "visible");
    if (res.y != null) {
      dot.setAttribute("cx", res.x); dot.setAttribute("cy", res.y);
      dot.setAttribute("visibility", "visible");
    }
    T.innerHTML = res.html;
    T.hidden = false;
    T.style.left = `${ev.clientX + 14}px`;
    T.style.top = `${ev.clientY + 14}px`;
  });
  hit.addEventListener("mouseleave", () => {
    cross.setAttribute("visibility", "hidden");
    dot.setAttribute("visibility", "hidden");
    T.hidden = true;
  });
}

// nearest index in a sorted array
function nearest(arr, v) {
  let lo = 0, hi = arr.length - 1;
  while (hi - lo > 1) { const mid = (lo + hi) >> 1; (arr[mid] < v ? (lo = mid) : (hi = mid)); }
  return Math.abs(arr[lo] - v) < Math.abs(arr[hi] - v) ? lo : hi;
}

/** Position over time, with an optional fitted straight line and shaded time spans (lurches).
 *  x: minutes, y: values, fit: [slope per x, intercept] in the same units, shade: [[x0,x1],...] */
export function lineChart(host, { x, y, fit, shade = [], color = "var(--s1)", xLabel, yLabel, unit = "",
  fmtTip }) {
  const f = frame(host, { xLabel, yLabel });
  const { svg, W, H, m } = f;
  const fitY = fit ? x.map((v) => fit[0] * v + fit[1]) : [];
  const xr = [Math.min(...x), Math.max(...x)];
  const yr = range([...y, ...fitY]);
  const xs = scale(...xr, m.l, W - m.r), ys = scale(...yr, H - m.b, m.t);
  for (const [a, b] of shade) {
    el("rect", { x: xs(a), y: m.t, width: Math.max(2, xs(b) - xs(a)), height: H - m.t - m.b, class: "shade" }, svg);
    for (const v of [a, b]) el("line", { x1: xs(v), x2: xs(v), y1: m.t, y2: H - m.b, class: "shade-edge" }, svg);
    f.text(xs(a) + 6, m.t + 14, "LURCH", "shade-label");
  }
  axes(f, xs, ys, xr, yr, (v) => `${v}`, (v) => `${+v.toFixed(2)}`);
  if (fit) el("line", { x1: xs(xr[0]), y1: ys(fitY[0]), x2: xs(xr[1]), y2: ys(fitY.at(-1)), class: "fit" }, svg);
  const d = x.map((v, i) => `${i ? "L" : "M"}${xs(v).toFixed(1)},${ys(y[i]).toFixed(1)}`).join("");
  // soft glow under the line: a vertical gradient from the series colour to transparent
  const gid = "g" + Math.random().toString(36).slice(2, 8);
  const lg = el("linearGradient", { id: gid, x1: 0, y1: 0, x2: 0, y2: 1 }, el("defs", {}, svg));
  el("stop", { offset: 0, "stop-color": color, "stop-opacity": 0.22 }, lg);
  el("stop", { offset: 1, "stop-color": color, "stop-opacity": 0 }, lg);
  el("path", { d: `${d}L${xs(x.at(-1)).toFixed(1)},${H - m.b}L${xs(x[0]).toFixed(1)},${H - m.b}Z`, fill: `url(#${gid})` }, svg);
  el("path", { d, class: "series", stroke: color }, svg);
  hover(f, (px) => {
    const i = nearest(x.map(xs), px);
    return { x: xs(x[i]), y: ys(y[i]),
      html: fmtTip ? fmtTip(i) : `<b>${x[i].toFixed(2)} min</b><br>${y[i].toFixed(2)} ${unit}` };
  });
}

/** Back-to-back pieces (e.g. 30 s Dec speeds) as bars above/below zero.
 *  values: numbers, width: seconds per piece, colors: [positive, negative], flag: indices to outline */
export function barChart(host, { values, width = 30, colors, labels, xLabel, yLabel, unit = "", flag = [] }) {
  const f = frame(host, { height: 200, xLabel, yLabel });
  const { svg, W, H, m } = f;
  const n = values.length;
  const xr = [0, (n * width) / 60];
  const yr = range([0, ...values], 0.1);
  const xs = scale(...xr, m.l, W - m.r), ys = scale(...yr, H - m.b, m.t);
  axes(f, xs, ys, xr, yr, (v) => `${v}`, (v) => `${+v.toFixed(1)}`);
  const bw = (W - m.l - m.r) / n;
  values.forEach((v, i) => {
    const top = ys(Math.max(v, 0)), bot = ys(Math.min(v, 0));
    el("rect", { x: m.l + i * bw + 1, y: top, width: Math.max(1, bw - 2), height: Math.max(1, bot - top), rx: 2,
      fill: v >= 0 ? colors[0] : colors[1], class: flag.includes(i) ? "bar flagged" : "bar" }, svg);
  });
  hover(f, (px) => {
    const i = Math.min(n - 1, Math.max(0, Math.floor((px - m.l) / bw)));
    const v = values[i];
    return { x: m.l + (i + 0.5) * bw,
      html: `<b>${((i * width) / 60).toFixed(1)}–${(((i + 1) * width) / 60).toFixed(1)} min</b><br>` +
        `${v > 0 ? "+" : ""}${v.toFixed(1)} ${unit} ${labels ? (v >= 0 ? labels[0] : labels[1]) : ""}` };
  });
}

/** Star path across the picture (x right, y down), with an arrow for the measured west. */
export function pathChart(host, { x, y, west }) {
  const f = frame(host, { height: 260, xLabel: "x (px)", yLabel: "y (px, down)" });
  const { svg, W, H, m } = f;
  const xr = range(x, 0.15), yr = range(y, 0.15);
  // equal px per px on both axes, so the angle on screen is the true angle
  const k = Math.min((W - m.l - m.r) / (xr[1] - xr[0]), (H - m.t - m.b) / (yr[1] - yr[0]));
  const cx = (xr[0] + xr[1]) / 2, cy = (yr[0] + yr[1]) / 2;
  const xs = (v) => (m.l + W - m.r) / 2 + (v - cx) * k;
  const ys = (v) => (m.t + H - m.b) / 2 + (v - cy) * k;   // y grows downward like the image
  const xv = [cx - (W - m.l - m.r) / 2 / k, cx + (W - m.l - m.r) / 2 / k];
  const yv = [cy - (H - m.t - m.b) / 2 / k, cy + (H - m.t - m.b) / 2 / k];
  const g = el("g", { class: "grid" }, svg);
  for (const v of ticks(...yv)) { el("line", { x1: m.l, x2: W - m.r, y1: ys(v), y2: ys(v) }, g); f.text(m.l - 6, ys(v) + 4, v, "tick", { "text-anchor": "end" }); }
  for (const v of ticks(...xv)) f.text(xs(v), H - m.b + 16, v, "tick", { "text-anchor": "middle" });
  x.forEach((v, i) => el("circle", { cx: xs(v), cy: ys(y[i]), r: 2.5, class: "pt" }, svg));
  // compass in the top-right corner: west as measured, north = west turned 90° counter-clockwise
  const defs = el("defs", {}, svg);
  const mk = el("marker", { id: "ah", markerWidth: 8, markerHeight: 8, refX: 6, refY: 4, orient: "auto" }, defs);
  el("path", { d: "M0,0 L8,4 L0,8 z", class: "arrow-head" }, mk);
  const cx0 = W - m.r - 56, cy0 = m.t + 56, L = 34;
  el("circle", { cx: cx0, cy: cy0, r: 48, class: "compass" }, svg);
  for (const [ang, lab, cls] of [[west, "W", "arrow"], [west - 90, "N", "arrow north"]]) {
    const a = (ang * Math.PI) / 180;
    el("line", { x1: cx0, y1: cy0, x2: cx0 + L * Math.cos(a), y2: cy0 + L * Math.sin(a), class: cls, "marker-end": "url(#ah)" }, svg);
    f.text(cx0 + (L + 10) * Math.cos(a), cy0 + (L + 10) * Math.sin(a) + 4, lab, "arrow-label", { "text-anchor": "middle" });
  }
}

// Maths shared by the charts: data range -> pixels, and "nice" tick values.
export const scale = (d0, d1, p0, p1) => (v) => p0 + ((v - d0) / (d1 - d0 || 1)) * (p1 - p0);

export function range(arr, pad = 0.06) {
  let lo = Math.min(...arr), hi = Math.max(...arr);
  if (!isFinite(lo)) return [0, 1];
  if (lo === hi) { lo -= 1; hi += 1; }
  const p = (hi - lo) * pad;
  return [lo - p, hi + p];
}

// ticks at 1, 2 or 5 x 10^n steps, about `count` of them
export function ticks(lo, hi, count = 5) {
  const raw = (hi - lo) / count;
  const mag = 10 ** Math.floor(Math.log10(raw || 1));
  const step = [1, 2, 5, 10].map((m) => m * mag).find((s) => s >= raw) || mag;
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

export function nearest(arr, v) {
  let best = 0;
  for (let i = 1; i < arr.length; i++) if (Math.abs(arr[i] - v) < Math.abs(arr[best] - v)) best = i;
  return best;
}

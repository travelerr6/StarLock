// Small number-formatting helpers used everywhere.
export const sgn = (v, d = 1) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(d);
export const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.round(s % 60)).padStart(2, "0")}`;
export const fmtSite = (s) =>
  `${Math.abs(s.lat).toFixed(2)}° ${s.lat >= 0 ? "N" : "S"} · ${Math.abs(s.lon).toFixed(2)}° ${s.lon >= 0 ? "E" : "W"}`;
export const SOURCE = { mac: "Mac location", photos: "from photos", manual: "typed in" };
export const starName = (s) => (s === "custom" ? "Custom star" : s);

// Turning the numbers into plain advice. The same Dec drift can mean an azimuth or an altitude error
// depending on where the star is (hour angle), so we use the sensitivities the engine computed.

export function polarVerdict(r, info) {
  const p = r.polar, D = r.dec;
  const same = r.dec_pieces.filter((v) => Math.sign(v) === Math.sign(D)).length / Math.max(1, r.dec_pieces.length);
  const jerky = same < 0.7 ? " The 30 s pieces disagree in direction, so part of what's left is mechanical jerking, not alignment." : "";
  if (!p.significant) {
    return { level: "good", head: "Polar alignment is good", deg: 0, axis: null,
      text: `No clear north–south drift (${fmt(D)} ± ${r.dec_err.toFixed(1)}″/min). Leave the mount as it is.` };
  }
  const az = p.if_all_az, alt = p.if_all_alt;
  const azMain = Math.abs(p.per_deg_east) >= 2 * Math.abs(p.per_deg_high);
  const altMain = Math.abs(p.per_deg_high) >= 2 * Math.abs(p.per_deg_east);
  const azWords = (d) => `${Math.abs(d).toFixed(2)}° too far ${d > 0 ? "east" : "west"}: turn the mount head ${d > 0 ? "WEST" : "EAST"} (azimuth)`;
  const altWords = (d) => `${Math.abs(d).toFixed(2)}° too ${d > 0 ? "high" : "low"}: ${d > 0 ? "LOWER" : "RAISE"} the altitude`;
  if (azMain) {
    return Math.abs(az) < 0.5
      ? { level: "good", head: "Polar alignment is good", deg: Math.abs(az), axis: "azimuth", text: `Azimuth is within ${Math.abs(az).toFixed(2)}° (slightly ${az > 0 ? "east" : "west"}). Leave it.${jerky}` }
      : { level: "fix", head: "Adjust the azimuth", deg: Math.abs(az), axis: "azimuth", text: `The polar axis is about ${azWords(az)}.${jerky}` };
  }
  if (altMain) {
    return Math.abs(alt) < 0.5
      ? { level: "good", head: "Polar alignment is good", deg: Math.abs(alt), axis: "altitude", text: `Altitude is within ${Math.abs(alt).toFixed(2)}° (slightly ${alt > 0 ? "high" : "low"}). Leave it.${jerky}` }
      : { level: "fix", head: "Adjust the altitude", deg: Math.abs(alt), axis: "altitude", text: `The polar axis is about ${altWords(alt)}.${jerky}` };
  }
  return { level: "mixed", head: "Azimuth and altitude both show here", deg: Math.min(Math.abs(az ?? 99), Math.abs(alt ?? 99)), axis: "either",
    text: `At hour angle ${fmt(info.ha)}° this drift means either ${az != null ? azWords(az) : "?"}, or ${alt != null ? altWords(alt) : "?"}, or some of each. Check a star on the meridian for azimuth alone.${jerky}` };
}

export function motorVerdict(r) {
  const m = r.motor_clean ?? r.motor;
  if (Math.abs(m) < 1) return { m, level: "good", word: "About right" };
  return { m, level: "warn", word: m > 0 ? "Too slow · knob up a hair" : "Too fast · knob down a hair" };
}

const fmt = (v) => (v > 0 ? "+" : v < 0 ? "−" : "") + Math.abs(v).toFixed(1);

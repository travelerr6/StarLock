// One shared tooltip: charts set it while the mouse is over them; <Tooltip/> draws it.
export const tip = $state({ show: false, x: 0, y: 0, title: "", lines: [] });
export function showTip(ev, title, lines = []) {
  Object.assign(tip, { show: true, x: ev.clientX + 14, y: ev.clientY + 14, title, lines });
}
export function hideTip() { tip.show = false; }

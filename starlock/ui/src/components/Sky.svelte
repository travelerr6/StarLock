<script>
  // The background: a field of stars that twinkle and very slowly wheel around a pole above the
  // window, like the real sky (sped up a lot). Drawn on a canvas, ~30 frames a second.
  import { onMount } from "svelte";
  let canvas;

  onMount(() => {
    const g = canvas.getContext("2d");
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    let stars = [], w = 0, h = 0, dpr = 1, raf, last = 0;
    let seed = 11;
    const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

    function setup() {
      dpr = devicePixelRatio || 1;
      w = innerWidth; h = innerHeight;
      canvas.width = w * dpr; canvas.height = h * dpr;
      seed = 11;
      const R = Math.hypot(w, h) * 1.2;          // stars spread around the pole, beyond the window
      stars = Array.from({ length: Math.round((w * h) / 1900) }, () => ({
        r: Math.sqrt(rnd()) * R, a: rnd() * Math.PI * 2,
        size: rnd() ** 3 * 1.4 + 0.3, base: 0.25 + rnd() * 0.6,
        tw: 0.5 + rnd() * 2.2, ph: rnd() * 6.3,
        warm: rnd() < 0.15, cool: rnd() < 0.15,
      }));
    }

    function frame(now) {
      raf = requestAnimationFrame(frame);
      if (now - last < 33) return;
      last = now;
      const t = now / 1000, turn = still ? 0 : t * 0.0025;   // radians: a slow, visible wheel
      const px = w * 0.62, py = -h * 0.35;                    // the "pole", above the window
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);
      for (const s of stars) {
        const x = px + s.r * Math.cos(s.a + turn), y = py + s.r * Math.sin(s.a + turn);
        if (x < -4 || x > w + 4 || y < -4 || y > h + 4) continue;
        const a = still ? s.base : s.base * (0.65 + 0.35 * Math.sin(t * s.tw + s.ph));
        g.globalAlpha = a;
        g.fillStyle = s.warm ? "#ffd9b0" : s.cool ? "#c8dcff" : "#ffffff";
        g.beginPath(); g.arc(x, y, s.size, 0, 6.283); g.fill();
      }
    }

    setup();
    raf = requestAnimationFrame(frame);
    addEventListener("resize", setup);
    return () => { cancelAnimationFrame(raf); removeEventListener("resize", setup); };
  });
</script>

<canvas bind:this={canvas} aria-hidden="true"></canvas>

<style>
  canvas { position: fixed; inset: 0; width: 100%; height: 100%; z-index: -1; pointer-events: none; }
</style>

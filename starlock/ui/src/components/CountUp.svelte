<script>
  // A number that counts up to its value when it appears (and when the value changes).
  import { Tween } from "svelte/motion";
  import { cubicOut } from "svelte/easing";
  let { value, digits = 1, signed = false } = $props();
  const t = new Tween(0, { duration: 900, easing: cubicOut });
  $effect(() => { t.target = value; });
  const text = $derived.by(() => {
    const v = t.current;
    const s = Math.abs(v).toFixed(digits);
    return signed ? (value > 0 ? "+" : value < 0 ? "−" : "") + s : (v < 0 ? "−" : "") + s;
  });
</script>

<span class="num">{text}</span>

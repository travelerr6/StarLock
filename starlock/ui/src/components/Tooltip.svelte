<script>
  import { tip } from "../lib/tip.svelte.js";
</script>

{#if tip.show}
  <div class="tip" style:left="{tip.x}px" style:top="{tip.y}px">
    <b>{tip.title}</b>
    {#each tip.lines as l}<div>{l}</div>{/each}
  </div>
{/if}

<style>
  .tip { position: fixed; pointer-events: none; z-index: 50; background: color-mix(in srgb, var(--bg0) 94%, transparent);
    border: 1px solid var(--line-2); border-radius: 10px; padding: 8px 11px; font-size: 12.5px; box-shadow: 0 12px 30px rgba(0,0,0,.5);
    font-variant-numeric: tabular-nums; }
  b { font-weight: 600; }
</style>

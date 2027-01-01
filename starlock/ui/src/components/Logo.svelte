<script>
  // The StarLock mark: a reticle (the "lock") around a four-point star, in the theme's colours.
  let { size = 28 } = $props();
</script>

<svg viewBox="0 0 32 32" width={size} height={size} aria-hidden="true">
  <defs>
    <linearGradient id="logo-g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0" stop-color="var(--accent)" /><stop offset="1" stop-color="var(--accent-2)" />
    </linearGradient>
  </defs>
  <circle cx="16" cy="16" r="12.5" fill="none" stroke="url(#logo-g)" stroke-width="2" />
  <path d="M16 1.5v5M16 25.5v5M1.5 16h5M25.5 16h5" stroke="url(#logo-g)" stroke-width="2" stroke-linecap="round" />
  <path class="star" d="M16 9.5c.6 3.6 2.9 5.9 6.5 6.5-3.6.6-5.9 2.9-6.5 6.5-.6-3.6-2.9-5.9-6.5-6.5 3.6-.6 5.9-2.9 6.5-6.5z" fill="var(--text)" />
</svg>

<style>
  svg { overflow: visible; }
  .star { transform-origin: 16px 16px; animation: glint 6s ease-in-out infinite; }
  @keyframes glint { 0%, 88%, 100% { transform: scale(1) rotate(0); } 94% { transform: scale(1.25) rotate(45deg); } }
</style>

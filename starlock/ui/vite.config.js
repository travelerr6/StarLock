// `npm run build` writes the finished screens to dist/, which the app shows in its window.
// While you work on them: `npm run dev` here, plus `STARLOCK_DEV=1 .venv/bin/python starlock/desktop.py`.
// The window then loads Vite's live copy (port 5173), and Vite forwards /api and /runs to the app (port 5000).
import { defineConfig } from "vite";
import { svelte } from "@sveltejs/vite-plugin-svelte";

export default defineConfig({
  plugins: [svelte()],
  server: {
    proxy: {
      "/api": "http://127.0.0.1:5000",
      "/runs": "http://127.0.0.1:5000",
    },
  },
});

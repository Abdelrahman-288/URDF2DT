import { defineConfig } from "vite";

// The API is started separately (python -m urdf2dt_api, 127.0.0.1:8765). The browser only talks to
// /api on the dev server, which forwards to it, so no CORS setup is needed.
export default defineConfig({
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: { "/api": { target: "http://127.0.0.1:8765", changeOrigin: false } },
  },
  build: { outDir: "dist", target: "es2022", chunkSizeWarningLimit: 900 },
  test: { environment: "jsdom", include: ["src/**/*.test.ts"] },
});

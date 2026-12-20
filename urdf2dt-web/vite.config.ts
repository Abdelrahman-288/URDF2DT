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
  build: {
    outDir: "dist",
    target: "es2022",
    // three.js (about 0.5 MB minified) is its own chunk, loaded with the 3D viewer, so the main chunk stays small.
    chunkSizeWarningLimit: 600,
    rollupOptions: {
      output: { manualChunks: (id) => (id.includes("node_modules/three/") ? "three" : undefined) },
    },
  },
  test: { environment: "jsdom", include: ["src/**/*.test.ts"] },
});

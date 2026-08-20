import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// The dev server binds to loopback only. Requests go to the backend via
// VITE_API_BASE (see src/api/client.ts); a proxy is also provided for
// convenience when VITE_API_BASE is left as a relative base.
const BACKEND = "http://127.0.0.1:9100";

export default defineConfig({
  plugins: [react()],
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/ingest": { target: BACKEND, changeOrigin: true },
      "/chat": { target: BACKEND, changeOrigin: true },
      "/documents": { target: BACKEND, changeOrigin: true },
      "/download": { target: BACKEND, changeOrigin: true },
      "/auth": { target: BACKEND, changeOrigin: true },
      "/health": { target: BACKEND, changeOrigin: true },
    },
  },
  preview: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
  },
});

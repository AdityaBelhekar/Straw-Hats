import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The dev server proxies to the Python sidecar (Part 9) so the browser can
// hit /api/* and /ws/* without CORS while developing.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5273,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8777",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
      "/ws": {
        target: "ws://127.0.0.1:8777",
        ws: true,
      },
    },
  },
});

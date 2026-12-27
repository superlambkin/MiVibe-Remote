import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The Python process owns the configuration and the bridge, so the front end
// only talks to it.  In development the API is proxied to the local server.
export default defineConfig({
  plugins: [react()],
  base: "./",
  server: {
    port: 5273,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:47321",
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    chunkSizeWarningLimit: 900,
  },
});

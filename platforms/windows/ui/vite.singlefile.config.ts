import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import { viteSingleFile } from "vite-plugin-singlefile";

// The mock build has to work from the file system, and browsers refuse to
// load ES modules over file://.  Everything is therefore inlined into one
// HTML file.
export default defineConfig({
  plugins: [react(), viteSingleFile()],
  base: "./",
  build: {
    outDir: "dist-single",
    emptyOutDir: true,
    assetsInlineLimit: 100000000,
    chunkSizeWarningLimit: 900,
    cssCodeSplit: false,
  },
});

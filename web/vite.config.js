import vue from "@vitejs/plugin-vue";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [vue()],
  // The server reads the page from inside the Python package.
  build: { outDir: "../retroboard/web", emptyOutDir: true },
  server: { proxy: { "/api": "http://localhost:8765" } },
});

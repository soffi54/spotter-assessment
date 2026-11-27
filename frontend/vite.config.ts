import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [react()],
  server: { host: "127.0.0.1", port: 5173 },
  // maplibre-gl v6 locates its worker file relative to its own module URL,
  // which breaks when Vite pre-bundles it into .vite/deps.
  optimizeDeps: { exclude: ["maplibre-gl"] },
});

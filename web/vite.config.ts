/**
 * Vite: dev server + production build of the web app.
 *
 * In dev (`npm run dev`, port 5173) /api and /ws are forwarded to the FastAPI server on 8000, so the browser sees
 * one origin and no CORS setup is needed. In production FastAPI itself serves the built `dist/` at `/`.
 */
/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const server = "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": server,
      "/ws": { target: server.replace("http", "ws"), ws: true },
    },
  },
  // the Simulation chunk is three.js (~240 kB gzipped); it loads only when that page opens, so its size is expected
  build: { chunkSizeWarningLimit: 1000 },
  test: { environment: "node" },
});

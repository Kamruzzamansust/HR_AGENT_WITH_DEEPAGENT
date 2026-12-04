/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

declare const process: { env: Record<string, string | undefined> }; // Node runs this file; only this is used

// The browser talks to the Vite server only; /api is proxied to FastAPI, so the backend needs no CORS in development.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { "/api": { target: process.env.API_TARGET ?? "http://127.0.0.1:8000", changeOrigin: false } } }, // API_TARGET: run a second stack side by side
  test: { environment: "node" },
});

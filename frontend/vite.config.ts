import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// In dev, /api goes to the FastAPI backend so the browser never needs its URL or any key.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 3000,
    proxy: { "/api": { target: process.env.API_PROXY_TARGET ?? "http://localhost:8000", ws: true } },
  },
});

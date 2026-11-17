import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In development the browser talks to /api and Vite forwards it to the FastAPI
// server, so no CORS setup is needed. In production, set VITE_API_URL to the
// public address of the API (and FARMLINK_CORS_ORIGINS on the backend).
const apiProxy = {
  "/api": {
    target: "http://127.0.0.1:8000",
    changeOrigin: true,
    rewrite: (path) => path.replace(/^\/api/, ""),
  },
};

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: apiProxy },
  preview: { port: 4173, proxy: apiProxy },
  test: { environment: "node" },
});

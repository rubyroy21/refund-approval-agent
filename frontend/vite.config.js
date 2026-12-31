// vite.config.js - settings for the Vite build tool.
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// While developing (npm run dev), the React app runs on port 5173 and
// forwards ("proxies") API calls to the FastAPI server on port 8000.
const API = "http://localhost:8000";
const apiPaths = ["/refunds", "/health", "/audit", "/orders", "/stats", "/config", "/login", "/signup", "/me"];

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: Object.fromEntries(apiPaths.map((path) => [path, API])),
  },
  // npm run build puts the finished site in frontend/dist; FastAPI serves it.
  build: { outDir: "dist" },
});

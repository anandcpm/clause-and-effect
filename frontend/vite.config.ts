import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// The browser only ever talks to /api on its own origin; Vite proxies it to FastAPI in dev.
// API keys live in the backend and are never bundled into the frontend.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const target = env.VITE_API_PROXY_TARGET || "http://127.0.0.1:8000";
  return {
    plugins: [react(), tailwindcss()],
    server: { port: 5173, proxy: { "/api": { target, changeOrigin: true } } },
  };
});

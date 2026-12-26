import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Le proxy évite le CORS : le navigateur ne parle qu'au serveur Vite.
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "VITE_");
  return {
    plugins: [react()],
    server: {
      port: 5173,
      proxy: { "/api": env.VITE_PROXY_TARGET || "http://127.0.0.1:8000" },
    },
  };
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `npm run dev` proxies /api to a locally running backend (docker compose publishes it on 8100).
export default defineConfig({
  plugins: [react()],
  // Never inline assets as data: URIs - the nginx CSP (default-src 'self') would block inlined fonts.
  build: { assetsInlineLimit: 0 },
  server: { port: 5173, proxy: { "/api": process.env.VITE_API_TARGET ?? "http://localhost:8100" } },
});

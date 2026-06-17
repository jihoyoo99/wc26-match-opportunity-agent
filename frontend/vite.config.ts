import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// During development, `npm run dev` serves the UI on :5173 and forwards API
// calls to the FastAPI backend on :8000. In production, FastAPI serves the
// built files directly, so no proxy is needed there.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    proxy: {
      "/health": "http://127.0.0.1:8000",
      "/config": "http://127.0.0.1:8000",
      "/preferences": "http://127.0.0.1:8000",
      "/preview": "http://127.0.0.1:8000",
      "/opportunities": "http://127.0.0.1:8000",
      "/run-daily": "http://127.0.0.1:8000",
    },
  },
});

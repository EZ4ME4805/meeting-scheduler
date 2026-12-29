import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  plugins: [react()],
  appType: "spa", // Keep direct /book/<slug> and /manage/<slug> loads on React.
  server: { proxy: { "/api": "http://127.0.0.1:8000" } },
});

import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

export default defineConfig({
  base: "./",
  plugins: [react()],
  build: {
    rollupOptions: {
      input: process.env.PUBLIC_BUILD
        ? "index.html"
        : ["index.html", "lab.html"],
    },
  },
  server: { proxy: { "/api": "http://localhost:8501" } },
});

/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev server proxies are added per slice (each service has its own port, see docs/api-specification.md).
// The services do not enable CORS, so the browser calls same-origin paths and Vite forwards them.
const USER_API = "http://127.0.0.1:8001";
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { "/auth": USER_API, "/guests": USER_API, "/hosts": USER_API },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});

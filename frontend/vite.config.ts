/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Dev server proxies are added per slice (each service has its own port, see docs/api-specification.md).
// The services do not enable CORS, so the browser calls same-origin paths and Vite forwards them.
const USER_API = "http://127.0.0.1:8001";
const PROPERTY_API = "http://127.0.0.1:8002";
const BOOKING_API = "http://127.0.0.1:8003";
const AI_API = "http://127.0.0.1:8007"; // also carries the debate WebSocket, /ai/tasks/{id}/stream
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: { "/auth": USER_API, "/guests": USER_API, "/hosts": USER_API, "/properties": PROPERTY_API, "/bookings": BOOKING_API, "/ai": { target: AI_API, ws: true } },
  },
  test: {
    environment: "jsdom",
    globals: true,
    setupFiles: ["./src/test/setup.ts"],
    css: false,
  },
});

/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// Dev server proxies are added per slice (each service has its own port, see docs/api-specification.md).
// The services do not enable CORS, so the browser calls same-origin paths and Vite forwards them.
const AI_API = "http://127.0.0.1:8007"; // also carries the debate WebSocket, /ai/tasks/{id}/stream
export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, ".", "");
  const USER_API = env.USER_API ?? "http://127.0.0.1:8001";
  const PROPERTY_API = env.PROPERTY_API ?? "http://127.0.0.1:8002";
  const BOOKING_API = env.BOOKING_API ?? "http://127.0.0.1:8003";
  const MESSAGING_API = env.MESSAGING_API ?? "http://127.0.0.1:8004";
  const REVIEW_API = env.REVIEW_API ?? "http://127.0.0.1:8005";
  const GATEWAY_API = env.GATEWAY_API ?? "http://127.0.0.1:8008";
  const ANALYTICS_API = env.ANALYTICS_API ?? "http://127.0.0.1:8006";
  return {
    plugins: [react(), tailwindcss()],
    server: {
      port: 5173,
      proxy: {
        "/auth": USER_API, "/guests": USER_API, "/hosts": USER_API, "/properties": PROPERTY_API,
        "/bookings": BOOKING_API, "/waitlist": BOOKING_API, "/ai": { target: AI_API, ws: true }, "/threads": MESSAGING_API,
        "^/messages/(list|send)$": MESSAGING_API, "/ws": { target: GATEWAY_API, ws: true },
        "/reviews": REVIEW_API,
        "/analytics": ANALYTICS_API, "/events": ANALYTICS_API,
      },
    },
    test: {
      environment: "jsdom",
      globals: true,
      setupFiles: ["./src/test/setup.ts"],
      css: false,
    },
  };
});

/// <reference types="vitest" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";
import { VitePWA } from "vite-plugin-pwa";

export default defineConfig({
  plugins: [
    react(),
    VitePWA({
      registerType: "autoUpdate",
      includeAssets: ["icon.svg"],
      manifest: {
        name: "GoldenRoute", short_name: "GoldenRoute", description: "Ambulance routing decision support (SIMULATED data)",
        theme_color: "#0B1220", background_color: "#0B1220", display: "standalone", start_url: "/",
        icons: [{ src: "icon.svg", sizes: "any", type: "image/svg+xml", purpose: "any" }],
      },
      workbox: {
        navigateFallback: "/index.html",
        navigateFallbackDenylist: [/^\/api/, /^\/ws/, /^\/docs/, /^\/openapi/],
        runtimeCaching: [
          { urlPattern: ({ url }) => url.pathname === "/api/hospitals", handler: "NetworkFirst",
            options: { cacheName: "api-hospitals", networkTimeoutSeconds: 2 } },
          { urlPattern: ({ url }) => /^\/api\/cases\/\d+$/.test(url.pathname), handler: "NetworkFirst",
            options: { cacheName: "api-case", networkTimeoutSeconds: 2 } },
          { urlPattern: ({ url }) => url.hostname.endsWith("tile.openstreetmap.org"), handler: "StaleWhileRevalidate",
            options: { cacheName: "map-tiles", expiration: { maxEntries: 300 } } },
        ],
      },
    }),
  ],
  server: { port: 5173, proxy: { "/api": "http://localhost:8000", "/ws": { target: "ws://localhost:8000", ws: true } } },
  test: { environment: "node", include: ["src/**/*.test.ts"] },
});

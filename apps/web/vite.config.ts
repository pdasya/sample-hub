import { fileURLToPath } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// The app calls `/api` on its own origin. In development, Vite passes those calls to the API.
const apiTarget = process.env.SAMPLE_HUB_API_TARGET ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  resolve: {
    alias: [
      {
        // The layers, as in `paths` of tsconfig.json.
        find: /^@(app|pages|widgets|features|entities|shared)\//,
        replacement: `${fileURLToPath(new URL("./src", import.meta.url))}/$1/`,
      },
    ],
  },
  server: {
    proxy: { "/api": apiTarget },
  },
  test: {
    environment: "jsdom",
    include: ["src/**/*.test.{ts,tsx}"],
    // The package is TypeScript source, which Node does not run from node_modules.
    server: { deps: { inline: ["@seeband/ui"] } },
  },
});

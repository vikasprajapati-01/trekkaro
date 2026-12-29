import { defineConfig } from "@playwright/test";

const integrated = process.env.TREKKARO_INTEGRATION === "1";

export default defineConfig({
  testDir: "tests",
  testMatch: integrated ? "**/integrated.spec.ts" : "**/journeys.spec.ts",
  workers: 1,
  outputDir: ".test-build/results",
  use: {
    actionTimeout: 8000,
    baseURL: "http://127.0.0.1:18766",
    launchOptions: { executablePath: process.env.PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH },
    serviceWorkers: "block",
    screenshot: "only-on-failure",
  },
  webServer: [
    ...(integrated ? [] : [{ command: "node tests/mock-api.mjs", url: "http://127.0.0.1:18765/health" }]),
    {
      command: "npm run start -- -H 127.0.0.1 -p 18766", url: "http://127.0.0.1:18766/login",
      env: {
        APP_ORIGIN: "http://127.0.0.1:18766", TREKKARO_OFFLINE_TEST: "1", NEXT_PUBLIC_API_URL: "http://127.0.0.1:18765",
        PROXY_SHARED_SECRET: "", TRUSTED_CLIENT_IP_HEADER: "", NEXT_TELEMETRY_DISABLED: "1",
      },
    },
  ],
});

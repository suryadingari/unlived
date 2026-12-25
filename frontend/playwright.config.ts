import { defineConfig } from "@playwright/test";
export default defineConfig({
  testDir: "tests",
  workers: 1,
  timeout: 90000,
  expect: { timeout: 18000 },
  reporter: "list",
  use: {
    actionTimeout: 15000,
    baseURL: "http://127.0.0.1:5173",
    channel: "chrome",
    viewport: { width: 1440, height: 940 },
    trace: "off",
  },
  webServer: [
    {
      command:
        process.platform === "win32"
          ? "..\\backend\\.venv\\Scripts\\python.exe -B tests/server.py"
          : "../backend/.venv/bin/python -B tests/server.py",
      url: "http://127.0.0.1:8179/health",
      reuseExistingServer: false,
    },
    {
      command: "npm run dev -- --host 127.0.0.1",
      url: "http://127.0.0.1:5173",
      env: { VITE_API_BASE_URL: "http://127.0.0.1:8179/api/v1" },
      reuseExistingServer: false,
    },
  ],
});

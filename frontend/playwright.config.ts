import { defineConfig } from '@playwright/test'
// Runs the built app against a throw-away database, never the working one.
export default defineConfig({
  testDir: './e2e', timeout: 60000, workers: 1, retries: 0, reporter: 'list',
  use: { baseURL: 'http://127.0.0.1:8123', trace: 'retain-on-failure', viewport: { width: 1440, height: 900 } },
  webServer: { command: 'node e2e/server.mjs', url: 'http://127.0.0.1:8123/api/health', timeout: 90000, reuseExistingServer: false },
})

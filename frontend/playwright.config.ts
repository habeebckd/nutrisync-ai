import { defineConfig } from '@playwright/test';

/** Runs against a started app (docker compose up). Uses the installed Chrome. Never point it at real data. */
export default defineConfig({
  testDir: './e2e',
  timeout: 45_000,
  workers: 1,
  reporter: 'list',
  use: {
    baseURL: process.env.E2E_WEB_URL ?? 'http://localhost:5173',
    channel: process.env.E2E_CHANNEL ?? 'chrome',
    screenshot: 'only-on-failure',
  },
});

import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests',
  outputDir: './test-results',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:5175',
    browserName: 'chromium',
  },
  webServer: [
    {
      command: '.venv/bin/python -m tests.serve_browser_tests',
      cwd: '..',
      url: 'http://127.0.0.1:8015/api/v1/runs',
      gracefulShutdown: { signal: 'SIGINT', timeout: 3000 },
    },
    {
      command: 'npm run dev -- --port 5175 --bypass-lock',
      env: { SIAZAR_API_TARGET: 'http://127.0.0.1:8015' },
      url: 'http://127.0.0.1:5175',
      gracefulShutdown: { signal: 'SIGINT', timeout: 3000 },
    },
  ],
})

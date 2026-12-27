import { defineConfig } from '@playwright/test'
export default defineConfig({
  testDir: './tests',
  outputDir: './test-results',
  workers: 1,
  use: { baseURL: 'http://localhost:8016', browserName: 'chromium' },
  webServer: {
    command: '.venv/bin/python -m uvicorn backend.public_demo:create_public_app --factory --host 127.0.0.1 --port 8016',
    cwd: '..',
    url: 'http://localhost:8016/health',
    gracefulShutdown: { signal: 'SIGINT', timeout: 3000 }
  }
})

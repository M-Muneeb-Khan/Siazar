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
      command: [
        '../.venv/bin/python -c',
        "'from tempfile import TemporaryDirectory; from pathlib import Path;",
        'from backend.api import create_app; import uvicorn;',
        'tmp = TemporaryDirectory();',
        'uvicorn.run(create_app(Path(tmp.name) / "acceptance.sqlite3"), host="127.0.0.1", port=8015)\'',
      ].join(' '),
      cwd: '../frontend',
      env: { PYTHONPATH: '..' },
      url: 'http://127.0.0.1:8015/api/v1/runs',
      gracefulShutdown: { signal: 'SIGINT', timeout: 3000 },
    },
    {
      command: 'npm run dev -- --port 5175',
      env: { SIAZAR_API_TARGET: 'http://127.0.0.1:8015' },
      url: 'http://127.0.0.1:5175',
      gracefulShutdown: { signal: 'SIGINT', timeout: 3000 },
    },
  ],
})

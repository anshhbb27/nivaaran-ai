import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { defineConfig } from '@playwright/test'

const baseURL = 'http://127.0.0.1:8769'
export default defineConfig({
  testDir: './e2e',
  workers: 1,
  retries: 0,
  reporter: 'list',
  use: {
    baseURL,
    launchOptions: { executablePath: process.env.NIVAARAN_CHROMIUM },
    trace: 'retain-on-failure',
  },
  webServer: {
    command: 'cd .. && python -m uvicorn app.main:app --host 127.0.0.1 --port 8769',
    env: { NIVAARAN_DB: join(tmpdir(), 'nivaaran-e2e-' + process.pid + '.sqlite3'), NIVAARAN_RATE_LIMIT: '500' },
    url: baseURL + '/api/health',
    reuseExistingServer: false,
  },
})

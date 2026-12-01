import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'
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
  webServer: [8769, 8770].map(port => ({
    command: 'cd .. && python -m uvicorn app.main:app --host 127.0.0.1 --port ' + port,
    env: {
      NIVAARAN_DB: join(tmpdir(), 'nivaaran-e2e-' + process.pid + '-' + port + '.sqlite3'),
      NIVAARAN_RATE_LIMIT: '500',
      ...(port === 8770 ? { NIVAARAN_DATASET: fileURLToPath(new URL('../tests/fixtures/unseen.json', import.meta.url)) } : {}),
    },
    url: 'http://127.0.0.1:' + port + '/api/health',
    reuseExistingServer: false,
  })),
})

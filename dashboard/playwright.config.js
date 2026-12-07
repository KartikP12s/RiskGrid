import { defineConfig } from '@playwright/test';

const executablePath = process.env.RISKGRID_CHROME_EXECUTABLE;

export default defineConfig({
  testDir: './e2e',
  workers: 1,
  use: {
    baseURL: 'http://127.0.0.1:8000',
    launchOptions: executablePath ? { executablePath } : {},
  },
  webServer: {
    command: 'uv run uvicorn riskgrid.api:app --host 127.0.0.1 --port 8000',
    cwd: '..',
    url: 'http://127.0.0.1:8000/api/v1/health',
    reuseExistingServer: !process.env.CI,
    env: { RISKGRID_DB: 'dashboard/test-results/positions.sqlite3' },
  },
});

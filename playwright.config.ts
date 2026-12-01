import { defineConfig } from '@playwright/test'

export default defineConfig({
  testDir: './tests/e2e',
  timeout: 60_000,
  retries: 0,
  use: {
    baseURL: 'http://localhost:5174',
    headless: true,
  },
  webServer: [
    {
      command:
        'rm -f e2e_apply_maxx.db && APP_URL=http://localhost:5174 DATABASE_URL=sqlite:///./e2e_apply_maxx.db AUTH_SECRET=e2e-test-secret uv run uvicorn backend.app.main:app --port 8001',
      url: 'http://localhost:8001/health',
      reuseExistingServer: false,
      timeout: 30_000,
    },
    {
      command: 'VITE_API_PROXY_TARGET=http://localhost:8001 npm run dev -- --port 5174 --bypass-lock',
      url: 'http://localhost:5174',
      reuseExistingServer: false,
      timeout: 30_000,
    },
  ],
})

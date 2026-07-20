const { defineConfig } = require('@playwright/test');
const path = require('path');


const python = process.env.PYTHON || (
  process.platform === 'win32'
    ? path.join('.venv', 'Scripts', 'python.exe')
    : 'python'
);


module.exports = defineConfig({
  testDir: './tests/e2e',
  timeout: 30_000,
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: process.env.CI ? [['line'], ['html', { open: 'never' }]] : 'list',
  use: {
    baseURL: 'http://127.0.0.1:8011',
    trace: 'retain-on-failure',
    screenshot: 'only-on-failure'
  },
  webServer: {
    command: `"${python}" -m uvicorn tests.e2e.app:app --host 127.0.0.1 --port 8011`,
    url: 'http://127.0.0.1:8011/dashboard',
    reuseExistingServer: !process.env.CI,
    timeout: 60_000
  },
  projects: [
    {
      name: 'chromium',
      use: { browserName: 'chromium' }
    }
  ]
});

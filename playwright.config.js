// Tests end-to-end: un navegador real contra la API y la web en local.
//
// Playwright arranca sus propios servidores en puertos aparte (no chocan con
// los de desarrollo). La API usa ficheros JSON en una carpeta temporal nueva,
// así cada ejecución empieza con la base de datos vacía.
//
// En local usa el Chrome instalado (channel: 'chrome'); en CI, el Chromium que
// instala `npx playwright install chromium`.

import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { defineConfig, devices } from '@playwright/test';

export const API_PORT = 8010;
const WEB_PORT = 5510;
const CI = Boolean(process.env.CI);

// En local, el Python del entorno virtual del backend; en CI, el de setup-python
const python = CI ? 'python' : 'backend/.venv/bin/python';

export default defineConfig({
  testDir: 'tests/e2e',
  timeout: 30_000,
  // Margen para máquinas lentas (CI) y el primer arranque de la API
  expect: { timeout: 10_000 },
  retries: CI ? 1 : 0,
  reporter: CI ? [['github'], ['list']] : 'list',
  use: {
    ...devices['Pixel 7'], // la app está pensada para el móvil
    baseURL: `http://127.0.0.1:${WEB_PORT}`,
    locale: 'es-ES',
    timezoneId: 'Europe/Madrid',
    trace: 'retain-on-failure',
  },
  projects: [{ name: 'movil', use: { channel: CI ? undefined : 'chrome' } }],
  webServer: [
    {
      command: `${python} -m uvicorn app.main:create_app --factory --app-dir backend --port ${API_PORT}`,
      url: `http://127.0.0.1:${API_PORT}/health`,
      env: {
        JWT_SECRET: 'secreto-solo-para-los-tests-e2e-de-32-bytes',
        DATA_DIR: mkdtempSync(join(tmpdir(), 'habit-tracker-e2e-')),
        CORS_ORIGINS: `http://127.0.0.1:${WEB_PORT}`,
        // Todos los tests van desde la misma IP y en pocos segundos: con los
        // límites de producción (5 cuentas y 60 peticiones por minuto) fallan
        // al azar según lo rápido que vaya la máquina. Los límites en sí se
        // prueban en backend/tests/test_ratelimit.py.
        SIGNUPS_PER_MINUTE: '1000',
        RATE_LIMIT_PER_MINUTE: '10000',
      },
      reuseExistingServer: false,
      timeout: 60_000,
    },
    {
      command: `${CI ? 'python' : 'python3'} scripts/serve_frontend.py --port ${WEB_PORT}`,
      url: `http://127.0.0.1:${WEB_PORT}`,
      reuseExistingServer: false,
    },
  ],
});

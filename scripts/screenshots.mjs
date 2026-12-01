// Genera las capturas del README (docs/screenshots/) con Playwright.
//
// Por defecto usa la web publicada y entra con "Probar demo" (crea un usuario
// demo temporal que se borra solo en 24 h). Para usar tu entorno local:
//   BASE_URL=http://127.0.0.1:5500 node scripts/screenshots.mjs
//
// Usa el Chrome instalado; si no lo tienes: npx playwright install chromium
// y CHANNEL= node scripts/screenshots.mjs

import { mkdirSync } from 'node:fs';

import { chromium, devices } from '@playwright/test';

const BASE_URL = process.env.BASE_URL ?? 'https://habitrackercarlos.netlify.app';
const CHANNEL = process.env.CHANNEL ?? 'chrome';
const OUT = 'docs/screenshots';

mkdirSync(OUT, { recursive: true });
const browser = await chromium.launch({ channel: CHANNEL || undefined });

async function phone(colorScheme) {
  const context = await browser.newContext({
    ...devices['Pixel 7'],
    deviceScaleFactor: 2,
    locale: 'es-ES',
    timezoneId: 'Europe/Madrid',
    colorScheme,
  });
  return context.newPage();
}

// 1) Pantalla de entrada
const entrance = await phone('light');
await entrance.goto(BASE_URL);
await entrance.getByRole('button', { name: /Probar demo/ }).waitFor();
await entrance.screenshot({ path: `${OUT}/entrada.png` });

// 2) Hoy, con la demo y un hábito marcado
await entrance.getByRole('button', { name: /Probar demo/ }).click();
// La API gratuita puede tardar en despertar
await entrance.locator('.habit-item').first().waitFor({ timeout: 90_000 });
await entrance.locator('.habit-item').first().click();
await entrance.getByText('1 de 4 hechos').waitFor();
await entrance.waitForTimeout(800); // deja terminar la animación del check
// Fuera los avisos flotantes (bienvenida, servidor despertando): tapan la lista
await entrance.evaluate(() => document.getElementById('toasts').replaceChildren());
await entrance.screenshot({ path: `${OUT}/hoy.png` });

// 3) Historial en modo oscuro, con la misma sesión
const session = await entrance.context().storageState();
const dark = await browser.newContext({
  ...devices['Pixel 7'],
  deviceScaleFactor: 2,
  locale: 'es-ES',
  timezoneId: 'Europe/Madrid',
  colorScheme: 'dark',
  storageState: session,
});
const history = await dark.newPage();
await history.goto(`${BASE_URL}/#historial`);
await history.locator('.history-card').first().waitFor({ timeout: 90_000 });
await history.screenshot({ path: `${OUT}/historial.png` });

await browser.close();
console.log(`Capturas guardadas en ${OUT}/: entrada.png, hoy.png, historial.png`);

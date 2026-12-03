// Capturas para el App Store y Google Play, con los tamaños que piden.
//
// Arranca su propia API (con datos en una carpeta temporal) y su propia web en
// puertos aparte, entra con «Probar demo» y fotografía las pantallas
// principales en cada tamaño. También genera la imagen destacada de Google Play.
//
// Uso (desde la raíz del repo):
//   node scripts/store-screenshots.mjs
// Salida: docs/store/screenshots/<tienda>/NN-pantalla.png

import { spawn } from 'node:child_process';
import { mkdirSync, mkdtempSync, readFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

import { chromium } from '@playwright/test';

const API_PORT = 8020;
const WEB_PORT = 5520;
const API = `http://127.0.0.1:${API_PORT}`;
const WEB = `http://127.0.0.1:${WEB_PORT}`;
const OUT = 'docs/store/screenshots';
const CHANNEL = process.env.CHANNEL ?? 'chrome';

// Tamaño en puntos CSS × escala = píxeles finales que pide cada tienda
const TARGETS = {
  'ios-6.9': { width: 440, height: 956, scale: 3, mobile: true }, // 1320×2868 (iPhone 6,9")
  'ios-ipad-13': { width: 1032, height: 1376, scale: 2, mobile: true }, // 2064×2752 (iPad 13")
  'android-phone': { width: 360, height: 640, scale: 3, mobile: true }, // 1080×1920 (16:9)
};

const python = process.env.CI ? 'python' : 'backend/.venv/bin/python';
const servers = [
  spawn(python, ['-m', 'uvicorn', 'app.main:create_app', '--factory', '--app-dir', 'backend', '--port', API_PORT], {
    env: {
      ...process.env,
      JWT_SECRET: 'secreto-solo-para-las-capturas-de-32-bytes',
      DATA_DIR: mkdtempSync(join(tmpdir(), 'habit-tracker-shots-')),
      CORS_ORIGINS: WEB,
    },
    stdio: 'ignore',
  }),
  spawn('python3', ['scripts/serve_frontend.py', '--port', WEB_PORT], { stdio: 'ignore' }),
];
const stop = () => servers.forEach((s) => s.kill());
process.on('exit', stop);

async function waitFor(url) {
  for (let i = 0; i < 100; i++) {
    try {
      if ((await fetch(url)).ok) return;
    } catch {
      // aún arrancando
    }
    await new Promise((r) => setTimeout(r, 200));
  }
  throw new Error(`No arranca ${url}`);
}

/** Quita lo que no debe salir en una captura de tienda (avisos, banner de demo). */
async function tidy(page) {
  await page.evaluate(() => {
    document.getElementById('toasts').replaceChildren();
    document.getElementById('demo-banner').hidden = true;
  });
  await page.waitForTimeout(400);
}

async function shoot(browser, name, target) {
  const dir = join(OUT, name);
  mkdirSync(dir, { recursive: true });
  const context = await browser.newContext({
    viewport: { width: target.width, height: target.height },
    deviceScaleFactor: target.scale,
    isMobile: target.mobile,
    hasTouch: true,
    locale: 'es-ES',
    timezoneId: 'Europe/Madrid',
  });
  const page = await context.newPage();
  const shot = (file) => page.screenshot({ path: join(dir, file) });

  // La web local habla con la API de las capturas
  await page.goto(WEB);
  await page.getByText('Servidor').click();
  await page.getByLabel('URL de la API').fill(API);
  await page.getByLabel('URL de la API').blur();
  await page.reload();

  await page.locator('.server-settings').evaluate((el) => (el.hidden = true));
  await shot('01-entrada.png');

  // Hoy, con la demo y dos hábitos marcados
  await page.getByRole('button', { name: /Probar demo/ }).click();
  await page.locator('.habit-item').first().waitFor();
  for (const item of await page.locator('.habit-item:not(.done)').all()) {
    if ((await page.locator('.habit-item.done').count()) >= 2) break;
    await item.click();
    await page.waitForTimeout(300);
  }
  await tidy(page);
  await shot('02-hoy.png');

  // Historial: rachas y heatmap
  await page.getByRole('link', { name: 'Historial' }).click();
  await page.locator('.history-card').first().waitFor();
  await tidy(page);
  await shot('03-historial.png');

  // Crear un hábito
  await page.getByRole('link', { name: 'Hábitos' }).click();
  await page.getByRole('button', { name: /Nuevo hábito/ }).click();
  const dialog = page.getByRole('dialog', { name: 'Nuevo hábito' });
  await dialog.getByLabel('Nombre').fill('Meditar 10 minutos');
  await dialog.getByRole('button', { name: 'Usar 🧘' }).click();
  await dialog.locator('label', { hasText: 'X días/semana' }).click();
  await tidy(page);
  await shot('04-nuevo-habito.png');
  await dialog.getByRole('button', { name: 'Cancelar' }).click();

  // Modo oscuro
  await page.emulateMedia({ colorScheme: 'dark' });
  await page.getByRole('link', { name: 'Hoy' }).click();
  await page.locator('.habit-item').first().waitFor();
  await tidy(page);
  await shot('05-modo-oscuro.png');

  await context.close();
  console.log(`✔ ${dir}`);
}

/** Imagen destacada de Google Play: 1024×500. */
async function featureGraphic(browser) {
  const page = await browser.newPage({ viewport: { width: 1024, height: 500 } });
  const icon = `data:image/png;base64,${readFileSync('frontend/icons/icon-512.png').toString('base64')}`;
  await page.setContent(`
    <body style="margin:0;width:1024px;height:500px;display:flex;align-items:center;gap:48px;
      padding:0 80px;box-sizing:border-box;background:linear-gradient(135deg,#16a34a,#0f1115);
      font-family:system-ui,-apple-system,sans-serif;color:#fff">
      <img src="${icon}" width="200" height="200" style="border-radius:44px">
      <div>
        <div style="font-size:88px;font-weight:800;line-height:1">Hábitos</div>
        <div style="font-size:36px;margin-top:18px;opacity:.9">Marca lo que hiciste hoy.<br>Mira crecer tus rachas.</div>
      </div>
    </body>`);
  await page.screenshot({ path: join(OUT, 'google-play-feature-graphic.png') });
  console.log(`✔ ${OUT}/google-play-feature-graphic.png`);
}

try {
  await Promise.all([waitFor(`${API}/health`), waitFor(WEB)]);
  const browser = await chromium.launch({ channel: CHANNEL || undefined });
  for (const [name, target] of Object.entries(TARGETS)) await shoot(browser, name, target);
  await featureGraphic(browser);
  await browser.close();
} finally {
  stop();
}

import { expect, test } from '@playwright/test';

const API = 'http://127.0.0.1:8010'; // API_PORT de playwright.config.js

/** Configura la URL de la API de pruebas en "Servidor" de la pantalla de entrada. */
async function useTestApi(page) {
  await page.goto('/');
  await page.getByText('Servidor').click();
  const apiUrl = page.getByLabel('URL de la API');
  await apiUrl.fill(API);
  await apiUrl.blur(); // se guarda en el evento change
}

test('crear cuenta, crear un hábito, marcarlo y ver una racha de 1 día', async ({ page }) => {
  // 1. Configurar: API de pruebas y cuenta nueva
  await useTestApi(page);
  await page.locator('label', { hasText: 'Crear cuenta' }).click();
  await page.locator('#auth-form').getByLabel('Email').fill(`e2e-${Date.now()}@ejemplo.com`);
  await page.locator('#auth-form').getByLabel('Contraseña').fill('contraseña-segura');
  await page.getByRole('button', { name: 'Crear cuenta' }).click();

  await expect(page.getByText('Aún no tienes hábitos.')).toBeVisible();

  // 2. Crear un hábito
  await page.getByRole('button', { name: 'Crear mi primer hábito' }).click();
  const dialog = page.getByRole('dialog', { name: 'Nuevo hábito' });
  await dialog.getByLabel('Nombre').fill('Leer 10 minutos');
  await dialog.getByRole('button', { name: 'Guardar' }).click();
  await expect(dialog).toBeHidden();
  await expect(page.locator('.manage-item', { hasText: 'Leer 10 minutos' })).toBeVisible();

  // 3. Marcarlo hoy
  await page.getByRole('link', { name: 'Hoy' }).click();
  const item = page.locator('.habit-item', { hasText: 'Leer 10 minutos' });
  await expect(item.getByRole('checkbox')).not.toBeChecked();
  await item.click();
  await expect(item.getByRole('checkbox')).toBeChecked();
  await expect(page.getByText('1 de 1 hechos')).toBeVisible();
  await expect(item.getByText('🔥 1 día')).toBeVisible();

  // 4. Ver la racha en el Historial (y que el check se guardó en la API)
  await page.getByRole('link', { name: 'Historial' }).click();
  const card = page.locator('.history-card', { hasText: 'Leer 10 minutos' });
  const currentStreak = card.locator('.stats-grid div', { hasText: 'Racha actual' }).locator('dd');
  await expect(currentStreak).toHaveText('1 día');
  await expect(card.locator('.cell.today.done')).toHaveCount(1);
});

test('"Probar demo" muestra la app con datos en un clic', async ({ page }) => {
  await useTestApi(page);
  await page.getByRole('button', { name: /Probar demo/ }).click();

  // Crear la demo siembra ~120 checks: le damos más margen
  await expect(page.getByText('Estás en una demo')).toBeVisible({ timeout: 20_000 });
  await expect(page.locator('.habit-item')).toHaveCount(4);
  await expect(page.getByText(/🔥 \d+ días/).first()).toBeVisible();
});

test('crear cuenta, exportar los datos y borrar la cuenta', async ({ page }) => {
  const email = `e2e-borrar-${Date.now()}@ejemplo.com`;
  const password = 'contraseña-segura';

  await useTestApi(page);
  await page.locator('label', { hasText: 'Crear cuenta' }).click();
  await page.locator('#auth-form').getByLabel('Email').fill(email);
  await page.locator('#auth-form').getByLabel('Contraseña').fill(password);
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await expect(page.getByText('Aún no tienes hábitos.')).toBeVisible();

  // 1. Exportar: descarga un JSON con la cuenta
  await page.getByRole('button', { name: 'Ajustes' }).click();
  const downloadPromise = page.waitForEvent('download');
  await page.getByRole('button', { name: /Exportar mis datos/ }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^habitos-\d{4}-\d{2}-\d{2}\.json$/);
  const exported = JSON.parse(await (await download.createReadStream()).toArray().then(Buffer.concat));
  expect(exported.user.email).toBe(email);
  expect(exported.habits).toEqual([]);

  // 2. Borrar: hace falta la contraseña y escribir BORRAR
  await page.getByRole('button', { name: 'Borrar cuenta' }).click();
  const dialog = page.getByRole('dialog', { name: 'Borrar cuenta' });
  const submit = dialog.getByRole('button', { name: 'Borrar cuenta' });
  await dialog.getByLabel('Contraseña').fill('contraseña-mala');
  await dialog.getByLabel(/Escribe BORRAR/).fill('borrar');
  await submit.click();
  await expect(dialog.getByText('Contraseña incorrecta')).toBeVisible();

  await dialog.getByLabel('Contraseña').fill(password);
  await submit.click();

  // 3. Vuelve a la pantalla de entrada y la cuenta ya no existe
  await expect(page.getByRole('button', { name: /Probar demo/ })).toBeVisible();
  await page.locator('label', { hasText: 'Entrar' }).click();
  await page.locator('#auth-form').getByLabel('Email').fill(email);
  await page.locator('#auth-form').getByLabel('Contraseña').fill(password);
  await page.getByRole('button', { name: 'Entrar' }).click();
  await expect(page.getByText('Email o contraseña incorrectos')).toBeVisible();
});

test('las páginas de privacidad y de borrar la cuenta son públicas', async ({ page }) => {
  await page.goto('/');
  await page.getByRole('link', { name: 'Privacidad' }).click();
  await expect(page.getByRole('heading', { name: 'Política de privacidad' })).toBeVisible();
  await page.getByRole('link', { name: 'Borrar tu cuenta' }).click();
  await expect(page.getByRole('heading', { name: 'Borrar tu cuenta de Hábitos' })).toBeVisible();
  await page.getByRole('link', { name: /Volver a Hábitos/ }).click();
  await expect(page.getByRole('button', { name: /Probar demo/ })).toBeVisible();
});

test('cambiar la contraseña cierra los otros dispositivos y "cerrar en todos" cierra este', async ({
  page,
  browser,
}) => {
  const email = `e2e-clave-${Date.now()}@ejemplo.com`;
  const auth = page.locator('#auth-form');

  // Móvil: crea la cuenta
  await useTestApi(page);
  await page.locator('label', { hasText: 'Crear cuenta' }).click();
  await auth.getByLabel('Email').fill(email);
  await auth.getByLabel('Contraseña').fill('contraseña-vieja');
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  await expect(page.getByText('Aún no tienes hábitos.')).toBeVisible();

  // Portátil: entra con la misma cuenta
  const laptop = await (await browser.newContext()).newPage();
  await useTestApi(laptop);
  await laptop.locator('#auth-form').getByLabel('Email').fill(email);
  await laptop.locator('#auth-form').getByLabel('Contraseña').fill('contraseña-vieja');
  await laptop.locator('#auth-submit').click();
  await expect(laptop.getByText('Aún no tienes hábitos.')).toBeVisible();

  // Móvil: cambia la contraseña y sigue dentro
  await page.getByRole('button', { name: 'Ajustes' }).click();
  await page.getByRole('button', { name: 'Cambiar contraseña' }).click();
  const dialog = page.getByRole('dialog', { name: 'Cambiar contraseña' });
  await dialog.getByLabel('Contraseña actual').fill('contraseña-vieja');
  await dialog.getByLabel('Contraseña nueva').fill('contraseña-nueva');
  await dialog.getByRole('button', { name: 'Guardar' }).click();
  await expect(page.getByText(/Contraseña cambiada/)).toBeVisible();
  await page.getByRole('link', { name: 'Hábitos' }).click();
  await expect(page.getByText('Aún no tienes hábitos. ¡Crea el primero!')).toBeVisible();

  // Portátil: su sesión ya no vale y vuelve a la entrada
  await laptop.getByRole('link', { name: 'Hábitos' }).click();
  await expect(laptop.getByText('Tu sesión ha caducado. Vuelve a entrar.')).toBeVisible();
  await laptop.context().close();

  // Móvil: cerrar sesión en todos los dispositivos lo saca también a él
  page.once('dialog', (d) => d.accept());
  await page.getByRole('button', { name: 'Ajustes' }).click();
  await page.getByRole('button', { name: 'Cerrar sesión en todos los dispositivos' }).click();
  await expect(page.getByRole('button', { name: /Probar demo/ })).toBeVisible();

  // Y entra con la contraseña nueva
  await auth.getByLabel('Email').fill(email);
  await auth.getByLabel('Contraseña').fill('contraseña-nueva');
  await page.locator('#auth-submit').click();
  await expect(page.getByText('Aún no tienes hábitos.')).toBeVisible();
});

test('sin cuenta funciona sin conexión y al crear la cuenta se suben los datos', async ({ page, context }) => {
  await useTestApi(page);
  // El service worker tiene que haber guardado la app antes de cortar la red
  await page.evaluate(() => navigator.serviceWorker.ready);

  await page.getByRole('button', { name: /Usar sin cuenta/ }).click();
  await expect(page.getByText(/Sin cuenta/).first()).toBeVisible();

  // 1. Sin red: crear un hábito y marcarlo hoy
  await context.setOffline(true);
  await page.getByRole('button', { name: 'Crear mi primer hábito' }).click();
  const dialog = page.getByRole('dialog', { name: 'Nuevo hábito' });
  await dialog.getByLabel('Nombre').fill('Leer sin red');
  await dialog.getByRole('button', { name: 'Guardar' }).click();
  await page.getByRole('link', { name: 'Hoy' }).click();
  const item = page.locator('.habit-item', { hasText: 'Leer sin red' });
  await item.click();
  await expect(item.getByText('🔥 1 día')).toBeVisible();

  // 2. Recargar sin red: la app sale de la caché y los datos siguen ahí
  await page.reload();
  await expect(item.getByRole('checkbox')).toBeChecked();
  await expect(item.getByText('🔥 1 día')).toBeVisible();

  // 3. Con red: crear la cuenta sube los datos
  await context.setOffline(false);
  await page.getByRole('button', { name: 'Crear cuenta' }).click();
  const auth = page.locator('#auth-form');
  await auth.getByLabel('Email').fill(`e2e-local-${Date.now()}@ejemplo.com`);
  await auth.getByLabel('Contraseña').fill('contraseña-segura');
  await page.locator('#auth-submit').click();
  await expect(page.getByText('Se ha subido a tu cuenta 1 hábito de este dispositivo ✔')).toBeVisible();

  // Ahora viene de la API, con su racha
  await expect(page.locator('#demo-banner')).toBeHidden();
  await expect(item.getByRole('checkbox')).toBeChecked();
  await expect(item.getByText('🔥 1 día')).toBeVisible();
  const local = await page.evaluate(
    () =>
      new Promise((resolve) => {
        const r = indexedDB.open('habitos-local');
        r.onsuccess = () => {
          const q = r.result.transaction('habits').objectStore('habits').count();
          q.onsuccess = () => resolve(q.result);
        };
      }),
  );
  expect(local).toBe(0); // el dispositivo quedó vacío
});

test('compartir la racha genera una imagen PNG de 1080×1080', async ({ page }) => {
  // Sin Web Share (como un ordenador): la imagen se descarga
  await page.addInitScript(() => {
    Object.defineProperty(navigator, 'canShare', { value: undefined });
  });
  await useTestApi(page);
  await page.getByRole('button', { name: /Probar demo/ }).click();
  await expect(page.locator('.habit-item')).toHaveCount(4, { timeout: 20_000 });
  await page.getByRole('link', { name: 'Historial' }).click();

  const downloadPromise = page.waitForEvent('download');
  await page
    .getByRole('button', { name: /^Compartir la racha de/ })
    .first()
    .click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toMatch(/^racha-[a-z0-9-]+\.png$/);

  const png = Buffer.concat(await (await download.createReadStream()).toArray());
  expect(png.subarray(1, 4).toString()).toBe('PNG');
  // Ancho y alto: bytes 16-23 de la cabecera IHDR
  expect([png.readUInt32BE(16), png.readUInt32BE(20)]).toEqual([1080, 1080]);
  await expect(page.getByText('Imagen descargada ✔')).toBeVisible();
});

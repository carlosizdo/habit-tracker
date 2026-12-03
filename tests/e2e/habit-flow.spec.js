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

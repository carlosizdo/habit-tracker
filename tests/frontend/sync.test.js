// @vitest-environment jsdom
// Subir los datos del modo sin cuenta al entrar. La API se simula.

import 'fake-indexeddb/auto';

import { beforeEach, describe, expect, it, vi } from 'vitest';

vi.mock('../../frontend/js/api.js', async (importOriginal) => {
  const real = await importOriginal();
  return { ...real, api: { ...real.api, importAccount: vi.fn() } };
});

const { api, ApiError } = await import('../../frontend/js/api.js');
const { clearSession, saveSession } = await import('../../frontend/js/config.js');
const { localStore } = await import('../../frontend/js/local-store.js');
const { uploadLocalData } = await import('../../frontend/js/sync.js');

function signIn({ isDemo = false } = {}) {
  saveSession({
    access_token: 't',
    expires_at: new Date(Date.now() + 86_400_000).toISOString(),
    user: { email: 'ana@ejemplo.com', is_demo: isDemo },
  });
}

beforeEach(async () => {
  document.body.innerHTML = '<div id="toasts"></div>';
  api.importAccount.mockReset();
  clearSession();
  await localStore.clear();
});

async function someLocalData() {
  const h = await localStore.createHabit({ name: 'Leer' });
  await localStore.setCheck(h.id, '2026-11-25', true);
  return h;
}

describe('uploadLocalData', () => {
  it('sube todo en una petición y vacía el dispositivo', async () => {
    const h = await someLocalData();
    signIn();
    api.importAccount.mockResolvedValue({ habits: 1, checks: 1 });

    expect(await uploadLocalData()).toBe(1);
    expect(api.importAccount).toHaveBeenCalledTimes(1);
    expect(api.importAccount).toHaveBeenCalledWith({
      habits: [h],
      checks: [{ habit_id: h.id, date: '2026-11-25', done: true }],
    });
    expect(await localStore.hasData()).toBe(false);
  });

  it('si falla, los datos se quedan en el dispositivo', async () => {
    await someLocalData();
    signIn();
    api.importAccount.mockRejectedValue(new ApiError(0, 'Sin conexión'));

    expect(await uploadLocalData()).toBe(0);
    expect(await localStore.hasData()).toBe(true);
    expect(document.getElementById('toasts').textContent).toMatch(/Se reintentará/);
  });

  it('no sube nada a una demo, sin sesión o si no hay datos', async () => {
    expect(await uploadLocalData()).toBe(0); // sin sesión ni datos
    signIn();
    expect(await uploadLocalData()).toBe(0); // sin datos
    await someLocalData();
    signIn({ isDemo: true });
    expect(await uploadLocalData()).toBe(0); // demo
    expect(api.importAccount).not.toHaveBeenCalled();
    expect(await localStore.hasData()).toBe(true);
  });

  it('dos llamadas a la vez suben una sola vez', async () => {
    await someLocalData();
    signIn();
    api.importAccount.mockResolvedValue({ habits: 1, checks: 1 });

    await Promise.all([uploadLocalData(), uploadLocalData()]);
    expect(api.importAccount).toHaveBeenCalledTimes(1);
  });
});

// @vitest-environment jsdom
// fake-indexeddb da una IndexedDB en memoria (jsdom no la trae).
// Los casos siguen a test_storage.py y test_api.py: el modo sin cuenta debe
// comportarse igual que la API.

import 'fake-indexeddb/auto';

import { beforeEach, describe, expect, it } from 'vitest';

import { localStore as store } from '../../frontend/js/local-store.js';

beforeEach(() => store.clear());

const DAY = '2026-11-25';

describe('hábitos', () => {
  it('crea con los mismos valores por defecto que la API', async () => {
    const h = await store.createHabit({ name: 'Leer' });
    expect(h).toMatchObject({ name: 'Leer', emoji: null, color: '#22c55e', archived: false });
    expect(h.frequency).toEqual({ type: 'daily' });
    expect(h.id).toMatch(/^[0-9a-f]{32}$/);
    expect(new Date(h.created_at).toISOString()).toBe(h.created_at);
  });

  it('lista por orden de creación y oculta los archivados', async () => {
    const a = await store.createHabit({ name: 'A' });
    await new Promise((r) => setTimeout(r, 2));
    const b = await store.createHabit({ name: 'B' });
    await store.archiveHabit(a.id);

    expect((await store.listHabits()).map((h) => h.name)).toEqual(['B']);
    expect((await store.listHabits(true)).map((h) => h.name)).toEqual(['A', 'B']);
    await store.unarchiveHabit(a.id);
    expect((await store.listHabits()).map((h) => h.id)).toEqual([a.id, b.id]);
  });

  it('actualiza solo los campos que se pasan', async () => {
    const h = await store.createHabit({ name: 'Leer', emoji: '📚' });
    const updated = await store.updateHabit(h.id, { frequency: { type: 'weekly', times_per_week: 3 } });
    expect(updated).toMatchObject({ name: 'Leer', emoji: '📚', frequency: { type: 'weekly', times_per_week: 3 } });
    expect(await store.listHabits()).toEqual([updated]);
  });

  it.each([
    [{ name: '' }],
    [{ name: 'x'.repeat(101) }],
    [{ name: 'Leer', color: 'rojo' }],
    [{ name: 'Leer', emoji: '123456789' }],
    [{ name: 'Leer', frequency: { type: 'weekly' } }],
    [{ name: 'Leer', frequency: { type: 'weekly', times_per_week: 8 } }],
    [{ name: 'Leer', frequency: { type: 'daily', times_per_week: 3 } }],
  ])('rechaza datos no válidos con 422: %j', async (payload) => {
    await expect(store.createHabit(payload)).rejects.toMatchObject({ status: 422 });
    expect(await store.listHabits(true)).toEqual([]);
  });

  it('un emoji compuesto cuenta como en Python (puntos de código)', async () => {
    await expect(store.createHabit({ name: 'Familia', emoji: '👨‍👩‍👧' })).resolves.toBeTruthy();
  });

  it('una edición no válida no cambia nada', async () => {
    const h = await store.createHabit({ name: 'Leer' });
    await expect(store.updateHabit(h.id, { color: 'mal' })).rejects.toMatchObject({ status: 422 });
    expect((await store.listHabits())[0].color).toBe('#22c55e');
  });

  it('404 si el hábito no existe', async () => {
    await expect(store.updateHabit('no-existe', { name: 'x' })).rejects.toMatchObject({ status: 404 });
    await expect(store.deleteHabit('no-existe')).rejects.toMatchObject({ status: 404 });
    await expect(store.setCheck('no-existe', DAY, true)).rejects.toMatchObject({ status: 404 });
  });
});

describe('checks', () => {
  it('marcar dos veces el mismo día lo reemplaza', async () => {
    const h = await store.createHabit({ name: 'Leer' });
    await store.setCheck(h.id, DAY, true);
    await store.setCheck(h.id, DAY, false);
    expect(await store.listChecks()).toEqual([{ habit_id: h.id, date: DAY, done: false }]);
  });

  it('filtra por fechas y por hábito', async () => {
    const a = await store.createHabit({ name: 'A' });
    const b = await store.createHabit({ name: 'B' });
    for (const day of ['2026-11-20', '2026-11-22', '2026-11-25']) await store.setCheck(a.id, day, true);
    await store.setCheck(b.id, '2026-11-22', true);

    const range = await store.listChecks({ start: '2026-11-21', end: '2026-11-24' });
    expect(range.map((c) => [c.date, c.habit_id])).toEqual([
      ['2026-11-22', a.id < b.id ? a.id : b.id],
      ['2026-11-22', a.id < b.id ? b.id : a.id],
    ]);
    expect((await store.listChecks({ habitId: b.id })).length).toBe(1);
    await expect(store.listChecks({ start: '2026-11-25', end: '2026-11-01' })).rejects.toMatchObject({
      status: 422,
    });
  });

  it('borrar un hábito borra sus checks y no los de otros', async () => {
    const a = await store.createHabit({ name: 'A' });
    const b = await store.createHabit({ name: 'B' });
    await store.setCheck(a.id, DAY, true);
    await store.setCheck(b.id, DAY, true);

    await store.deleteHabit(a.id);
    expect(await store.listHabits(true)).toEqual([b]);
    expect(await store.listChecks()).toEqual([{ habit_id: b.id, date: DAY, done: true }]);
  });
});

describe('estadísticas, exportar y vaciar', () => {
  it('allStats calcula las rachas de los hábitos activos', async () => {
    const a = await store.createHabit({ name: 'A' });
    const archived = await store.createHabit({ name: 'Archivado' });
    await store.archiveHabit(archived.id);
    for (const day of ['2026-11-23', '2026-11-24', DAY]) await store.setCheck(a.id, day, true);

    const stats = await store.allStats(DAY);
    expect(stats).toHaveLength(1);
    expect(stats[0]).toMatchObject({ habit_id: a.id, streak_unit: 'days', current_streak: 3, total_done: 3 });
  });

  it('exporta con la misma forma que la API e incluye los archivados', async () => {
    const h = await store.createHabit({ name: 'A' });
    await store.archiveHabit(h.id);
    await store.setCheck(h.id, DAY, true);

    const data = await store.exportData();
    expect(data.format_version).toBe(1);
    expect(data.habits.map((x) => x.name)).toEqual(['A']);
    expect(data.checks).toEqual([{ habit_id: h.id, date: DAY, done: true }]);
  });

  it('hasData y clear', async () => {
    expect(await store.hasData()).toBe(false);
    const h = await store.createHabit({ name: 'A' });
    await store.setCheck(h.id, DAY, true);
    expect(await store.hasData()).toBe(true);
    await store.clear();
    expect(await store.hasData()).toBe(false);
    expect(await store.listChecks()).toEqual([]);
  });
});

describe('store.js: elige el almacén en cada llamada', () => {
  it('sin cuenta usa el dispositivo y los dos almacenes tienen las mismas funciones', async () => {
    const { store: chosen, remoteStore } = await import('../../frontend/js/store.js');
    const { setLocalMode } = await import('../../frontend/js/config.js');

    expect(Object.keys(remoteStore).every((name) => typeof store[name] === 'function')).toBe(true);

    setLocalMode(true);
    const h = await chosen.createHabit({ name: 'En el dispositivo' });
    expect(await store.listHabits()).toEqual([h]);
    setLocalMode(false);
  });
});

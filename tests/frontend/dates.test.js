import { afterEach, describe, expect, it, vi } from 'vitest';

import { addDays, dayLabel, fromISO, isSameDay, today, toISO, weekStart } from '../../frontend/js/dates.js';

afterEach(() => {
  vi.useRealTimers();
});

describe('zona horaria de los tests', () => {
  it('es Europe/Madrid (la fija vitest.config.js)', () => {
    expect(Intl.DateTimeFormat().resolvedOptions().timeZone).toBe('Europe/Madrid');
  });
});

describe('toISO', () => {
  it('formatea con ceros a la izquierda', () => {
    expect(toISO(new Date(2026, 0, 5))).toBe('2026-01-05');
  });

  it('usa la fecha LOCAL: a las 00:30 en Madrid ya es el día siguiente', () => {
    // 23:30 UTC del 29 de noviembre = 00:30 del 30 en Madrid (UTC+1)
    const d = new Date('2026-11-29T23:30:00Z');
    expect(toISO(d)).toBe('2026-11-30');
    // El error que evitamos: toISOString() trabaja en UTC y daría "ayer"
    expect(d.toISOString().slice(0, 10)).toBe('2026-11-29');
  });

  it('también en verano (UTC+2)', () => {
    expect(toISO(new Date('2026-07-14T22:30:00Z'))).toBe('2026-07-15');
  });
});

describe('fromISO', () => {
  it('crea la medianoche local de ese día', () => {
    const d = fromISO('2026-11-30');
    expect([d.getFullYear(), d.getMonth(), d.getDate(), d.getHours()]).toEqual([2026, 10, 30, 0]);
  });

  it('es la inversa de toISO, incluido el día del cambio de hora', () => {
    for (const s of ['2026-01-01', '2026-03-29', '2026-10-25', '2026-12-31']) {
      expect(toISO(fromISO(s))).toBe(s);
    }
  });
});

describe('addDays', () => {
  it('cruza meses y años', () => {
    expect(toISO(addDays(fromISO('2026-12-31'), 1))).toBe('2027-01-01');
    expect(toISO(addDays(fromISO('2026-03-01'), -1))).toBe('2026-02-28');
  });

  it('no se descuadra con el cambio de hora (día de 23 h)', () => {
    expect(toISO(addDays(fromISO('2026-03-28'), 1))).toBe('2026-03-29');
    expect(toISO(addDays(fromISO('2026-03-29'), 1))).toBe('2026-03-30');
  });

  it('no modifica la fecha original', () => {
    const d = fromISO('2026-11-30');
    addDays(d, 5);
    expect(toISO(d)).toBe('2026-11-30');
  });
});

describe('weekStart (lunes, igual que el backend)', () => {
  it.each([
    ['2026-11-23', '2026-11-23'], // lunes
    ['2026-11-25', '2026-11-23'], // miércoles
    ['2026-11-29', '2026-11-23'], // domingo: pertenece a la semana anterior
    ['2027-01-01', '2026-12-28'], // cruza el año
  ])('%s → %s', (day, monday) => {
    expect(toISO(weekStart(fromISO(day)))).toBe(monday);
  });
});

describe('today y dayLabel', () => {
  it('today() es la medianoche local, no la UTC', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-29T23:30:00Z')); // 00:30 del 30 en Madrid
    const t = today();
    expect(toISO(t)).toBe('2026-11-30');
    expect(t.getHours()).toBe(0);
  });

  it('dice "Hoy", "Ayer" o el día de la semana', () => {
    vi.useFakeTimers();
    vi.setSystemTime(new Date('2026-11-25T10:00:00Z')); // miércoles
    expect(dayLabel(fromISO('2026-11-25'))).toBe('Hoy');
    expect(dayLabel(fromISO('2026-11-24'))).toBe('Ayer');
    expect(dayLabel(fromISO('2026-11-23'))).toBe('Lunes');
  });

  it('isSameDay ignora la hora', () => {
    expect(isSameDay(new Date(2026, 10, 30, 0, 1), new Date(2026, 10, 30, 23, 59))).toBe(true);
    expect(isSameDay(new Date(2026, 10, 30, 23, 59), new Date(2026, 11, 1, 0, 0))).toBe(false);
  });
});

// Los mismos casos que backend/tests/test_stats.py, uno a uno y con los mismos
// nombres: si el cálculo del frontend se separa del de la API, falla aquí.
// (vitest.config.js fija TZ=Europe/Madrid, como APP_TIMEZONE en producción.)

import { describe, expect, it } from 'vitest';

import { computeStats, dayNumber, round1, weekStartNumber } from '../../frontend/js/stats.js';

// Miércoles. La semana va del lunes 23 al domingo 29 de noviembre de 2026.
const TODAY = '2026-11-25';
const DAILY = { type: 'daily' };
const THREE_A_WEEK = { type: 'weekly', times_per_week: 3 };

const iso = (n) => new Date(n * 86_400_000).toISOString().slice(0, 10);
const plus = (date, days) => iso(dayNumber(date) + days);
const daysAgo = (n) => plus(TODAY, -n);

const makeHabit = (frequency = DAILY, created = '2026-01-01') => ({
  id: 'h1',
  name: 'Test',
  frequency,
  created_at: `${created}T00:00:00Z`,
});
const checks = (dates, done = true) => dates.map((date) => ({ habit_id: 'h1', date, done }));
const stats = (dates, { frequency = DAILY, created = '2026-01-01', extra = [] } = {}) =>
  computeStats(makeHabit(frequency, created), [...checks(dates), ...extra], TODAY);

it('week_start_is_monday', () => {
  const monday = dayNumber('2026-11-23');
  expect(weekStartNumber(dayNumber(TODAY))).toBe(monday);
  expect(weekStartNumber(monday)).toBe(monday);
  expect(weekStartNumber(dayNumber('2026-11-29'))).toBe(monday);
});

describe('diarios: rachas', () => {
  it('daily_no_checks', () => {
    const s = stats([]);
    expect([s.current_streak, s.best_streak, s.total_done]).toEqual([0, 0, 0]);
    expect(s.streak_unit).toBe('days');
  });

  it('daily_streak_including_today', () => {
    expect(stats([daysAgo(0), daysAgo(1), daysAgo(2)]).current_streak).toBe(3);
  });

  it('daily_today_pending_does_not_break_streak', () => {
    expect(stats([daysAgo(1), daysAgo(2)]).current_streak).toBe(2);
  });

  it('daily_missed_yesterday_breaks_streak', () => {
    expect(stats([daysAgo(2), daysAgo(3)]).current_streak).toBe(0);
  });

  it('daily_unchecked_days_are_ignored', () => {
    const s = stats([daysAgo(0)], { extra: checks([daysAgo(1)], false) });
    expect(s.current_streak).toBe(1);
    expect(s.total_done).toBe(1);
  });

  it('daily_future_days_are_ignored', () => {
    const s = stats([daysAgo(0), plus(TODAY, 1)]);
    expect(s.current_streak).toBe(1);
    expect(s.total_done).toBe(1);
  });

  it('daily_best_streak_is_longest_run', () => {
    const s = stats([0, 1, 5, 6, 7, 8, 20].map(daysAgo));
    expect(s.current_streak).toBe(2);
    expect(s.best_streak).toBe(4);
  });
});

describe('semanales: rachas', () => {
  const [MON, TUE, WED] = ['2026-11-23', '2026-11-24', '2026-11-25'];
  const lastWeek = (...offsets) => offsets.map((o) => plus('2026-11-16', o)); // 0 = lunes 16
  const twoWeeksAgo = (...offsets) => offsets.map((o) => plus('2026-11-09', o));
  const weekly = (dates) => stats(dates, { frequency: THREE_A_WEEK });

  it('weekly_current_week_met_counts', () => {
    const s = weekly([MON, TUE, WED, ...lastWeek(0, 2, 4)]);
    expect(s.streak_unit).toBe('weeks');
    expect(s.current_streak).toBe(2);
  });

  it('weekly_current_week_in_progress_does_not_break', () => {
    expect(weekly([MON, ...lastWeek(0, 2, 4), ...twoWeeksAgo(1, 3, 5)]).current_streak).toBe(2);
  });

  it('weekly_missed_last_week_breaks_streak', () => {
    const s = weekly([MON, ...lastWeek(0, 1), ...twoWeeksAgo(1, 3, 5)]);
    expect(s.current_streak).toBe(0);
    expect(s.best_streak).toBe(1);
  });

  it('weekly_best_streak_with_gap', () => {
    const older = [0, 1, 2].flatMap((w) => [0, 1, 2].map((d) => plus('2026-10-05', 7 * w + d)));
    const s = weekly([...older, MON, TUE, WED]);
    expect(s.current_streak).toBe(1);
    expect(s.best_streak).toBe(3);
  });
});

describe('porcentajes', () => {
  const range = (from, to) => Array.from({ length: to - from }, (_, i) => from + i);

  it('pct_all_done_is_100', () => {
    const s = stats(range(0, 30).map(daysAgo));
    expect(s.last_7_days_pct).toBe(100);
    expect(s.last_30_days_pct).toBe(100);
  });

  it('pct_today_pending_is_not_penalised', () => {
    expect(stats(range(1, 7).map(daysAgo)).last_7_days_pct).toBe(100);
  });

  it('pct_partial', () => {
    // Hechos hoy y 2 días más de los últimos 7 -> 3/7
    expect(stats([daysAgo(0), daysAgo(2), daysAgo(4)]).last_7_days_pct).toBe(42.9);
  });

  it('pct_new_habit_only_counts_days_since_creation', () => {
    expect(stats([daysAgo(0), daysAgo(1)], { created: daysAgo(1) }).last_30_days_pct).toBe(100);
  });

  it('pct_backfilled_day_before_creation_counts', () => {
    // Creado hoy, pero marcaste también ayer: la ventana empieza ayer
    const s = stats([daysAgo(0), daysAgo(1)], { created: TODAY });
    expect(s.last_7_days_pct).toBe(100);
    expect(s.current_streak).toBe(2);
  });

  it('pct_created_today_nothing_done_is_zero', () => {
    expect(stats([], { created: TODAY }).last_7_days_pct).toBe(0);
  });

  it('pct_weekly_target_and_cap', () => {
    const weekly = (dates) => stats(dates, { frequency: THREE_A_WEEK });
    expect(weekly([daysAgo(0), daysAgo(2), daysAgo(4)]).last_7_days_pct).toBe(100);
    expect(weekly(range(0, 7).map(daysAgo)).last_7_days_pct).toBe(100); // no pasa de 100 %
  });

  it('pct_weekly_partial', () => {
    // 30 días con objetivo 3/semana -> se esperan 3*30/7 ≈ 12.86; hechos 6 -> 46.7 %
    const s = stats([0, 3, 6, 9, 12, 15].map(daysAgo), { frequency: THREE_A_WEEK });
    expect(s.last_30_days_pct).toBe(46.7);
  });

  it('pct_rounds_half_to_even_like_python', () => {
    // 1 de 16 días = 6,25 %: Python redondea a 6.2 (al par), no a 6.3
    expect(stats([daysAgo(0)], { created: daysAgo(15) }).last_30_days_pct).toBe(6.2);
    expect(round1(6.25)).toBe(6.2);
    expect(round1(6.35)).toBe(6.3); // 6.35 es en realidad 6.3499…, igual que en Python
    expect(round1(42.857)).toBe(42.9);
  });
});

describe('zona horaria', () => {
  it('habit_start_uses_app_timezone', () => {
    // 23:30 UTC del 24 de noviembre = 00:30 del 25 en Madrid (UTC+1 en invierno)
    const habit = { id: 'h1', name: 'Nocturno', frequency: DAILY, created_at: '2026-11-24T23:30:00Z' };
    // En Madrid el hábito empieza el 25: 1 día esperado y 1 hecho -> 100 %
    expect(computeStats(habit, checks([TODAY]), TODAY).last_7_days_pct).toBe(100);
  });
});

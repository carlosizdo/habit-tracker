// Rachas y porcentajes: la misma lógica que backend/app/stats.py, para el modo
// sin cuenta (los datos están en el dispositivo y no hay servidor que calcule).
// tests/frontend/stats.test.js repite uno a uno los casos de test_stats.py.
//
// Reglas (detalladas en stats.py):
// - Diarios: días seguidos hasta hoy; si hoy aún no está marcado, se cuenta
//   hasta ayer (el día no ha terminado).
// - Semanales (X días/semana, de lunes a domingo): semanas seguidas con al
//   menos X días; la semana en curso suma si ya está cumplida y, si no, no rompe.
// - Porcentajes de 7 y 30 días: sin contar días anteriores al inicio del
//   hábito; hoy solo cuenta si ya está hecho; semanal sobre X·días/7, máx. 100 %.
//
// Los días se manejan como números (días desde 1970 en UTC): restar fechas así
// no se ve afectado por los cambios de hora.

import { toISO } from './dates.js';

const DAY_MS = 86_400_000;

/** 'YYYY-MM-DD' → número de día. */
export function dayNumber(iso) {
  const [y, m, d] = iso.split('-').map(Number);
  return Date.UTC(y, m - 1, d) / DAY_MS;
}

/** Lunes de la semana del día `n` (el 1-1-1970 fue jueves). */
export function weekStartNumber(n) {
  return n - ((((n + 3) % 7) + 7) % 7);
}

/**
 * Redondeo a 1 decimal idéntico a round(x, 1) de Python (para x >= 0).
 *
 * Python mira el valor decimal exacto del número: 6.35 es en realidad
 * 6.3499… y baja a 6.3, y un empate exacto como 6.25 va al par (6.2). En JS,
 * Math.round(x * 10) falla en los dos casos (6.35 * 10 da justo 63.5), así que
 * se trabaja con la expansión decimal exacta que da toFixed.
 */
export function round1(x) {
  const [int, dec] = x.toFixed(30).split('.');
  let tenths = Number(int) * 10 + Number(dec[0]);
  const rest = dec.slice(1);
  const half = '5'.padEnd(rest.length, '0');
  if (rest > half || (rest === half && tenths % 2 === 1)) tenths += 1;
  return tenths / 10;
}

// ---------- diarios ----------

function dailyCurrentStreak(done, today) {
  let day = done.has(today) ? today : today - 1;
  let streak = 0;
  while (done.has(day)) {
    streak++;
    day--;
  }
  return streak;
}

function bestRun(sortedNumbers, step) {
  let best = 0;
  let run = 0;
  let prev = null;
  for (const n of sortedNumbers) {
    run = prev !== null && n - prev === step ? run + 1 : 1;
    best = Math.max(best, run);
    prev = n;
  }
  return best;
}

// ---------- semanales ----------

function metWeeks(done, timesPerWeek) {
  const perWeek = new Map();
  for (const d of done) {
    const w = weekStartNumber(d);
    perWeek.set(w, (perWeek.get(w) || 0) + 1);
  }
  return new Set([...perWeek].filter(([, n]) => n >= timesPerWeek).map(([w]) => w));
}

function weeklyCurrentStreak(done, timesPerWeek, today) {
  const met = metWeeks(done, timesPerWeek);
  let week = weekStartNumber(today);
  if (!met.has(week)) week -= 7; // la semana en curso aún no está cumplida: no rompe
  let streak = 0;
  while (met.has(week)) {
    streak++;
    week -= 7;
  }
  return streak;
}

// ---------- porcentajes ----------

function completionPct(done, frequency, habitStart, today, windowDays) {
  const start = Math.max(today - (windowDays - 1), habitStart);
  const end = done.has(today) ? today : today - 1;
  if (end < start) return 0;

  const days = end - start + 1;
  let doneInWindow = 0;
  for (const d of done) if (d >= start && d <= end) doneInWindow++;

  const expected = frequency.type === 'daily' ? days : (frequency.times_per_week * days) / 7;
  return round1(Math.min(doneInWindow / expected, 1) * 100);
}

// ---------- todo junto ----------

/**
 * Mismo resultado que GET /habits/{id}/stats.
 * @param {{id: string, created_at: string, frequency: {type: string, times_per_week?: number}}} habit
 * @param {{date: string, done: boolean}[]} checks checks de este hábito
 * @param {string} todayISO "hoy" en hora local, 'YYYY-MM-DD'
 */
export function computeStats(habit, checks, todayISO) {
  const today = dayNumber(todayISO);
  const done = new Set(checks.filter((c) => c.done).map((c) => dayNumber(c.date)));
  for (const d of done) if (d > today) done.delete(d); // días futuros: se ignoran

  // created_at está en UTC: su primer día es el de la hora local del dispositivo
  const created = dayNumber(toISO(new Date(habit.created_at)));
  const habitStart = Math.min(created, ...done);
  const freq = habit.frequency;
  const daily = freq.type === 'daily';
  const sorted = [...done].sort((a, b) => a - b);

  return {
    habit_id: habit.id,
    streak_unit: daily ? 'days' : 'weeks',
    current_streak: daily ? dailyCurrentStreak(done, today) : weeklyCurrentStreak(done, freq.times_per_week, today),
    best_streak: daily
      ? bestRun(sorted, 1)
      : bestRun(
          [...metWeeks(done, freq.times_per_week)].sort((a, b) => a - b),
          7,
        ),
    last_7_days_pct: completionPct(done, freq, habitStart, today, 7),
    last_30_days_pct: completionPct(done, freq, habitStart, today, 30),
    total_done: done.size,
  };
}

// Utilidades de fechas en hora LOCAL.
//
// Ojo: Date.toISOString() convierte a UTC, y a las 00:30 en España eso
// todavía es "ayer". Por eso formateamos a mano con getFullYear/getMonth/getDate.

const pad = (n) => String(n).padStart(2, '0');

export function toISO(d) {
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
}

export function fromISO(s) {
  const [y, m, d] = s.split('-').map(Number);
  return new Date(y, m - 1, d);
}

export function today() {
  const d = new Date();
  d.setHours(0, 0, 0, 0);
  return d;
}

export function addDays(d, n) {
  const r = new Date(d);
  r.setDate(r.getDate() + n);
  return r;
}

/** Lunes de la semana de `d` (igual que en el backend). */
export function weekStart(d) {
  return addDays(d, -((d.getDay() + 6) % 7));
}

export function isSameDay(a, b) {
  return toISO(a) === toISO(b);
}

export function dayLabel(d) {
  const t = today();
  if (isSameDay(d, t)) return 'Hoy';
  if (isSameDay(d, addDays(t, -1))) return 'Ayer';
  const s = d.toLocaleDateString('es-ES', { weekday: 'long' });
  return s.charAt(0).toUpperCase() + s.slice(1);
}

export function formatLong(d) {
  return d.toLocaleDateString('es-ES', { day: 'numeric', month: 'long', year: 'numeric' });
}

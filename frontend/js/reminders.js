// Recordatorios diarios por hábito con notificaciones locales (solo en la app).
//
// Las notificaciones las programa el propio móvil: no hace falta servidor ni
// conexión. Por eso la hora de cada recordatorio se guarda en este dispositivo
// (localStorage), no en la cuenta: cada móvil decide si quiere avisos.

import { plugin } from './native.js';

const KEY = 'habit-tracker:reminders';

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    return {};
  }
}

function save(map) {
  try {
    localStorage.setItem(KEY, JSON.stringify(map));
  } catch {
    // Sin almacenamiento: el aviso sigue programado, solo no se recordará la hora
  }
}

/** ¿Se pueden programar recordatorios aquí? (Solo en la app nativa.) */
export function remindersSupported(scope = globalThis) {
  return Boolean(plugin('LocalNotifications', scope));
}

/** Id numérico estable para la notificación de un hábito (FNV-1a de 31 bits). */
export function notificationId(habitId) {
  let h = 0x811c9dc5;
  for (const ch of habitId) {
    h ^= ch.codePointAt(0);
    h = Math.imul(h, 0x01000193);
  }
  return (h >>> 0) & 0x7fffffff || 1;
}

/** 'HH:MM' o null. */
export function getReminder(habitId) {
  return load()[habitId] ?? null;
}

/** Lo que se le pasa a LocalNotifications.schedule (separado para testearlo). */
export function reminderNotification(habit, time) {
  const [hour, minute] = time.split(':').map(Number);
  return {
    id: notificationId(habit.id),
    title: habit.emoji ? `${habit.emoji} ${habit.name}` : habit.name,
    body: `¿Ya lo has hecho hoy? Márcalo en Hábitos.`,
    schedule: { on: { hour, minute }, allowWhileIdle: true },
    extra: { habitId: habit.id },
  };
}

async function ensurePermission(notifications) {
  let { display } = await notifications.checkPermissions();
  if (display === 'prompt' || display === 'prompt-with-rationale') {
    ({ display } = await notifications.requestPermissions());
  }
  if (display !== 'granted') {
    throw new Error('Activa las notificaciones de Hábitos en los ajustes del móvil para recibir recordatorios.');
  }
}

/** Programa (o cambia) el aviso diario de un hábito; `time` null lo quita. */
export async function setReminder(habit, time, scope = globalThis) {
  const notifications = plugin('LocalNotifications', scope);
  if (!notifications) return;
  const id = notificationId(habit.id);
  if (time) await ensurePermission(notifications);
  await notifications.cancel({ notifications: [{ id }] });
  if (time) await notifications.schedule({ notifications: [reminderNotification(habit, time)] });

  const map = load();
  if (time) map[habit.id] = time;
  else delete map[habit.id];
  save(map);
}

/** Quita el aviso de un hábito (al archivarlo o borrarlo). */
export function clearReminder(habit, scope = globalThis) {
  if (!getReminder(habit.id)) return Promise.resolve();
  return setReminder(habit, null, scope);
}

/** Quita todos los avisos (al cerrar sesión: eran de otra cuenta). */
export async function clearAllReminders(scope = globalThis) {
  const ids = Object.keys(load());
  save({});
  const notifications = plugin('LocalNotifications', scope);
  if (notifications && ids.length) {
    await notifications.cancel({ notifications: ids.map((habitId) => ({ id: notificationId(habitId) })) });
  }
}

/**
 * Los hábitos cambian de id al subir los datos del modo sin cuenta: se
 * vuelven a programar sus avisos con el id nuevo. `ids`: { idViejo: idNuevo }.
 */
export async function moveReminders(ids, habitsById, scope = globalThis) {
  const map = load();
  for (const [oldId, newId] of Object.entries(ids)) {
    const time = map[oldId];
    const habit = habitsById[newId];
    if (!time || !habit) continue;
    await setReminder({ id: oldId }, null, scope);
    await setReminder(habit, time, scope);
  }
}

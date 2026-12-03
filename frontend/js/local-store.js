// Almacén en el dispositivo (IndexedDB) para el modo sin cuenta.
//
// Tiene las mismas funciones que el cliente de la API (api.js) y devuelve los
// mismos datos, con las mismas validaciones y errores, así las vistas no saben
// cuál de los dos usan (ver store.js). Funciona sin conexión.
//
// - habits: un objeto por hábito, con la misma forma que devuelve la API.
// - checks: clave [habit_id, date], como la clave primaria de Postgres.

import { ApiError } from './api.js';
import { computeStats } from './stats.js';

const DB_NAME = 'habitos-local';
const DB_VERSION = 1;
const DEFAULT_COLOR = '#22c55e';

let dbPromise = null;

function openDb() {
  return new Promise((resolve, reject) => {
    const request = indexedDB.open(DB_NAME, DB_VERSION);
    request.onupgradeneeded = () => {
      const db = request.result;
      db.createObjectStore('habits', { keyPath: 'id' });
      db.createObjectStore('checks', { keyPath: ['habit_id', 'date'] });
    };
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
    // Otra pestaña tiene abierta una versión vieja de la base de datos
    request.onblocked = () => reject(new ApiError(0, 'Cierra las otras pestañas de la app y vuelve a intentarlo'));
  });
}

function db() {
  dbPromise ??= openDb().catch((err) => {
    dbPromise = null; // que el siguiente intento vuelva a probar
    throw err instanceof ApiError ? err : new ApiError(0, 'No se pueden guardar datos en este dispositivo');
  });
  return dbPromise;
}

const done = (request) =>
  new Promise((resolve, reject) => {
    request.onsuccess = () => resolve(request.result);
    request.onerror = () => reject(request.error);
  });

/** Ejecuta `work(stores)` en una transacción y espera a que se confirme. */
async function transaction(names, mode, work) {
  const tx = (await db()).transaction(names, mode);
  // Los manejadores van antes de nada: la transacción puede terminar en cuanto
  // no le quedan peticiones pendientes
  const completed = new Promise((resolve, reject) => {
    tx.oncomplete = resolve;
    tx.onabort = () => reject(tx.error ?? new ApiError(0, 'No se pudo guardar'));
  });
  const stores = Object.fromEntries(names.map((n) => [n, tx.objectStore(n)]));
  let result;
  try {
    result = await work(stores);
  } catch (err) {
    // Error a mitad (p. ej. 404): se deshace lo que se hubiera escrito
    try {
      tx.abort();
    } catch {
      // ya había terminado
    }
    completed.catch(() => {});
    throw err;
  }
  await completed;
  return result;
}

// ---------- validación (la misma que los modelos de la API) ----------

function invalid(message) {
  return new ApiError(422, message);
}

function validateHabit(h) {
  if (typeof h.name !== 'string' || h.name.length < 1 || h.name.length > 100) {
    throw invalid('El nombre debe tener entre 1 y 100 caracteres');
  }
  // len() de Python cuenta puntos de código, no unidades UTF-16 como .length
  if (h.emoji != null && [...h.emoji].length > 8) throw invalid('El emoji es demasiado largo');
  if (!/^#[0-9a-fA-F]{6}$/.test(h.color)) throw invalid('Color no válido');
  const f = h.frequency;
  if (f?.type === 'daily') {
    if (f.times_per_week != null) throw invalid('daily no admite times_per_week');
  } else if (f?.type === 'weekly') {
    if (!Number.isInteger(f.times_per_week) || f.times_per_week < 1 || f.times_per_week > 7) {
      throw invalid('weekly necesita times_per_week (1-7)');
    }
  } else {
    throw invalid('Frecuencia no válida');
  }
  return h;
}

function newId() {
  // Mismo formato que uuid4().hex de la API
  return crypto.randomUUID().replaceAll('-', '');
}

const notFound = () => new ApiError(404, 'Hábito no encontrado');
const byCreation = (a, b) => (a.created_at < b.created_at ? -1 : a.created_at > b.created_at ? 1 : 0);

// ---------- las mismas funciones que api.js ----------

export const localStore = {
  async listHabits(includeArchived = false) {
    const habits = await transaction(['habits'], 'readonly', (s) => done(s.habits.getAll()));
    return habits.sort(byCreation).filter((h) => includeArchived || !h.archived);
  },

  async createHabit(payload) {
    const habit = validateHabit({
      id: newId(),
      name: payload.name,
      emoji: payload.emoji ?? null,
      color: payload.color ?? DEFAULT_COLOR,
      frequency: payload.frequency ?? { type: 'daily' },
      created_at: new Date().toISOString(),
      archived: false,
    });
    await transaction(['habits'], 'readwrite', (s) => done(s.habits.put(habit)));
    return habit;
  },

  async updateHabit(habitId, changes) {
    return transaction(['habits'], 'readwrite', async (s) => {
      const habit = await done(s.habits.get(habitId));
      if (!habit) throw notFound();
      const updated = validateHabit({ ...habit, ...changes });
      await done(s.habits.put(updated));
      return updated;
    });
  },

  archiveHabit(habitId) {
    return this.updateHabit(habitId, { archived: true });
  },

  unarchiveHabit(habitId) {
    return this.updateHabit(habitId, { archived: false });
  },

  async deleteHabit(habitId) {
    await transaction(['habits', 'checks'], 'readwrite', async (s) => {
      if (!(await done(s.habits.get(habitId)))) throw notFound();
      // Todas las claves [habitId, *]: sus checks
      const range = IDBKeyRange.bound([habitId, ''], [habitId, '￿']);
      await done(s.checks.delete(range));
      await done(s.habits.delete(habitId));
    });
    return null;
  },

  async listChecks({ start, end, habitId } = {}) {
    if (start && end && start > end) throw invalid('start no puede ser posterior a end');
    const checks = await transaction(['checks'], 'readonly', (s) => done(s.checks.getAll()));
    return checks
      .filter((c) => (!habitId || c.habit_id === habitId) && (!start || c.date >= start) && (!end || c.date <= end))
      .sort((a, b) => (a.date === b.date ? (a.habit_id < b.habit_id ? -1 : 1) : a.date < b.date ? -1 : 1));
  },

  async setCheck(habitId, day, isDone) {
    const check = { habit_id: habitId, date: day, done: Boolean(isDone) };
    await transaction(['habits', 'checks'], 'readwrite', async (s) => {
      if (!(await done(s.habits.get(habitId)))) throw notFound();
      await done(s.checks.put(check));
    });
    return check;
  },

  /** Estadísticas de los hábitos activos, como GET /stats?today=… */
  async allStats(today) {
    const [habits, checks] = await Promise.all([this.listHabits(), this.listChecks()]);
    return habits.map((h) =>
      computeStats(
        h,
        checks.filter((c) => c.habit_id === h.id),
        today,
      ),
    );
  },

  // ---------- solo en local ----------

  /** Todo lo guardado, con la misma forma que GET /auth/me/export. */
  async exportData() {
    const [habits, checks] = await Promise.all([this.listHabits(true), this.listChecks()]);
    return { format_version: 1, exported_at: new Date().toISOString(), user: null, habits, checks };
  },

  async hasData() {
    const n = await transaction(['habits'], 'readonly', (s) => done(s.habits.count()));
    return n > 0;
  },

  async clear() {
    await transaction(['habits', 'checks'], 'readwrite', async (s) => {
      await done(s.habits.clear());
      await done(s.checks.clear());
    });
  },
};

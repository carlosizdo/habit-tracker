// Subir a la cuenta lo que se guardó en el dispositivo en el modo sin cuenta.
//
// Se intenta al entrar o crear una cuenta (no en la demo, que se borra en
// 24 h) y, si falló, cada vez que se abre la app con sesión. Va en una sola
// petición (POST /auth/me/import) y el servidor lo guarda todo o nada; solo
// cuando confirma se vacía el dispositivo.

import { api } from './api.js';
import { getSession } from './config.js';
import { localStore } from './local-store.js';
import { moveReminders, remindersSupported } from './reminders.js';
import { plural, toast } from './ui.js';

let running = null;

/** Devuelve cuántos hábitos se subieron (0 si no había nada o falló). */
export function uploadLocalData() {
  // Dos llamadas seguidas (entrar + arrancar) no deben subir dos veces
  running ??= upload().finally(() => (running = null));
  return running;
}

async function upload() {
  const session = getSession();
  if (!session || session.isDemo) return 0;
  try {
    if (!(await localStore.hasData())) return 0;
    const { habits, checks } = await localStore.exportData();
    const result = await api.importAccount({ habits, checks });
    await localStore.clear();
    if (remindersSupported()) {
      // Los hábitos subidos tienen otro id: sus avisos pasan al nuevo
      // (Si falla, los datos ya están subidos: no es motivo para avisar de un error)
      await api
        .listHabits(true)
        .then((habits) => moveReminders(result.ids ?? {}, Object.fromEntries(habits.map((h) => [h.id, h]))))
        .catch(() => {});
    }
    toast(
      `Se ${result.habits === 1 ? 'ha' : 'han'} subido a tu cuenta ${plural(result.habits, 'hábito', 'hábitos')} de este dispositivo ✔`,
      'success',
      5000,
    );
    return result.habits;
  } catch (err) {
    // Los datos siguen en el dispositivo: se reintenta la próxima vez
    if (err.status !== 401) {
      toast(
        `No se pudieron subir los datos de este dispositivo (${err.message}). Se reintentará al volver a abrir la app.`,
        'error',
        6000,
      );
    }
    return 0;
  }
}

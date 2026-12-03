// Dónde viven los datos: en la API (con cuenta) o en el dispositivo (sin cuenta).
//
// Las vistas usan siempre `store` y no saben cuál hay detrás: las dos
// implementaciones tienen las mismas funciones y devuelven lo mismo.

import { api } from './api.js';
import { isLocalMode } from './config.js';
import { localStore } from './local-store.js';

/** La API remota, con las funciones de datos que comparte con localStore. */
export const remoteStore = {
  listHabits: api.listHabits,
  createHabit: api.createHabit,
  updateHabit: api.updateHabit,
  archiveHabit: api.archiveHabit,
  unarchiveHabit: api.unarchiveHabit,
  deleteHabit: api.deleteHabit,
  listChecks: api.listChecks,
  setCheck: api.setCheck,
  allStats: api.allStats,
};

const current = () => (isLocalMode() ? localStore : remoteStore);

/** Se decide en cada llamada: al entrar o salir del modo sin cuenta no hay que recargar. */
export const store = Object.fromEntries(
  Object.keys(remoteStore).map((name) => [name, (...args) => current()[name](...args)]),
);

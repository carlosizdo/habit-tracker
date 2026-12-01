// Cliente de la API. Todas las llamadas al backend pasan por aquí.

import { clearSession, getApiUrl, getSession } from './config.js';
import { toast } from './ui.js';

// El plan gratuito de Render duerme la API tras 15 min sin uso. Si una
// petición tarda, avisamos (una sola vez) de que el servidor está despertando.
const SLOW_MS = 4000;
let wakeNoticeShown = false;

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.status = status;
  }
}

function formatDetail(detail) {
  if (!detail) return '';
  if (typeof detail === 'string') return detail;
  if (Array.isArray(detail)) return detail.map((d) => d.msg).join('. ');
  return '';
}

/**
 * @param {object} [opts]
 * @param {boolean} [opts.auth=true] false en login/registro/demo (aún no hay sesión)
 */
async function request(method, path, body, { auth = true } = {}) {
  const headers = {};
  if (auth) {
    const session = getSession();
    if (!session) {
      window.dispatchEvent(new CustomEvent('auth:expired'));
      throw new ApiError(401, 'Inicia sesión para continuar');
    }
    headers.Authorization = `Bearer ${session.token}`;
  }
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  const slowTimer = setTimeout(() => {
    if (wakeNoticeShown) return;
    wakeNoticeShown = true;
    toast('Despertando el servidor… la primera carga puede tardar hasta un minuto', 'info', 8000);
  }, SLOW_MS);

  let res;
  try {
    res = await fetch(getApiUrl().replace(/\/+$/, '') + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, navigator.onLine ? 'No se pudo conectar con la API' : 'Sin conexión a internet');
  } finally {
    clearTimeout(slowTimer);
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    if (res.status === 401 && auth) {
      // Sesión caducada o inválida: volvemos a la pantalla de entrada
      clearSession();
      window.dispatchEvent(new CustomEvent('auth:expired'));
      throw new ApiError(401, 'Tu sesión ha caducado. Vuelve a entrar.');
    }
    throw new ApiError(res.status, formatDetail(data?.detail) || `Error ${res.status}`);
  }
  return data;
}

const id = encodeURIComponent;

function query(params) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== null && v !== '') q.set(k, v);
  }
  const s = q.toString();
  return s ? `?${s}` : '';
}

export const api = {
  register: (email, password) => request('POST', '/auth/register', { email, password }, { auth: false }),
  login: (email, password) => request('POST', '/auth/login', { email, password }, { auth: false }),
  demo: () => request('POST', '/auth/demo', undefined, { auth: false }),

  listHabits: (includeArchived = false) => request('GET', `/habits${query({ include_archived: includeArchived })}`),
  createHabit: (habit) => request('POST', '/habits', habit),
  updateHabit: (habitId, changes) => request('PATCH', `/habits/${id(habitId)}`, changes),
  archiveHabit: (habitId) => request('POST', `/habits/${id(habitId)}/archive`),
  unarchiveHabit: (habitId) => request('POST', `/habits/${id(habitId)}/unarchive`),
  deleteHabit: (habitId) => request('DELETE', `/habits/${id(habitId)}`),

  listChecks: ({ start, end, habitId } = {}) => request('GET', `/checks${query({ start, end, habit_id: habitId })}`),
  setCheck: (habitId, day, done) => request('PUT', `/checks/${id(habitId)}/${day}`, { done }),

  allStats: (today) => request('GET', `/stats${query({ today })}`),
};

// Cliente de la API. Todas las llamadas al backend pasan por aquí.

import { clearSession, getApiUrl, getSession } from './config.js';
import { toast } from './ui.js';

// El plan gratuito de Render duerme la API tras 15 min sin uso y tarda hasta
// ~50 s en despertar. Pasado TIMEOUT_MS abortamos con un mensaje claro en vez
// de dejar la app esperando para siempre (p. ej. si se corta la red a medias).
export const TIMEOUT_MS = 60_000;

// Si una acción (guardar, marcar…) tarda, avisamos una vez con un aviso. Las
// cargas (GET) ya lo muestran en su propio esqueleto de carga (ui.skeleton).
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
    if (wakeNoticeShown || method === 'GET') return;
    wakeNoticeShown = true;
    toast('Despertando el servidor… puede tardar hasta un minuto', 'info', 8000);
  }, SLOW_MS);

  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), TIMEOUT_MS);

  let res, data;
  try {
    res = await fetch(getApiUrl().replace(/\/+$/, '') + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: controller.signal,
    });
    // El timeout cubre también la lectura del cuerpo
    data = res.status === 204 ? null : await res.json().catch(() => null);
  } catch {
    if (controller.signal.aborted) {
      throw new ApiError(0, 'El servidor no responde. Si llevaba un rato sin usarse, prueba de nuevo en un momento.');
    }
    throw new ApiError(0, navigator.onLine ? 'No se pudo conectar con la API' : 'Sin conexión a internet');
  } finally {
    clearTimeout(slowTimer);
    clearTimeout(timeout);
  }

  if (res.status === 204) return null;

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
  /** Devuelve una sesión nueva: las demás quedan cerradas. */
  changePassword: (currentPassword, newPassword) =>
    request('POST', '/auth/password', { current_password: currentPassword, new_password: newPassword }),
  logoutAll: () => request('POST', '/auth/logout-all'),
  /** Suma a la cuenta hábitos y checks (los del modo sin cuenta o un JSON exportado). */
  importAccount: (data) => request('POST', '/auth/me/import', data),
  exportAccount: () => request('GET', '/auth/me/export'),
  /** Las demo no tienen contraseña: `password` puede ir vacío. */
  deleteAccount: (password) => request('DELETE', '/auth/me', password ? { password } : undefined),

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

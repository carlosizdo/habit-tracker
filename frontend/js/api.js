// Cliente de la API. Todas las llamadas al backend pasan por aquí.

import { getConfig } from './config.js';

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

async function request(method, path, body) {
  const { apiUrl, token } = getConfig();
  if (!apiUrl || !token) {
    throw new ApiError(0, 'Configura la URL de la API y el token en Ajustes');
  }

  const headers = { Authorization: `Bearer ${token}` };
  if (body !== undefined) headers['Content-Type'] = 'application/json';

  let res;
  try {
    res = await fetch(apiUrl.replace(/\/+$/, '') + path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, 'No se pudo conectar con la API');
  }

  if (res.status === 204) return null;
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    const message =
      res.status === 401 ? 'Token inválido: revísalo en Ajustes' : formatDetail(data?.detail) || `Error ${res.status}`;
    throw new ApiError(res.status, message);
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

// Configuración de la conexión y sesión del usuario.
//
// Se guarda en localStorage de este dispositivo:
// - apiUrl: a qué API hablar (por defecto la de producción, o la local en desarrollo).
// - session: el token de acceso (JWT), cuándo caduca y el usuario (email, si es demo).
// - localMode: true si se usa la app sin cuenta (datos en IndexedDB, ver local-store.js).

import { isNativeApp } from './platform.js';

const KEY = 'habit-tracker:config';

// Desarrollo local: la web servida en este ordenador. La app de Android también
// se sirve desde https://localhost, pero no es desarrollo (ver platform.js).
export const IS_LOCAL = !isNativeApp() && ['localhost', '127.0.0.1'].includes(location.hostname);

// URL por defecto: en local, el uvicorn de desarrollo; publicada, la API de Render.
const PRODUCTION_API_URL = 'https://habit-tracker-api-tn2e.onrender.com';
export const DEFAULT_API_URL = IS_LOCAL ? 'http://127.0.0.1:8000' : PRODUCTION_API_URL;

function load() {
  try {
    return JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    // localStorage bloqueado o JSON corrupto: seguimos con valores por defecto
    return {};
  }
}

function store(data) {
  try {
    localStorage.setItem(KEY, JSON.stringify(data));
  } catch {
    // Sin almacenamiento (modo privado): la sesión dura solo mientras la pestaña esté abierta
  }
}

// Copia en memoria por si localStorage no funciona
let memory = load();

export function getApiUrl() {
  // La URL guardada solo cuenta en local (el campo "Servidor" solo existe ahí):
  // así un valor antiguo nunca deja a nadie apuntando a otra API en producción
  return (IS_LOCAL && memory.apiUrl) || DEFAULT_API_URL;
}

export function setApiUrl(apiUrl) {
  memory = { ...memory, apiUrl: apiUrl || undefined };
  store(memory);
}

/** Sesión activa o null si no hay o ha caducado. */
export function getSession() {
  const session = memory.session;
  if (!session?.token) return null;
  if (session.expiresAt && new Date(session.expiresAt) <= new Date()) return null;
  return session;
}

/** Guarda la respuesta de /auth/login, /auth/register o /auth/demo. */
export function saveSession({ access_token, expires_at, user }) {
  memory = {
    ...memory,
    localMode: undefined, // con sesión se usa la API
    session: { token: access_token, expiresAt: expires_at, email: user.email, isDemo: user.is_demo },
  };
  store(memory);
}

export function clearSession() {
  const { session, ...rest } = memory;
  memory = rest;
  store(memory);
}

/** ¿Se está usando la app sin cuenta? (Los datos están en el dispositivo.) */
export function isLocalMode() {
  return Boolean(memory.localMode) && !getSession();
}

export function setLocalMode(on) {
  memory = { ...memory, localMode: on || undefined };
  store(memory);
}

// Configuración de la conexión con la API.
//
// La URL y el token se guardan en localStorage del dispositivo (nunca en el
// repo, que es público). La primera vez que abras la app te los pedirá.

const KEY = 'habit-tracker:config';

const IS_LOCAL = ['localhost', '127.0.0.1'].includes(location.hostname);

// URL por defecto: en local, el uvicorn de desarrollo; publicada, la API de Render.
const PRODUCTION_API_URL = 'https://habit-tracker-api-tn2e.onrender.com';
export const DEFAULT_API_URL = IS_LOCAL ? 'http://127.0.0.1:8000' : PRODUCTION_API_URL;

export function getConfig() {
  let saved = {};
  try {
    saved = JSON.parse(localStorage.getItem(KEY)) || {};
  } catch {
    // localStorage bloqueado o JSON corrupto: seguimos con valores por defecto
  }
  return {
    apiUrl: saved.apiUrl || DEFAULT_API_URL,
    token: saved.token || '',
  };
}

export function saveConfig({ apiUrl, token }) {
  try {
    localStorage.setItem(KEY, JSON.stringify({ apiUrl, token }));
  } catch {
    // Sin almacenamiento (modo privado): la config dura solo esta sesión
  }
}

export function isConfigured() {
  const { apiUrl, token } = getConfig();
  return Boolean(apiUrl && token);
}

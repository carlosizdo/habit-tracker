// Punto de entrada: navegación por pestañas (#hoy, #historial, #habitos)
// y diálogo de ajustes.

import { setupAccount, syncAccountSection } from './account.js';
import { setupAuthScreen, showAuthScreen } from './auth.js';
import { clearSession, getSession, isLocalMode, setLocalMode } from './config.js';
import { setupInstall } from './install.js';
import { clearAllReminders } from './reminders.js';
import { uploadLocalData } from './sync.js';
import { toast } from './ui.js';
import * as habitsView from './views/habits.js';
import * as historyView from './views/history.js';
import * as todayView from './views/today.js';

const VIEWS = {
  hoy: { title: 'Hoy', module: todayView },
  historial: { title: 'Historial', module: historyView },
  habitos: { title: 'Hábitos', module: habitsView },
};

const viewEl = document.getElementById('view');
const titleEl = document.getElementById('view-title');
let pendingOptions = {};

const ctx = {
  /** Cambia de pestaña pasando opciones a la vista (p. ej. { create: true }). */
  navigate(tab, options = {}) {
    pendingOptions = options;
    if (currentTab() === tab) render();
    else location.hash = tab;
  },
  refresh: () => render(),
};

function currentTab() {
  const tab = location.hash.slice(1);
  return tab in VIEWS ? tab : 'hoy';
}

// Cada render cancela el anterior. Las vistas reciben `signal` y, tras cada
// await, comprueban `signal.aborted` antes de tocar el DOM: así una respuesta
// lenta de una pestaña que ya dejaste no pisa la vista nueva.
let currentRender = null;

async function render() {
  currentRender?.abort();
  const controller = new AbortController();
  currentRender = controller;

  const tab = currentTab();
  const { title, module } = VIEWS[tab];
  titleEl.textContent = title;
  document.title = `${title} · Hábitos`;
  document.querySelectorAll('.tab-bar a').forEach((a) => {
    if (a.dataset.tab === tab) a.setAttribute('aria-current', 'page');
    else a.removeAttribute('aria-current');
  });

  const options = pendingOptions;
  pendingOptions = {};
  viewEl.replaceChildren();
  await module.render(viewEl, ctx, { ...options, signal: controller.signal });
}

// ---------- diálogos ----------

document.querySelectorAll('dialog [data-close]').forEach((btn) => {
  btn.addEventListener('click', () => btn.closest('dialog').close());
});

const settingsDialog = document.getElementById('settings-dialog');
const demoBanner = document.getElementById('demo-banner');

function openSettings() {
  document.getElementById('account-label').textContent = isLocalMode() ? 'Usando la app' : 'Sesión iniciada como';
  document.getElementById('account-email').textContent = isLocalMode()
    ? 'Sin cuenta (datos en este dispositivo)'
    : getSession()?.isDemo
      ? 'Usuario demo (temporal)'
      : (getSession()?.email ?? '');
  syncAccountSection();
  settingsDialog.showModal();
}

function signOut({ message = '', mode } = {}) {
  // Los avisos eran de los hábitos de esta cuenta. Los del modo sin cuenta se
  // quedan: sus datos siguen en el dispositivo (y se suben si crea una cuenta)
  if (!isLocalMode()) clearAllReminders().catch(() => {});
  clearSession();
  // Salir del modo sin cuenta no borra los datos del dispositivo
  setLocalMode(false);
  settingsDialog.open && settingsDialog.close();
  currentRender?.abort();
  viewEl.replaceChildren();
  showAuthScreen({ message, mode });
}

document.getElementById('open-settings').addEventListener('click', openSettings);
document.getElementById('logout-btn').addEventListener('click', () => signOut());
// En la demo o sin cuenta, "Crear cuenta" sale y abre el registro
document.getElementById('demo-signup').addEventListener('click', () => signOut({ mode: 'register' }));
setupAccount({
  closeSettings: () => settingsDialog.open && settingsDialog.close(),
  onDeleted: () => signOut(),
  onLoggedOut: () => signOut({ mode: 'login' }),
});
window.addEventListener('auth:expired', () => {
  if (!document.body.classList.contains('signed-out')) {
    signOut({ message: 'Tu sesión ha caducado. Vuelve a entrar.', mode: 'login' });
  }
});

const BANNERS = {
  demo: '🧪 Estás en una <strong>demo</strong>: los datos se borran en 24 h.',
  local: '📱 <strong>Sin cuenta</strong>: tus datos están solo en este dispositivo.',
};

function showApp() {
  document.body.classList.remove('signed-out');
  document.getElementById('auth-screen').hidden = true;
  viewEl.hidden = false;
  const banner = isLocalMode() ? 'local' : getSession()?.isDemo ? 'demo' : null;
  demoBanner.hidden = !banner;
  if (banner) document.getElementById('banner-text').innerHTML = BANNERS[banner];
  render();
}

// ---------- arranque ----------

setupInstall();
setupAuthScreen((user) => {
  if (!location.hash) location.hash = 'hoy';
  toast(
    user.local
      ? 'Tus datos se guardan en este dispositivo 📱'
      : user.is_demo
        ? '¡Bienvenido a la demo! 👋'
        : 'Sesión iniciada ✔',
    'success',
  );
  showApp();
  if (!user.local) syncLocalData();
});
const signedIn = () => Boolean(getSession()) || isLocalMode();
window.addEventListener('hashchange', () => signedIn() && render());

/** Sube lo guardado sin cuenta y, si había algo, repinta la vista con ello. */
async function syncLocalData() {
  if ((await uploadLocalData()) > 0 && getSession()) render();
}

if (signedIn()) {
  showApp();
  // Si una subida anterior falló, se reintenta al abrir la app
  if (getSession()) syncLocalData();
} else showAuthScreen();

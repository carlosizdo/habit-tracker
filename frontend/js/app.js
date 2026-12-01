// Punto de entrada: navegación por pestañas (#hoy, #historial, #habitos)
// y diálogo de ajustes.

import { api } from './api.js';
import { getConfig, isConfigured, saveConfig } from './config.js';
import { setupInstall } from './install.js';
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
const settingsForm = document.getElementById('settings-form');
const settingsError = document.getElementById('settings-error');

function openSettings() {
  const { apiUrl, token } = getConfig();
  settingsForm.apiUrl.value = apiUrl;
  settingsForm.token.value = token;
  settingsError.hidden = true;
  settingsDialog.showModal();
}

settingsForm.addEventListener('submit', async (e) => {
  e.preventDefault();
  const apiUrl = settingsForm.apiUrl.value.trim();
  const token = settingsForm.token.value.trim();
  if (!apiUrl || !token) {
    settingsError.textContent = 'Rellena la URL y el token';
    settingsError.hidden = false;
    return;
  }

  saveConfig({ apiUrl, token });
  const submit = settingsForm.querySelector('[type=submit]');
  submit.disabled = true;
  try {
    await api.listHabits();
    settingsDialog.close();
    toast('Conectado ✔', 'success');
    render();
  } catch (err) {
    settingsError.textContent = err.message;
    settingsError.hidden = false;
  } finally {
    submit.disabled = false;
  }
});

document.getElementById('open-settings').addEventListener('click', openSettings);

// ---------- arranque ----------

setupInstall();
window.addEventListener('hashchange', render);
render();
if (!isConfigured()) openSettings();

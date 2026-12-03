// Pantalla de entrada: "Probar demo", iniciar sesión y crear cuenta.

import { api } from './api.js';
import { DEFAULT_API_URL, getApiUrl, IS_LOCAL, saveSession, setApiUrl, setLocalMode } from './config.js';

const form = document.getElementById('auth-form');
const errorEl = document.getElementById('auth-error');
const submitBtn = document.getElementById('auth-submit');
const demoBtn = document.getElementById('demo-btn');
const localBtn = document.getElementById('local-btn');
const passwordHint = document.getElementById('password-hint');
const apiUrlInput = document.getElementById('api-url');

let onSignedIn = () => {};

function mode() {
  return document.querySelector('input[name="auth-mode"]:checked').value;
}

function setMode(value) {
  document.querySelector(`input[name="auth-mode"][value="${value}"]`).checked = true;
  syncMode();
}

function syncMode() {
  const register = mode() === 'register';
  submitBtn.textContent = register ? 'Crear cuenta' : 'Entrar';
  form.password.autocomplete = register ? 'new-password' : 'current-password';
  passwordHint.hidden = !register;
  showError('');
}

function showError(message) {
  errorEl.textContent = message;
  errorEl.hidden = !message;
}

/** Deshabilita los botones mientras dura `task` y muestra sus errores. */
async function busy(button, busyText, task) {
  const original = button.textContent;
  button.disabled = demoBtn.disabled = submitBtn.disabled = true;
  button.textContent = busyText;
  showError('');
  try {
    const response = await task();
    saveSession(response);
    form.reset();
    onSignedIn(response.user);
  } catch (err) {
    showError(err.message);
  } finally {
    button.disabled = demoBtn.disabled = submitBtn.disabled = false;
    button.textContent = original;
  }
}

export function setupAuthScreen(callback) {
  onSignedIn = callback;

  // El campo "Servidor" solo tiene sentido en desarrollo local
  document.getElementById('server-settings').hidden = !IS_LOCAL;
  // Solo se guarda si cambia respecto a la de por defecto
  apiUrlInput.value = getApiUrl();
  apiUrlInput.addEventListener('change', () => {
    const value = apiUrlInput.value.trim();
    setApiUrl(value && value !== DEFAULT_API_URL ? value : '');
  });

  document.querySelectorAll('input[name="auth-mode"]').forEach((r) => r.addEventListener('change', syncMode));
  syncMode();

  demoBtn.addEventListener('click', () =>
    // Render puede tardar en despertar: el texto avisa de que no está colgado
    busy(demoBtn, 'Preparando la demo… (hasta 1 min si el servidor dormía)', () => api.demo()),
  );

  // Sin cuenta: no hace falta el servidor, los datos van a IndexedDB
  localBtn.addEventListener('click', () => {
    setLocalMode(true);
    showError('');
    onSignedIn({ local: true, is_demo: false });
  });

  form.addEventListener('submit', (e) => {
    e.preventDefault();
    const email = form.email.value.trim();
    const password = form.password.value;
    if (!email || !password) return showError('Rellena el email y la contraseña');
    if (mode() === 'register' && password.length < 8) {
      return showError('La contraseña debe tener al menos 8 caracteres');
    }
    const register = mode() === 'register';
    busy(submitBtn, register ? 'Creando cuenta…' : 'Entrando…', () =>
      register ? api.register(email, password) : api.login(email, password),
    );
  });
}

/** Muestra la pantalla de entrada; `options.mode` = 'login' | 'register'. */
export function showAuthScreen({ message = '', mode: initialMode } = {}) {
  document.body.classList.add('signed-out');
  // Solo un <main> visible a la vez (lectores de pantalla y "saltar al contenido")
  document.getElementById('auth-screen').hidden = false;
  document.getElementById('view').hidden = true;
  if (initialMode) setMode(initialMode);
  showError(message);
}

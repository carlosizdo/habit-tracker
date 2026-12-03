// Ajustes: cambiar la contraseña, cerrar sesión en todos los dispositivos y
// «Tus datos» (exportar todos los datos y borrar la cuenta, RGPD).

import { api } from './api.js';
import { getSession, isLocalMode, saveSession } from './config.js';
import { localStore } from './local-store.js';
import { toast } from './ui.js';

const CONFIRM_WORD = 'BORRAR';

/** Descarga `data` como fichero JSON. */
export function downloadJson(data, filename) {
  const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  // Algunos navegadores leen el blob después del clic: lo soltamos más tarde
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/** ¿Lo escrito confirma el borrado? Admite minúsculas y espacios alrededor. */
export function isConfirmed(text) {
  return text.trim().toUpperCase() === CONFIRM_WORD;
}

/** Ajusta Ajustes a la sesión: las demo no tienen contraseña ni otros dispositivos. */
export function syncAccountSection() {
  const local = isLocalMode();
  const noPassword = local || Boolean(getSession()?.isDemo);
  document.getElementById('change-password-btn').hidden = noPassword;
  document.getElementById('logout-all-btn').hidden = noPassword;
  document.getElementById('logout-btn').textContent = local ? 'Salir' : 'Cerrar sesión';
  document.getElementById('delete-account-btn').textContent = local ? 'Borrar datos del dispositivo' : 'Borrar cuenta';
}

function setupChangePassword(closeSettings) {
  const dialog = document.getElementById('password-dialog');
  const form = document.getElementById('password-form');
  const submitBtn = document.getElementById('password-submit');
  const errorEl = document.getElementById('password-error');
  const showError = (message) => {
    errorEl.textContent = message;
    errorEl.hidden = !message;
  };

  document.getElementById('change-password-btn').addEventListener('click', () => {
    form.reset();
    showError('');
    closeSettings();
    dialog.showModal();
    form.current.focus();
  });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (!form.current.value) return showError('Escribe tu contraseña actual');
    if (form.new.value.length < 8) return showError('La contraseña nueva debe tener al menos 8 caracteres');
    submitBtn.disabled = true;
    showError('');
    try {
      // La respuesta trae una sesión nueva: este dispositivo sigue dentro
      saveSession(await api.changePassword(form.current.value, form.new.value));
      dialog.close();
      toast('Contraseña cambiada. Se ha cerrado la sesión en tus otros dispositivos.', 'success', 4000);
    } catch (err) {
      showError(err.message);
    } finally {
      submitBtn.disabled = false;
    }
  });
}

function setupLogoutAll(onLoggedOut) {
  const button = document.getElementById('logout-all-btn');
  button.addEventListener('click', async () => {
    if (!confirm('¿Cerrar la sesión en todos tus dispositivos, también en este?')) return;
    button.disabled = true;
    try {
      await api.logoutAll();
      toast('Sesión cerrada en todos los dispositivos', 'success', 4000);
      onLoggedOut();
    } catch (err) {
      toast(err.message, 'error');
    } finally {
      button.disabled = false;
    }
  });
}

/**
 * @param {object} hooks
 * @param {() => void} hooks.closeSettings cierra el diálogo de ajustes
 * @param {() => void} hooks.onDeleted     vuelve a la pantalla de entrada
 * @param {() => void} hooks.onLoggedOut   ídem, tras cerrar sesión en todos lados
 */
export function setupAccount({ closeSettings, onDeleted, onLoggedOut }) {
  setupChangePassword(closeSettings);
  setupLogoutAll(onLoggedOut);

  const exportBtn = document.getElementById('export-btn');
  const dialog = document.getElementById('delete-dialog');
  const form = document.getElementById('delete-form');
  const passwordField = document.getElementById('delete-password-field');
  const submitBtn = document.getElementById('delete-submit');
  const errorEl = document.getElementById('delete-error');

  const showError = (message) => {
    errorEl.textContent = message;
    errorEl.hidden = !message;
  };
  // Sin contraseña que pedir: la demo y el modo sin cuenta
  const isDemo = () => isLocalMode() || Boolean(getSession()?.isDemo);
  const sync = () => {
    submitBtn.disabled = !isConfirmed(form.confirm.value) || (!isDemo() && !form.password.value);
  };

  exportBtn.addEventListener('click', async () => {
    exportBtn.disabled = true;
    try {
      const data = isLocalMode() ? await localStore.exportData() : await api.exportAccount();
      downloadJson(data, `habitos-${data.exported_at.slice(0, 10)}.json`);
      toast('Datos exportados ✔', 'success');
    } catch (err) {
      toast(err.message, 'error');
    } finally {
      exportBtn.disabled = false;
    }
  });

  document.getElementById('delete-account-btn').addEventListener('click', () => {
    form.reset();
    showError('');
    // Las demo no tienen contraseña
    passwordField.hidden = isDemo();
    const local = isLocalMode();
    document.getElementById('delete-title').textContent = local ? 'Borrar datos del dispositivo' : 'Borrar cuenta';
    submitBtn.textContent = local ? 'Borrar datos' : 'Borrar cuenta';
    document.getElementById('delete-what').textContent = local
      ? 'Se borrarán todos los hábitos y el historial guardados en este dispositivo.'
      : 'Se borrarán tu cuenta, tus hábitos y todo tu historial.';
    sync();
    closeSettings();
    dialog.showModal();
    (isDemo() ? form.confirm : form.password).focus();
  });

  form.addEventListener('input', sync);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (submitBtn.disabled) return;
    const label = submitBtn.textContent;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Borrando…';
    showError('');
    try {
      const local = isLocalMode();
      if (local) await localStore.clear();
      else await api.deleteAccount(isDemo() ? undefined : form.password.value);
      dialog.close();
      toast(local ? 'Datos del dispositivo borrados' : 'Tu cuenta y todos tus datos se han borrado', 'success', 4000);
      onDeleted();
    } catch (err) {
      showError(err.message);
      sync();
    } finally {
      submitBtn.textContent = label;
    }
  });
}

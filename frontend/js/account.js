// Ajustes → «Tus datos»: exportar todos los datos y borrar la cuenta (RGPD).

import { api } from './api.js';
import { getSession } from './config.js';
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

/**
 * @param {object} hooks
 * @param {() => void} hooks.closeSettings cierra el diálogo de ajustes
 * @param {() => void} hooks.onDeleted     vuelve a la pantalla de entrada
 */
export function setupAccount({ closeSettings, onDeleted }) {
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
  const isDemo = () => Boolean(getSession()?.isDemo);
  const sync = () => {
    submitBtn.disabled = !isConfirmed(form.confirm.value) || (!isDemo() && !form.password.value);
  };

  exportBtn.addEventListener('click', async () => {
    exportBtn.disabled = true;
    try {
      const data = await api.exportAccount();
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
    sync();
    closeSettings();
    dialog.showModal();
    (isDemo() ? form.confirm : form.password).focus();
  });

  form.addEventListener('input', sync);

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    if (submitBtn.disabled) return;
    submitBtn.disabled = true;
    submitBtn.textContent = 'Borrando…';
    showError('');
    try {
      await api.deleteAccount(isDemo() ? undefined : form.password.value);
      dialog.close();
      toast('Tu cuenta y todos tus datos se han borrado', 'success', 4000);
      onDeleted();
    } catch (err) {
      showError(err.message);
      sync();
    } finally {
      submitBtn.textContent = 'Borrar cuenta';
    }
  });
}

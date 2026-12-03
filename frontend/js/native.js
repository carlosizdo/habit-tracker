// Funciones del móvil (vibración, compartir) con alternativa en la web.
//
// En la app, Capacitor expone los plugins nativos en window.Capacitor.Plugins
// (no hace falta importar nada ni un bundler). En el navegador no existen:
// cada función usa lo que ofrezca la web o no hace nada.

import { isNativeApp } from './platform.js';

/** Plugin nativo por nombre, o undefined fuera de la app. */
export function plugin(name, scope = globalThis) {
  return isNativeApp(scope) ? scope.Capacitor.Plugins?.[name] : undefined;
}

// ---------- vibración ----------

/**
 * Pequeña vibración de respuesta. `kind`: 'light' al marcar, 'success' al
 * completar el día. Nunca falla: si no hay vibración, no pasa nada.
 */
export async function haptic(kind = 'light', scope = globalThis) {
  try {
    const haptics = plugin('Haptics', scope);
    if (haptics) {
      if (kind === 'success') await haptics.notification({ type: 'SUCCESS' });
      else await haptics.impact({ style: 'LIGHT' });
    } else {
      scope.navigator?.vibrate?.(kind === 'success' ? [15, 60, 25] : 10);
    }
  } catch {
    // La vibración es un extra: un fallo no debe molestar
  }
}

// ---------- compartir ----------

function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result).split(',')[1]);
    reader.onerror = () => reject(reader.error);
    reader.readAsDataURL(blob);
  });
}

function download(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.append(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}

/**
 * Comparte una imagen con el menú de compartir del sistema.
 * - App: se guarda en la caché del móvil (Filesystem) y se comparte ese fichero.
 * - Web con Web Share (móviles): navigator.share con el fichero.
 * - Si no: se descarga.
 * Devuelve 'shared', 'downloaded' o 'cancelled'.
 */
export async function shareImage(blob, { filename, title, text }) {
  const filesystem = plugin('Filesystem');
  const share = plugin('Share');
  try {
    if (filesystem && share) {
      const { uri } = await filesystem.writeFile({
        path: filename,
        data: await blobToBase64(blob),
        directory: 'CACHE',
      });
      await share.share({ title, text, files: [uri], dialogTitle: title });
      return 'shared';
    }
    const file = new File([blob], filename, { type: blob.type });
    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ title, text, files: [file] });
      return 'shared';
    }
  } catch (err) {
    // Cerrar el menú de compartir no es un error
    if (err?.name === 'AbortError' || /cancel/i.test(err?.message ?? '')) return 'cancelled';
    throw err;
  }
  download(blob, filename);
  return 'downloaded';
}

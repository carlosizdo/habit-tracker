// Registro del service worker y botón "Instalar app".
//
// - Android / Chrome: el navegador lanza `beforeinstallprompt`; lo guardamos
//   y mostramos un botón que abre el diálogo de instalación.
// - iPhone / Safari: no hay API de instalación; mostramos cómo hacerlo a mano.
// - Si la app ya está instalada (modo standalone), no mostramos nada.
// - Dentro de la app nativa (Capacitor) no hay nada que instalar ni service
//   worker: los ficheros ya están en el móvil y se actualizan con la app.

import { isNativeApp } from './platform.js';

const section = document.getElementById('install-section');
const button = document.getElementById('install-btn');
const iosHint = document.getElementById('ios-install-hint');

const isStandalone = window.matchMedia('(display-mode: standalone)').matches || window.navigator.standalone === true;
const isIOS = /iphone|ipad|ipod/i.test(navigator.userAgent);

let deferredPrompt = null;

export function setupInstall() {
  if (isNativeApp()) return;

  if ('serviceWorker' in navigator) {
    window.addEventListener('load', () => {
      navigator.serviceWorker.register('sw.js').catch((err) => console.warn('Service worker no registrado:', err));
    });
  }

  if (isStandalone) return;

  if (isIOS) {
    section.hidden = false;
    iosHint.hidden = false;
  }

  window.addEventListener('beforeinstallprompt', (e) => {
    e.preventDefault();
    deferredPrompt = e;
    section.hidden = false;
    button.hidden = false;
  });

  button.addEventListener('click', async () => {
    if (!deferredPrompt) return;
    deferredPrompt.prompt();
    await deferredPrompt.userChoice;
    deferredPrompt = null;
    button.hidden = true;
    section.hidden = !isIOS;
  });

  window.addEventListener('appinstalled', () => {
    section.hidden = true;
  });
}

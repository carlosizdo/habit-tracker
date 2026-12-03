// Service worker: permite abrir la app sin conexión y la hace instalable.
//
// Estrategia "network first" para los ficheros de la propia web:
//   1. Intenta la red (así siempre tienes la última versión tras desplegar).
//   2. Si no hay red, sirve la copia guardada en caché.
// Las llamadas a la API (otro dominio) no se tocan: van siempre a la red.
//
// Si cambias la lista SHELL, sube VERSION para que se borre la caché vieja.

const VERSION = 'v9';
const CACHE = `habitos-${VERSION}`;

const SHELL = [
  './',
  'index.html',
  'manifest.webmanifest',
  'css/styles.css',
  'js/app.js',
  'js/account.js',
  'js/auth.js',
  'js/api.js',
  'js/config.js',
  'js/local-store.js',
  'js/native.js',
  'js/platform.js',
  'js/reminders.js',
  'js/stats.js',
  'js/streak-image.js',
  'js/store.js',
  'js/sync.js',
  'js/dates.js',
  'js/heatmap.js',
  'js/install.js',
  'js/ui.js',
  'js/views/today.js',
  'js/views/habits.js',
  'js/views/habit-form.js',
  'js/views/history.js',
  'icons/icon-192.png',
  'icons/icon-512.png',
  'icons/apple-touch-icon.png',
];

self.addEventListener('install', (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== self.location.origin) return;

  event.respondWith(
    fetch(request)
      .then((response) => {
        if (response.ok) {
          const copy = response.clone();
          caches.open(CACHE).then((cache) => cache.put(request, copy));
        }
        return response;
      })
      .catch(async () => {
        const cached = await caches.match(request, { ignoreSearch: true });
        if (cached) return cached;
        if (request.mode === 'navigate') return caches.match('index.html');
        return Response.error();
      }),
  );
});

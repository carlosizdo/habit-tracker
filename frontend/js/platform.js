// ¿Se ejecuta dentro de la app nativa (Capacitor) o en un navegador?
//
// Dentro de la app, Capacitor inyecta window.Capacitor antes de que carguen
// nuestros scripts (no hace falta importar @capacitor/core ni un bundler) y
// sirve los ficheros de frontend/ desde el propio móvil:
// - iOS: capacitor://localhost
// - Android: https://localhost  ← parece desarrollo local, por eso hay que
//   distinguirlo: en la app se usa siempre la API de producción.

/** @param {any} [scope] para los tests; por defecto, globalThis */
export function isNativeApp(scope = globalThis) {
  return Boolean(scope.Capacitor?.isNativePlatform?.());
}

/** 'ios', 'android' o 'web'. */
export function platform(scope = globalThis) {
  return isNativeApp(scope) ? scope.Capacitor.getPlatform() : 'web';
}

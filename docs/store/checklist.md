# Checklist para publicar en el App Store y Google Play

Marca cada punto al hacerlo. Lo que dice **(tú)** necesita tus cuentas, tu
dinero o tus datos y no se puede automatizar desde el repo.

## 0. Antes de nada

- [ ] **(tú)** Decidir el nombre comercial (propuesta: «Hábitos: rachas diarias»; ver [textos-es.md](textos-es.md)).
- [ ] **(tú)** Confirmar el identificador `com.carlosizdo.habitos`. **No se puede cambiar** una vez publicada la app. Si cambia: `capacitor.config.json`, `android/app/build.gradle` (`namespace` y `applicationId`), la carpeta `android/app/src/main/java/com/carlosizdo/habitos/` y `PRODUCT_BUNDLE_IDENTIFIER` en Xcode.
- [x] Rellenar el responsable y el email de contacto en `frontend/privacidad.html` y `frontend/borrar-cuenta.html`. Si publicas como empresa o autónomo, pon el nombre completo o la razón social.
- [ ] Publicar la web con esas páginas: `git push origin main:release`. Las tiendas comprueban que las URLs de privacidad y de borrado de cuenta funcionan. (Netlify publica desde la rama `release`; el plan gratuito permite unas 20 publicaciones al mes.)
- [ ] **(tú)** Crear la cuenta de prueba para los revisores y apuntarla **solo** en las consolas ([revisores.md](revisores.md)).

## 1. Apple (App Store)

Coste: **Apple Developer Program, 99 USD al año** (obligatorio para publicar y para probar en un iPhone real con notificaciones).

- [ ] **(tú)** Darse de alta en el Apple Developer Program (developer.apple.com).
- [ ] **(tú)** Activar Xcode en el Mac (necesita contraseña de administrador):
      `sudo xcode-select -s /Applications/Xcode.app/Contents/Developer` y `sudo xcodebuild -license accept`.
- [ ] `npm run cap:sync` y `npx cap open ios`.
- [ ] **(tú)** En Xcode → target *App* → *Signing & Capabilities*: elegir tu equipo (**Team ID**). Esto escribe `DEVELOPMENT_TEAM` en el proyecto; se puede subir al repo (no es secreto).
- [ ] Probar en el simulador y en un iPhone: demo, sin cuenta, sin conexión, recordatorio (aceptar el permiso), compartir racha, borrar cuenta.
- [ ] **(tú)** En App Store Connect: crear la app con el bundle id, nombre, idioma principal español.
- [ ] Ficha: textos de [textos-es.md](textos-es.md) (y [texts-en.md](texts-en.md) si se publica en inglés), capturas de `docs/store/screenshots/ios-6.9/` y `ios-ipad-13/` (la app funciona en iPad, así que Apple pide capturas de iPad).
- [ ] *App Privacy*: respuestas de [privacidad-formularios.md](privacidad-formularios.md).
- [ ] *Age rating*: 4+. Precio: gratis.
- [ ] Subir la versión: en Xcode, *Product → Archive* → *Distribute App* → App Store Connect.
- [ ] Probar con **TestFlight** (opcional pero recomendable).
- [ ] Notas para el revisor ([revisores.md](revisores.md)) y enviar a revisión.

## 2. Google (Google Play)

Coste: **25 USD, un solo pago** (cuenta de desarrollador de Google Play) + verificación de identidad.

- [ ] **(tú)** Crear la cuenta de desarrollador en play.google.com/console y verificar la identidad.
- [ ] **(tú)** Instalar Android Studio (gratis), `npm run cap:sync` y `npx cap open android`.
- [ ] Probar en el emulador y en un móvil Android (lo mismo que en iPhone).
- [ ] **(tú)** Crear la clave de subida (*upload key*) con Android Studio (*Build → Generate Signed App Bundle*). **Guárdala fuera del repo y haz copia**: sin ella no se pueden publicar actualizaciones (el `.gitignore` ya ignora `*.jks` y `*.keystore`). Activar *Play App Signing* (Google guarda la clave de firma final).
- [ ] Generar el `.aab` de *release* y subirlo.
- [ ] Ficha: textos, icono de 512×512 (`frontend/icons/icon-512.png`), imagen destacada (`docs/store/screenshots/google-play-feature-graphic.png`) y capturas de `docs/store/screenshots/android-phone/`.
- [ ] *Contenido de la app*: seguridad de los datos, público objetivo, anuncios, clasificación, acceso para revisores y URL de borrado de cuenta ([privacidad-formularios.md](privacidad-formularios.md)).
- [ ] **Prueba cerrada obligatoria (cuentas personales nuevas):** antes de poder publicar en producción, Google exige una prueba cerrada con **al menos 12 testers** que se hayan unido y la hayan mantenido **14 días seguidos**. Crear la pista de prueba cerrada, invitar a 12+ personas (lista de emails o Grupo de Google) y no quitarla hasta pasar los 14 días. Después, solicitar el acceso a producción (Google pregunta cómo fue la prueba).
- [ ] Publicar en producción.

## 3. Cada actualización

- [ ] Subir `MARKETING_VERSION`/`CURRENT_PROJECT_VERSION` en Xcode y `versionName`/`versionCode` en `android/app/build.gradle` (`versionCode` siempre debe crecer).
- [ ] `npm run cap:sync` antes de compilar (copia la web a los proyectos).
- [ ] Si cambian las pantallas: `npm run store:screenshots`.
- [ ] Si cambian los textos: `python3 docs/store/check_lengths.py`.
- [ ] Si se recogen datos nuevos: revisar la política de privacidad y los formularios.

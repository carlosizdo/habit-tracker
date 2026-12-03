# Respuestas para los formularios de privacidad de las tiendas

Basadas en lo que hace el código (ver `frontend/privacidad.html`). Si la app
cambia (analítica, anuncios, otro proveedor…), hay que revisarlas.

## App Store: «App Privacy» (etiquetas de privacidad)

**¿Recopila datos?** Sí.

| Tipo de dato | ¿Vinculado al usuario? | ¿Para rastreo? | Finalidad |
| --- | --- | --- | --- |
| Información de contacto → Email | Sí | No | Funcionalidad de la app |
| Contenido del usuario → Otro contenido del usuario (hábitos y días marcados) | Sí | No | Funcionalidad de la app |
| Identificadores → ID de usuario | Sí | No | Funcionalidad de la app |

- **No** se recopilan: ubicación, contactos, datos de salud, compras,
  historial de navegación, identificadores de publicidad, diagnósticos.
- **Rastreo (tracking):** no. No hace falta App Tracking Transparency.
- Modo sin cuenta: los datos no salen del dispositivo (no cuentan como
  recopilados).
- La IP solo se usa en memoria durante un minuto para limitar intentos; no
  se guarda.

## Google Play: «Seguridad de los datos» (Data safety)

| Pregunta | Respuesta |
| --- | --- |
| ¿Recopila o comparte datos de usuario? | Sí, recopila. No comparte con terceros. |
| ¿Datos cifrados en tránsito? | Sí (HTTPS). |
| ¿El usuario puede pedir que se borren? | Sí: desde la app y en https://habitrackercarlos.netlify.app/borrar-cuenta.html |
| Información personal → Dirección de email | Recopilado · obligatorio para tener cuenta (opcional usar la app) · Funcionalidad de la app, Gestión de la cuenta |
| Actividad en la app → Otro contenido generado por el usuario (hábitos) | Recopilado · Funcionalidad de la app |
| Identificadores de dispositivo u otros | No |
| Ubicación, contactos, fotos, salud, finanzas, mensajes | No |
| Procesamiento efímero | La IP (límite de intentos, en memoria, 1 minuto) |

Los proveedores que alojan los datos (Render, Neon, Netlify, Cloudflare)
actúan como encargados del tratamiento: Google no los cuenta como «compartir».

## Google Play: otros formularios de «Contenido de la app»

- **Público objetivo:** mayores de 13 años (no dirigida a niños).
- **Anuncios:** la app no contiene anuncios.
- **Clasificación de contenido:** cuestionario IARC, categoría «Utilidades /
  Productividad», todas las respuestas «No» → PEGI 3 / Everyone.
- **Acceso a la app:** pegar las notas de [revisores.md](revisores.md).
- **Aplicación de salud:** no es una app médica ni recoge datos de salud.

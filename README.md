# Habit Tracker

Tracker de hábitos para el móvil: marca lo que hiciste hoy y sigue tus rachas y tu progreso día a día.

**[▶ Probar la demo en vivo](https://habitrackercarlos.netlify.app)** — un clic en «Probar demo», sin registrarte.

[![CI](https://github.com/carlosizdo/habit-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/carlosizdo/habit-tracker/actions/workflows/ci.yml)
[![Licencia: MIT](https://img.shields.io/badge/licencia-MIT-blue.svg)](LICENSE)
![Python 3.13](https://img.shields.io/badge/python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.165-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL-17-4169E1?logo=postgresql&logoColor=white)

<p align="center">
  <img src="docs/screenshots/entrada.png" alt="Pantalla de entrada con el botón Probar demo" width="250">
  <img src="docs/screenshots/hoy.png" alt="Vista Hoy: hábitos con checks y rachas" width="250">
  <img src="docs/screenshots/historial.png" alt="Historial en modo oscuro con estadísticas y heatmap" width="250">
</p>

> ⏱️ La API usa el plan gratuito de Render, que se duerme tras 15 minutos sin uso: la primera carga puede tardar hasta un minuto (la app lo avisa). Después va rápida.

## Qué hace

- **Hoy:** marca cada hábito con un toque; puedes volver a días pasados si se te olvidó.
- **Rachas y estadísticas:** racha actual y mejor racha (en días o en semanas, según el hábito) y % de cumplimiento de los últimos 7 y 30 días.
- **Historial:** heatmap estilo GitHub de las últimas 26 semanas por hábito.
- **Hábitos diarios o de X días por semana**, con emoji y color; se pueden editar, archivar y borrar.
- **Cuentas de usuario** (email y contraseña) y **modo demo** con 6 semanas de datos de ejemplo.
- **Sin cuenta y sin conexión:** «Usar sin cuenta» guarda todo en el dispositivo (IndexedDB) y funciona sin red. Al crear una cuenta o entrar, los datos se suben a ella.
- **Privacidad (RGPD):** exporta todos tus datos en JSON y borra tu cuenta desde Ajustes. [Política de privacidad](frontend/privacidad.html) y [página pública para borrar la cuenta](frontend/borrar-cuenta.html).
- **PWA:** se instala en la pantalla de inicio del móvil y abre sin conexión. Modo claro y oscuro.

## Stack

```text
Móvil / navegador ──► Frontend (Netlify) ──► API FastAPI (Render) ──► Postgres (Neon)
     PWA                HTML + CSS + JS          Python 3.13             migraciones SQL
                        sin framework            argon2 + JWT
```

| Capa | Tecnología |
|---|---|
| Frontend | HTML, CSS y JavaScript con módulos ES, **sin framework ni paso de build**; service worker y manifest (PWA) |
| Apps móviles | [Capacitor 9](https://capacitorjs.com): la misma carpeta `frontend/` dentro de una app de iOS y de Android |
| Backend | Python 3.13, FastAPI, Pydantic v2, psycopg 3 con pool de conexiones |
| Datos | PostgreSQL 17 (Neon) en producción; ficheros JSON en local y tests |
| Seguridad | Contraseñas con argon2id, sesiones JWT, límite de peticiones por IP, CSP |
| Calidad | pytest (154 tests, con JSON y con Postgres), Vitest, Playwright, ruff, Prettier, pre-commit |
| CI/CD | GitHub Actions (lint + tests + E2E con Postgres 17); despliegue automático en Render y Netlify |

Todo funciona con planes gratuitos.

## Arrancar en local (2 minutos)

Solo necesitas **Python 3.13+** (no hace falta Postgres ni Node para usar la app).

**Terminal 1 — API:**

```bash
git clone https://github.com/carlosizdo/habit-tracker.git
cd habit-tracker/backend
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
JWT_SECRET=secreto-local-cualquiera-de-32-bytes uvicorn app.main:create_app --factory --reload
```

**Terminal 2 — web** (desde la raíz del repo):

```bash
python3 scripts/serve_frontend.py
```

Abre **http://127.0.0.1:5500** y pulsa **Probar demo** (o crea una cuenta). En local los datos se guardan como JSON en `backend/data/`. La documentación interactiva de la API está en http://127.0.0.1:8000/docs.

## Tests

```bash
# Backend: 154 tests (los de almacenamiento y API corren dos veces: con JSON y con Postgres)
cd backend && pytest
TEST_DATABASE_URL=postgresql://localhost/habits_test pytest   # incluye Postgres (¡se vacía en cada test!)

# Frontend (desde la raíz; requiere Node 22+): unitarios y end-to-end
npm install
npm test           # Vitest: fechas en hora local, heatmap
npm run test:e2e   # Playwright: crear cuenta → hábito → marcarlo → racha de 1 día; Probar demo

# Calidad
cd backend && ruff check . && ruff format --check .
npm run format:check
pre-commit install   # ruff antes de cada commit
```

El [CI](.github/workflows/ci.yml) ejecuta todo en cada push y pull request, con un servicio Postgres 17 para que **ningún test se salte**.

## Decisiones técnicas

**Una interfaz `Store` con dos implementaciones, probadas con los mismos tests.** La API solo conoce `Store` ([base.py](backend/app/storage/base.py)); `JsonStore` sirve para desarrollar sin instalar nada y `PostgresStore` para producción. Un fixture de pytest ejecuta cada test de almacenamiento y de la API con las dos, así que no pueden comportarse distinto. Al hacerlo apareció un bug real: Postgres devolvía las fechas en la zona de la sesión y JSON en UTC.

**El aislamiento entre usuarios vive en el `Store`, no en los endpoints.** Todos los métodos de hábitos y checks reciben `user_id` y filtran por él (los checks, por el dueño de su hábito con un `JOIN`), así un endpoint nuevo no puede olvidarlo. Pedir un hábito ajeno devuelve **404 y no 403**, para no revelar que existe. Hay tests de las 7 operaciones posibles sobre un hábito de otro usuario.

**Escritura JSON atómica.** `JsonStore` escribe en un fichero temporal, hace `fsync` y lo renombra con `os.replace()`, que es atómico: si el proceso muere a mitad, el JSON anterior sigue intacto. Un `threading.Lock` evita que dos peticiones lean y escriban a la vez.

**Contraseñas y login de tiempo constante.** argon2id (lo que recomienda OWASP). Si el email no existe, se verifica igualmente contra un hash ficticio, y el mensaje de error es el mismo: medir el tiempo de respuesta no revela qué emails están registrados. Tras 10 intentos fallidos por minuto, la IP recibe 429 aunque luego acierte.

**La IP real del cliente, sin fiarse de `X-Forwarded-For`.** El límite de peticiones va por IP, y esa cabecera la controla el cliente: en Render llega como `<lo que mande el cliente>, IP real, IP de Cloudflare, IP interna` (medido en producción). Con `uvicorn --proxy-headers` bastaba con cambiarla en cada petición para no recibir nunca un 429. Ahora la API lee `CLIENT_IP_HEADER=cf-connecting-ip`: Cloudflare, que está delante de todo `*.onrender.com`, la sobrescribe siempre con la IP real y rechaza la petición si el cliente intenta mandarla. En local y en los tests no hay proxy y se usa la IP de la conexión.

**Upsert con `ON CONFLICT`.** La clave primaria `(habit_id, date)` garantiza un único check por día, y `INSERT … ON CONFLICT DO UPDATE` lo crea o lo reemplaza en una sola consulta, sin carreras entre "leer y luego escribir".

**Migraciones SQL versionadas.** Ficheros `migrations/NNNN_nombre.sql` y una tabla `schema_version`. Las pendientes se aplican al arrancar **en una sola transacción** con `pg_advisory_xact_lock`: si una falla no se aplica ninguna, y dos arranques simultáneos no se pisan. La `0001` adopta las tablas que ya existían en producción sin perder datos.

**Compatibilidad con el pooler de Neon.** Neon puede pasar por PgBouncer, que no admite *prepared statements* ni locks de sesión. Por eso el pool usa `prepare_threshold=None` y las migraciones un lock de **transacción**; además `check_connection` valida las conexiones que Neon cierra por inactividad.

**Fechas en hora local.** `Date.toISOString()` trabaja en UTC: a las 00:30 en España todavía diría "ayer". El frontend formatea las fechas a mano en hora local ([dates.js](frontend/js/dates.js), con tests del caso de medianoche y del cambio de hora) y el backend calcula "hoy" y el primer día de cada hábito en `APP_TIMEZONE`.

**Service worker *network first*.** Con conexión siempre se carga la última versión desplegada; sin conexión, la copia en caché. Las llamadas a la API (otro dominio) no pasan por la caché.

**Actualización optimista.** Al marcar un hábito el cambio se ve al instante y solo se hacen 2 peticiones (guardar el check y refrescar las rachas); si falla, se deshace. Todas las peticiones tienen un timeout de 60 s con un mensaje claro, pensado para cuando Render está despertando.

**Demo sin cuenta compartida.** Cada clic en «Probar demo» crea un usuario temporal propio con datos sembrados, así nadie estropea la demo de otro. Se borran solos a las 24 h, no se puede entrar en ellos con contraseña y nunca hay más de 500 a la vez (`MAX_ACTIVE_DEMOS`), aunque lleguen desde muchas IPs.

**Revocar sesiones sin guardar sesiones.** Los JWT no se pueden "anular" uno a uno sin guardarlos. Cada usuario tiene un `token_version` y cada token lleva la versión con la que se creó (`ver`); solo vale si coinciden. Cambiar la contraseña o «cerrar sesión en todos los dispositivos» la incrementa con un `UPDATE … SET token_version = token_version + 1` atómico, y todos los tokens anteriores dejan de valer. Cuesta lo mismo que antes: `get_current_user` ya leía el usuario en cada petición. Los tokens emitidos antes de la migración 0003 no llevan `ver` y cuentan como 0, así el despliegue no echa a nadie.

**Borrar la cuenta pide la contraseña.** Así un token robado no basta para borrarla. Si la contraseña es incorrecta, la API responde **403 y no 401**: la sesión sigue siendo válida y el frontend no la cierra. Los fallos cuentan para el mismo límite de intentos que el login. En Postgres, `ON DELETE CASCADE` borra en cadena los hábitos y los checks.

**Modo sin cuenta con las mismas reglas que la API.** Las vistas no llaman a la API sino a `store.js`, que elige en cada llamada entre la API y `local-store.js` (IndexedDB). Los dos tienen las mismas funciones, devuelven los mismos datos y validan igual (422/404). Las rachas se calculan en el navegador con [`stats.js`](frontend/js/stats.js), un port de `stats.py`, y [`stats.test.js`](tests/frontend/stats.test.js) repite uno a uno los casos de `test_stats.py`. Hasta el redondeo: `round()` de Python mira el valor decimal exacto y lleva los empates al par (6,25 → 6,2), y `Math.round` no; la versión JS se comparó con Python en 33.961 valores sin ninguna diferencia.

**Subir los datos locales en una sola petición.** Al entrar, `POST /auth/me/import` recibe todo y lo guarda en una transacción; solo cuando responde se vacía el dispositivo, y si falla se reintenta al abrir la app. El servidor da **ids nuevos** a los hábitos: si respetara los del cliente, alguien podría mandar el id de un hábito ajeno y pisarlo (hay un test de ese caso).

**Con cuenta, la app necesita conexión.** El modo sin cuenta funciona sin red; con cuenta, la app abre sin conexión (service worker) pero guardar necesita la API. Una cola de cambios que se sincronice al volver la red añade conflictos entre dispositivos y queda como siguiente paso.

**Accesibilidad.** Lighthouse da 100 en accesibilidad, buenas prácticas y rendimiento en todas las vistas (también en modo oscuro). Se puede usar entero con teclado; los avisos se anuncian a los lectores de pantalla.

## Despliegue (gratis)

El repo ya incluye la configuración: [`render.yaml`](render.yaml) para la API y [`netlify.toml`](netlify.toml) para la web (con cabeceras de seguridad y CSP).

1. **Neon (Postgres).** Crea un proyecto (región *Frankfurt*, Postgres 17) y copia la cadena de conexión desde **Connect** (`postgresql://…?sslmode=require`; vale la del pooler). No hay que crear tablas: las crean las migraciones.
2. **Render (API).** *New → Blueprint* y elige el repo: lee `render.yaml`. Rellena:
   - `DATABASE_URL`: la cadena de Neon.
   - `CORS_ORIGINS`: la URL de tu web en Netlify (con o sin `https://`).
   - `JWT_SECRET` se genera solo. Las migraciones se aplican al arrancar.
3. **Netlify (web).** *Add new project → Import from Git* y elige el repo (publica `frontend/`, según `netlify.toml`). En *Project configuration → Visitor access*, pon la visibilidad en **Public**, y en *Developer settings → Branches and deploy contexts* pon `release` como rama de producción.
4. **Apunta la web a tu API.** Cambia `PRODUCTION_API_URL` en [`frontend/js/config.js`](frontend/js/config.js) y la URL de `connect-src` en la CSP de `netlify.toml` por la URL de tu servicio de Render.

Cada push a `main` vuelve a desplegar la API (si cambia `backend/`). La web se publica desde la rama `release`, no desde `main`: en el plan gratuito de Netlify cada publicación gasta 15 de los 300 créditos mensuales (unas 20 al mes) y, al agotarlos, Netlify deja de publicar hasta el mes siguiente. Para publicar la web:

```bash
git push origin main:release
```

<details>
<summary><strong>Variables de entorno de la API</strong></summary>

| Variable | Obligatoria | Por defecto | Para qué |
|---|---|---|---|
| `JWT_SECRET` | Sí | — | Firma las sesiones (JWT). Larga y aleatoria: `python -c "import secrets; print(secrets.token_urlsafe(32))"`. Si cambia, todas las sesiones caducan |
| `DATABASE_URL` | No | — | Conexión a Postgres. Si no está, se usan ficheros JSON |
| `CORS_ORIGINS` | No | `http://localhost:5500,http://127.0.0.1:5500` | Orígenes del frontend permitidos, separados por comas |
| `APP_TIMEZONE` | No | `Europe/Madrid` | Zona horaria para saber qué día es "hoy" |
| `JWT_EXPIRE_DAYS` | No | `30` | Días que dura una sesión |
| `DATA_DIR` | No | `data` | Carpeta de los JSON |
| `RATE_LIMIT_PER_MINUTE` | No | `60` | Peticiones por minuto e IP en las rutas protegidas |
| `AUTH_FAILURES_PER_MINUTE` | No | `10` | Logins o sesiones fallidas por minuto e IP; al superarlo, 429 durante un minuto |
| `SIGNUPS_PER_MINUTE` | No | `5` | Registros y demos nuevas por minuto e IP |
| `MAX_ACTIVE_DEMOS` | No | `500` | Usuarios demo que pueden existir a la vez; al llegar, `/auth/demo` responde 503 |
| `CLIENT_IP_HEADER` | No | — | Cabecera con la IP real que pone un proxy de confianza (en Render: `cf-connecting-ip`). Sin ella, la IP de la conexión |

</details>

<details>
<summary><strong>Migrar desde la versión sin usuarios</strong></summary>

Los hábitos creados antes de existir las cuentas no tienen dueño (nadie los ve). Regístrate en la app y asígnatelos:

```bash
cd backend
DATABASE_URL='postgresql://…' python -m app.manage claim-habits --email tu@email.com
```

Los usuarios demo caducados se borran solos al crear una demo; también a mano: `DATABASE_URL='postgresql://…' python -m app.manage purge-demos`.

Las migraciones también se pueden aplicar a mano: `DATABASE_URL='postgresql://…' python -m app.storage.migrate`.

</details>

## App nativa (iOS y Android)

La web se empaqueta tal cual con Capacitor (`webDir: frontend`, sin reescribir nada). Los proyectos están en [`ios/`](ios) y [`android/`](android).

```bash
npm run cap:sync      # copia frontend/ a los dos proyectos (tras cada cambio en la web)
npx cap open ios      # abre Xcode (necesita Xcode activo: sudo xcode-select -s /Applications/Xcode.app)
npx cap open android  # abre Android Studio
```

- **Dentro de la app** ([`platform.js`](frontend/js/platform.js)) no se registra el service worker (los ficheros ya están en el móvil) ni se ofrece «Instalar», y se usa siempre la API de producción: en Android la app se sirve desde `https://localhost`, que si no parecería desarrollo local.
- **CSP:** en la app no llegan las cabeceras de Netlify, así que cada página lleva también su CSP en un `<meta>`. En la web se aplican las dos y manda la más estricta. La del `<meta>` permite scripts en línea porque Capacitor, en Android, inyecta así su puente con el código nativo.
- **CORS:** la API acepta siempre `capacitor://localhost` (iOS) y `https://localhost` (Android).
- **Funciones del móvil** ([`native.js`](frontend/js/native.js), [`reminders.js`](frontend/js/reminders.js)): los plugins se usan desde `window.Capacitor.Plugins`, sin bundler, y cada función tiene alternativa en la web.
  - **Recordatorio diario por hábito** (`@capacitor/local-notifications`): lo programa el propio móvil, sin servidor ni conexión. La hora se guarda en el dispositivo, no en la cuenta. Se quita al archivar o borrar el hábito y al cerrar sesión, y pasa al id nuevo al subir los datos del modo sin cuenta (por eso `/auth/me/import` devuelve la correspondencia de ids).
  - **Vibración** al marcar un hábito y otra distinta al completar el día (`@capacitor/haptics`; en la web, `navigator.vibrate`).
  - **Compartir la racha como imagen** de 1080×1080 dibujada en un `<canvas>` en el dispositivo (`@capacitor/share` + `@capacitor/filesystem`; en la web, Web Share o descarga).
- **Pendiente (TODO):** confirmar el `appId` (`com.carlosizdo.habitos`, no se puede cambiar una vez publicada), el Team ID de Apple y la firma; iconos propios.

### Publicar en las tiendas

Todo lo necesario está en [`docs/store/`](docs/store): la [checklist](docs/store/checklist.md) paso a paso (incluida la prueba cerrada de Google: 12 testers durante 14 días), los textos de las fichas en [español](docs/store/textos-es.md) e [inglés](docs/store/texts-en.md) con sus límites comprobados, las [notas para los revisores](docs/store/revisores.md), las [respuestas de privacidad](docs/store/privacidad-formularios.md) y las capturas con los tamaños de cada tienda (`npm run store:screenshots`). Los iconos y pantallas de carga salen de [`scripts/make_icons.py`](scripts/make_icons.py).

## API

Las rutas de hábitos, checks y estadísticas necesitan `Authorization: Bearer <access_token>`. Documentación interactiva en `/docs`.

| Método | Ruta | Qué hace |
|---|---|---|
| POST | `/auth/register` | Crea una cuenta `{"email", "password"}` (mínimo 8 caracteres) y devuelve el token |
| POST | `/auth/login` | Inicia sesión y devuelve `access_token` |
| POST | `/auth/demo` | Crea un usuario demo temporal (24 h) con 6 semanas de datos |
| GET | `/auth/me` | Usuario de la sesión actual |
| POST | `/auth/password` | Cambia la contraseña `{"current_password", "new_password"}`, cierra las demás sesiones y devuelve un token nuevo |
| POST | `/auth/logout-all` | Cierra la sesión en todos los dispositivos (también en este) |
| GET | `/auth/me/export` | Todos tus datos en JSON (cuenta, hábitos también archivados y checks) |
| POST | `/auth/me/import` | Suma a la cuenta hábitos y checks (lo del modo sin cuenta o un JSON exportado). Ids nuevos, todo o nada |
| DELETE | `/auth/me` | Borra la cuenta y todos sus datos. Cuerpo `{"password"}` (las demo no lo necesitan); contraseña incorrecta → 403 |
| GET | `/habits?include_archived=false` | Lista tus hábitos |
| POST | `/habits` | Crea un hábito |
| GET · PATCH · DELETE | `/habits/{id}` | Ver, editar (solo los campos enviados) o borrar un hábito y sus checks |
| POST | `/habits/{id}/archive` · `/unarchive` | Archivar o restaurar |
| GET | `/checks?start=&end=&habit_id=` | Lista checks (filtros opcionales) |
| PUT | `/checks/{habit_id}/{YYYY-MM-DD}` | Marca o desmarca un día: `{"done": true}` |
| GET | `/stats?today=` · `/habits/{id}/stats` | Rachas y porcentajes |
| GET | `/health` | Comprueba que la API está viva |

```json
{ "name": "Ir al gimnasio", "emoji": "💪", "color": "#3b82f6", "frequency": { "type": "weekly", "times_per_week": 3 } }
```

**Cómo se calculan las estadísticas:**

- **Diarios:** la racha son días seguidos cumplidos. **Semanales (X días/semana):** semanas seguidas (de lunes a domingo) con al menos X días marcados.
- Si hoy (o esta semana) aún no está cumplido, la racha **no se rompe** hasta que acabe el día (o la semana).
- **% últimos 7 / 30 días:** días hechos frente a los esperados, sin contar días anteriores al inicio del hábito. Máximo 100 %.

## Estructura

```text
habit-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py            # create_app(): CORS, límites de peticiones, routers
│   │   ├── config.py          # Variables de entorno
│   │   ├── deps.py            # Usuario actual (JWT), store, 404
│   │   ├── security.py        # argon2 y JWT
│   │   ├── ratelimit.py       # Límite por IP (ventana deslizante)
│   │   ├── models.py          # Modelos Pydantic
│   │   ├── stats.py           # Rachas y porcentajes (funciones puras)
│   │   ├── demo.py            # Datos del modo demo
│   │   ├── manage.py          # Comandos (claim-habits)
│   │   ├── routers/           # auth, habits, checks
│   │   └── storage/           # Interfaz Store, JsonStore, PostgresStore, migraciones
│   └── tests/                 # pytest
├── frontend/                  # Web estática publicada en Netlify
│   ├── index.html · manifest.webmanifest · sw.js · icons/ · css/
│   └── js/                    # app, api, auth, config, dates, heatmap, install, ui, views/
├── tests/
│   ├── frontend/              # Vitest
│   └── e2e/                   # Playwright
├── scripts/                   # Servidor local sin caché, iconos y capturas del README
├── docs/screenshots/          # Capturas (npm run screenshots)
├── render.yaml · netlify.toml # Despliegue
└── .github/workflows/ci.yml   # CI
```

## Próximos pasos

- Recordatorios con notificaciones push (Web Push desde el service worker).
- Recuperar la contraseña por email y tokens de refresco en lugar de sesiones de 30 días.
- Importar desde la app un JSON exportado (la API ya lo admite con `/auth/me/import`).
- Guardar sin conexión también con cuenta: cola de cambios que se sincronice al volver la red.
- Reordenar hábitos arrastrando y añadir una nota opcional a cada día.

## Licencia

[MIT](LICENSE)

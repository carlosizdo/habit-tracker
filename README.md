# Habit Tracker

[![CI](https://github.com/carlosizdo/habit-tracker/actions/workflows/ci.yml/badge.svg)](https://github.com/carlosizdo/habit-tracker/actions/workflows/ci.yml)

Tracker de hábitos sencillo: marca lo que hiciste hoy y sigue tu progreso día a día. Pensado para usarse desde el móvil: se instala en la pantalla de inicio como una app (PWA).

## Arquitectura

Todo funciona con planes gratuitos:

```text
Móvil / navegador ──► Frontend (Netlify) ──► API FastAPI (Render) ──► Postgres (Neon)
```

- **Frontend:** HTML + CSS + JavaScript sin framework, instalable como PWA.
- **Backend:** Python + FastAPI.
- **Datos:** Postgres en producción. En local y en los tests, ficheros JSON (no hace falta instalar nada).

> ⏱️ El plan gratuito de Render apaga la API tras 15 minutos sin uso. La primera vez que abras la app después de un rato tardará unos 30-60 segundos en responder; luego va rápida.

## Estructura

```text
habit-tracker/
├── backend/
│   ├── app/
│   │   ├── main.py          # create_app(): CORS, token, routers
│   │   ├── config.py        # Variables de entorno
│   │   ├── deps.py          # Dependencias: token, store, 404
│   │   ├── models.py        # Modelos Pydantic: Habit, Check, HabitStats
│   │   ├── stats.py         # Rachas y porcentajes (funciones puras)
│   │   ├── routers/         # Endpoints de hábitos y checks
│   │   └── storage/
│   │       ├── base.py            # Interfaz Store
│   │       ├── json_store.py      # Ficheros JSON (local)
│   │       └── postgres_store.py  # Postgres (producción)
│   └── tests/
├── frontend/                # Web estática (ver más abajo)
├── scripts/
│   ├── serve_frontend.py    # Servidor local sin caché
│   └── make_icons.py        # Genera los iconos de la PWA
├── render.yaml              # Despliegue de la API en Render
└── netlify.toml             # Despliegue del frontend en Netlify
```

## Desarrollo local

### Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
pytest            # ejecuta los tests
```

Arrancar la API (con el entorno virtual activado):

```bash
export API_TOKEN=dev-token        # cualquier valor en local
uvicorn app.main:create_app --factory --reload
```

- API: http://127.0.0.1:8000
- Documentación interactiva: http://127.0.0.1:8000/docs (pulsa **Authorize** y pega el token)

Sin `DATABASE_URL`, los datos se guardan en `backend/data/` como JSON (ignorado por git).

#### Tests con Postgres

Los tests de almacenamiento y de la API se ejecutan **dos veces**: con JSON y con Postgres. Los de Postgres se saltan si no defines `TEST_DATABASE_URL`:

```bash
createdb habits_test
TEST_DATABASE_URL=postgresql://localhost/habits_test pytest
```

⚠️ Esa base de datos se vacía en cada test: nunca pongas ahí la de producción.

#### Variables de entorno

| Variable | Obligatoria | Por defecto | Para qué |
|---|---|---|---|
| `API_TOKEN` | Sí | — | Token secreto; el frontend lo envía como `Authorization: Bearer <token>` |
| `DATABASE_URL` | No | — | Conexión a Postgres. Si no está, se usan ficheros JSON |
| `DATA_DIR` | No | `data` | Carpeta de los JSON |
| `CORS_ORIGINS` | No | `http://localhost:5500,http://127.0.0.1:5500` | Orígenes del frontend permitidos, separados por comas |
| `APP_TIMEZONE` | No | `Europe/Madrid` | Zona horaria para saber qué día es "hoy" |
| `RATE_LIMIT_PER_MINUTE` | No | `60` | Peticiones por minuto e IP en las rutas protegidas |
| `AUTH_FAILURES_PER_MINUTE` | No | `10` | Tokens incorrectos por minuto e IP; al superarlo, esa IP recibe 429 durante un minuto |

#### Generar un token fuerte

En producción usa un token largo y aleatorio (no `dev-token`):

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Guárdalo en tu gestor de contraseñas: va en `API_TOKEN` (Render) y en ⚙️ Ajustes de la app. No lo subas al repo.

### Frontend

Es una web estática (HTML + CSS + JS con módulos ES), sin paso de build. Con la API arrancada, en otra terminal:

```bash
python3 scripts/serve_frontend.py
```

Es un servidor estático sin caché, para que al editar siempre veas la última versión del CSS y el JS. Abre http://127.0.0.1:5500. La primera vez te pedirá la **URL de la API** (`http://127.0.0.1:8000`) y el **token** (`dev-token`). Se guardan solo en tu navegador, nunca en el repo.

```text
frontend/
├── index.html          # Estructura, pestañas y diálogos
├── manifest.webmanifest  # PWA: nombre, iconos, colores
├── sw.js               # Service worker: caché para abrir sin conexión
├── icons/              # Iconos PNG (generados con scripts/make_icons.py)
├── css/styles.css      # Estilos mobile-first, modo claro/oscuro
└── js/
    ├── app.js          # Navegación por pestañas y ajustes
    ├── api.js          # Cliente de la API (fetch + token)
    ├── config.js       # URL de la API y token (localStorage)
    ├── dates.js        # Fechas en hora local
    ├── heatmap.js      # Heatmap estilo GitHub (semanas x días)
    ├── install.js      # Registro del service worker y botón "Instalar app"
    ├── ui.js           # Utilidades: avisos, escapado de HTML, etiquetas
    └── views/
        ├── today.js       # Vista Hoy: marcar hábitos y navegar por días
        ├── habits.js      # Crear, editar, archivar y borrar
        ├── habit-form.js  # Diálogo del formulario de hábito
        └── history.js     # Historial: estadísticas y heatmap de 26 semanas
```

### PWA (instalar en el móvil)

- **Android (Chrome):** abre la web, ve a ⚙️ Ajustes y pulsa **📲 Instalar app** (o menú ⋮ → *Instalar app*).
- **iPhone (Safari):** botón **Compartir** → **Añadir a pantalla de inicio**.

El service worker usa *network first*: con conexión siempre carga la última versión; sin conexión abre la copia guardada. Si añades ficheros nuevos al frontend, inclúyelos en `SHELL` dentro de `sw.js` y sube `VERSION`.

Los iconos se generan sin dependencias con:

```bash
python3 scripts/make_icons.py
```

## API

Todas las rutas salvo `/health` necesitan el token.

| Método | Ruta | Qué hace |
|---|---|---|
| GET | `/health` | Comprueba que la API está viva |
| GET | `/habits?include_archived=false` | Lista los hábitos |
| POST | `/habits` | Crea un hábito |
| GET | `/habits/{id}` | Devuelve un hábito |
| PATCH | `/habits/{id}` | Edita un hábito (solo los campos enviados) |
| POST | `/habits/{id}/archive` | Archiva un hábito |
| POST | `/habits/{id}/unarchive` | Desarchiva un hábito |
| DELETE | `/habits/{id}` | Borra un hábito y sus checks |
| GET | `/checks?start=&end=&habit_id=` | Lista checks (filtros opcionales) |
| PUT | `/checks/{habit_id}/{YYYY-MM-DD}` | Marca o desmarca un día: `{"done": true}` |
| GET | `/habits/{id}/stats?today=` | Rachas y porcentajes de un hábito |
| GET | `/stats?today=` | Estadísticas de todos los hábitos activos |

Ejemplo de hábito:

```json
{
  "name": "Ir al gimnasio",
  "emoji": "💪",
  "color": "#3b82f6",
  "frequency": { "type": "weekly", "times_per_week": 3 }
}
```

### Cómo se calculan las estadísticas

- **Hábitos diarios:** la racha son días seguidos cumplidos.
- **Hábitos semanales (X días/semana):** la racha son semanas seguidas (lunes a domingo) con al menos X días marcados.
- Si hoy (o esta semana) aún no está cumplido, la racha **no se rompe** hasta que termine el día (o la semana).
- **% últimos 7 / 30 días:** días hechos frente a los esperados, sin contar días anteriores al inicio del hábito. Máximo 100 %.

## Despliegue (gratis)

> 🚧 La guía paso a paso (Neon → Render → Netlify) se completará al desplegar.

## Licencia

[MIT](LICENSE)

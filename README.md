# Habit Tracker

Tracker de hábitos sencillo: marca lo que hiciste hoy y sigue tu progreso día a día. Pensado para usarse desde el móvil como PWA.

## Arquitectura

```text
Móvil / navegador ──► Frontend (Netlify) ──► API FastAPI (Fly.io) ──► JSON en volumen persistente
```

- **Frontend:** HTML + CSS + JavaScript sin framework, instalable como PWA.
- **Backend:** Python + FastAPI.
- **Datos:** ficheros JSON (`habits.json`, `checks.json`).

## Estructura

```text
habit-tracker/
├── backend/        # API FastAPI, lógica de rachas y tests
└── frontend/       # Web estática (PWA)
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

Los datos se guardan en `backend/data/` (ignorado por git).

#### Variables de entorno

| Variable | Obligatoria | Por defecto | Para qué |
|---|---|---|---|
| `API_TOKEN` | Sí | — | Token secreto; el frontend lo envía como `Authorization: Bearer <token>` |
| `DATA_DIR` | No | `data` | Carpeta donde se guardan los JSON |
| `CORS_ORIGINS` | No | `http://localhost:5500,http://127.0.0.1:5500` | Orígenes del frontend permitidos, separados por comas |
| `APP_TIMEZONE` | No | `Europe/Madrid` | Zona horaria para saber qué día es "hoy" |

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

### Frontend

Es una web estática (HTML + CSS + JS con módulos ES), sin paso de build. Con la API arrancada, en otra terminal:

```bash
python3 scripts/serve_frontend.py
```

Es un servidor estático sin caché, para que al editar siempre veas la última versión del CSS y el JS. Abre http://127.0.0.1:5500. La primera vez te pedirá la **URL de la API** (`http://127.0.0.1:8000`) y el **token** (`dev-token`). Se guardan solo en tu navegador, nunca en el repo.

```text
frontend/
├── index.html          # Estructura, pestañas y diálogos
├── css/styles.css      # Estilos mobile-first, modo claro/oscuro
└── js/
    ├── app.js          # Navegación por pestañas y ajustes
    ├── api.js          # Cliente de la API (fetch + token)
    ├── config.js       # URL de la API y token (localStorage)
    ├── dates.js        # Fechas en hora local
    ├── heatmap.js      # Heatmap estilo GitHub (semanas x días)
    ├── ui.js           # Utilidades: avisos, escapado de HTML, etiquetas
    └── views/
        ├── today.js       # Vista Hoy: marcar hábitos y navegar por días
        ├── habits.js      # Crear, editar, archivar y borrar
        ├── habit-form.js  # Diálogo del formulario de hábito
        └── history.js     # Historial: estadísticas y heatmap de 26 semanas
```

> 🚧 En construcción: la PWA y el despliegue se documentarán en los próximos pasos.

## Licencia

[MIT](LICENSE)

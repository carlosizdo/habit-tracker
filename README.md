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

Los datos se guardan en `backend/data/` (ignorado por git).

> 🚧 En construcción: el servidor, el frontend y el despliegue se documentarán en los próximos pasos.

## Licencia

[MIT](LICENSE)

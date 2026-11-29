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

> 🚧 En construcción. Las instrucciones para arrancar el proyecto se irán completando en cada paso.

## Licencia

[MIT](LICENSE)

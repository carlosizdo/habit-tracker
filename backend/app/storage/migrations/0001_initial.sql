-- Esquema inicial: hábitos y checks.
-- IF NOT EXISTS porque la base de datos de producción ya tenía estas tablas
-- antes de existir las migraciones: así esta migración sirve de "línea base".

CREATE TABLE IF NOT EXISTS habits (
    id              TEXT PRIMARY KEY,
    name            TEXT NOT NULL,
    emoji           TEXT,
    color           TEXT NOT NULL,
    frequency_type  TEXT NOT NULL CHECK (frequency_type IN ('daily', 'weekly')),
    times_per_week  SMALLINT CHECK (times_per_week BETWEEN 1 AND 7),
    created_at      TIMESTAMPTZ NOT NULL,
    archived        BOOLEAN NOT NULL DEFAULT FALSE
);

-- ON DELETE CASCADE: al borrar un hábito, Postgres borra sus checks.
-- La clave primaria (habit_id, date) garantiza un solo check por día.
CREATE TABLE IF NOT EXISTS checks (
    habit_id  TEXT NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    date      DATE NOT NULL,
    done      BOOLEAN NOT NULL,
    PRIMARY KEY (habit_id, date)
);

CREATE INDEX IF NOT EXISTS checks_date_idx ON checks (date);

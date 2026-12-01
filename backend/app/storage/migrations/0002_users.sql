-- Usuarios: cada hábito pasa a pertenecer a un usuario.

CREATE TABLE users (
    id             TEXT PRIMARY KEY,
    email          TEXT NOT NULL,
    password_hash  TEXT NOT NULL,
    is_demo        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at     TIMESTAMPTZ NOT NULL
);

-- Email único sin distinguir mayúsculas (Ana@x.com y ana@x.com son el mismo)
CREATE UNIQUE INDEX users_email_key ON users (lower(email));

-- Para borrar rápido los usuarios demo caducados
CREATE INDEX users_demo_created_idx ON users (created_at) WHERE is_demo;

-- Nullable: los hábitos que ya existían no tienen dueño hasta que se asignen
-- con `python -m app.manage claim-habits --email ...`. Mientras tanto, como
-- todas las consultas filtran por user_id, no los ve nadie.
-- ON DELETE CASCADE: borrar un usuario borra sus hábitos (y estos, sus checks).
ALTER TABLE habits ADD COLUMN user_id TEXT REFERENCES users(id) ON DELETE CASCADE;

CREATE INDEX habits_user_idx ON habits (user_id);

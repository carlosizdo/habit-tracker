-- Versión de las sesiones de cada usuario. Cada token lleva la versión con la
-- que se creó; al cambiar la contraseña o "cerrar sesión en todos los
-- dispositivos" se incrementa y todos los tokens anteriores dejan de valer.
-- DEFAULT 0: los tokens emitidos antes de esta migración (sin versión) siguen
-- siendo válidos hasta que el usuario la incremente.
ALTER TABLE users ADD COLUMN token_version INTEGER NOT NULL DEFAULT 0;

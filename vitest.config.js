import { defineConfig } from 'vitest/config';

// Los tests de fechas dependen de la zona horaria (el caso de medianoche).
// La fijamos aquí para que den lo mismo en cualquier máquina y en el CI.
process.env.TZ = 'Europe/Madrid';

export default defineConfig({
  test: {
    include: ['tests/frontend/**/*.test.js'],
    environment: 'node',
  },
});

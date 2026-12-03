// @vitest-environment jsdom
// account.js importa config.js, que lee location: jsdom simula el navegador.

import { describe, expect, it } from 'vitest';
import { isConfirmed } from '../../frontend/js/account.js';

describe('isConfirmed (borrar cuenta)', () => {
  it('acepta BORRAR sin importar mayúsculas ni espacios', () => {
    expect(isConfirmed('BORRAR')).toBe(true);
    expect(isConfirmed('  borrar ')).toBe(true);
  });

  it('rechaza cualquier otra cosa', () => {
    for (const text of ['', 'BORRA', 'BORRAR!', 'borrar cuenta', 'sí']) {
      expect(isConfirmed(text)).toBe(false);
    }
  });
});

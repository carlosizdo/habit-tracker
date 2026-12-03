import { describe, expect, it } from 'vitest';

import { isNativeApp, platform } from '../../frontend/js/platform.js';

const capacitor = (native, name) => ({
  Capacitor: { isNativePlatform: () => native, getPlatform: () => name },
});

describe('platform', () => {
  it('en un navegador no hay Capacitor', () => {
    expect(isNativeApp({})).toBe(false);
    expect(platform({})).toBe('web');
  });

  it('dentro de la app nativa', () => {
    expect(isNativeApp(capacitor(true, 'android'))).toBe(true);
    expect(platform(capacitor(true, 'ios'))).toBe('ios');
  });

  it('@capacitor/core cargado en la web no cuenta como app', () => {
    expect(isNativeApp(capacitor(false, 'web'))).toBe(false);
  });
});

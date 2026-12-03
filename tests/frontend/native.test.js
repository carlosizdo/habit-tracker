// @vitest-environment jsdom
// Recordatorios y vibración con un Capacitor simulado (no hay móvil en los tests).

import { beforeEach, describe, expect, it, vi } from 'vitest';

import { haptic, plugin } from '../../frontend/js/native.js';
import {
  clearAllReminders,
  clearReminder,
  getReminder,
  moveReminders,
  notificationId,
  reminderNotification,
  remindersSupported,
  setReminder,
} from '../../frontend/js/reminders.js';

function fakeApp({ permission = 'granted' } = {}) {
  const LocalNotifications = {
    checkPermissions: vi.fn().mockResolvedValue({ display: permission === 'granted' ? 'granted' : 'prompt' }),
    requestPermissions: vi.fn().mockResolvedValue({ display: permission }),
    schedule: vi.fn().mockResolvedValue({}),
    cancel: vi.fn().mockResolvedValue({}),
  };
  const Haptics = { impact: vi.fn(), notification: vi.fn() };
  return {
    Capacitor: { isNativePlatform: () => true, getPlatform: () => 'ios', Plugins: { LocalNotifications, Haptics } },
    LocalNotifications,
    Haptics,
  };
}

const habit = { id: 'abc123', name: 'Leer', emoji: '📚' };

beforeEach(() => localStorage.clear());

describe('plugins', () => {
  it('en el navegador no hay plugins ni recordatorios', () => {
    expect(plugin('Haptics', {})).toBeUndefined();
    expect(remindersSupported({})).toBe(false);
  });

  it('haptic usa el plugin en la app y navigator.vibrate en la web', async () => {
    const app = fakeApp();
    await haptic('light', app);
    await haptic('success', app);
    expect(app.Haptics.impact).toHaveBeenCalledWith({ style: 'LIGHT' });
    expect(app.Haptics.notification).toHaveBeenCalledWith({ type: 'SUCCESS' });

    const vibrate = vi.fn();
    await haptic('light', { navigator: { vibrate } });
    expect(vibrate).toHaveBeenCalledWith(10);
    await expect(haptic('light', {})).resolves.toBeUndefined(); // sin nada: no falla
  });
});

describe('recordatorios', () => {
  it('el id de la notificación es estable, positivo y distinto por hábito', () => {
    expect(notificationId('abc123')).toBe(notificationId('abc123'));
    expect(notificationId('abc123')).not.toBe(notificationId('abc124'));
    for (const id of ['a', 'f'.repeat(32), '0']) {
      expect(notificationId(id)).toBeGreaterThan(0);
      expect(notificationId(id)).toBeLessThanOrEqual(0x7fffffff);
    }
  });

  it('la notificación se repite cada día a la hora elegida', () => {
    expect(reminderNotification(habit, '08:30')).toMatchObject({
      id: notificationId('abc123'),
      title: '📚 Leer',
      schedule: { on: { hour: 8, minute: 30 } },
      extra: { habitId: 'abc123' },
    });
  });

  it('programar, cambiar y quitar un recordatorio', async () => {
    const app = fakeApp();
    await setReminder(habit, '08:30', app);
    expect(app.LocalNotifications.schedule).toHaveBeenCalledTimes(1);
    expect(getReminder('abc123')).toBe('08:30');

    await setReminder(habit, '21:00', app);
    // Cambiar cancela el anterior antes de programar el nuevo
    expect(app.LocalNotifications.cancel).toHaveBeenCalledTimes(2);
    expect(app.LocalNotifications.schedule.mock.calls[1][0].notifications[0].schedule.on).toEqual({
      hour: 21,
      minute: 0,
    });

    await clearReminder(habit, app);
    expect(getReminder('abc123')).toBeNull();
    expect(app.LocalNotifications.schedule).toHaveBeenCalledTimes(2);
  });

  it('pide permiso la primera vez y avisa si se deniega', async () => {
    const app = fakeApp({ permission: 'denied' });
    await expect(setReminder(habit, '08:30', app)).rejects.toThrow(/Activa las notificaciones/);
    expect(app.LocalNotifications.requestPermissions).toHaveBeenCalled();
    expect(app.LocalNotifications.schedule).not.toHaveBeenCalled();
    expect(getReminder('abc123')).toBeNull();
  });

  it('al cerrar sesión se quitan todos', async () => {
    const app = fakeApp();
    await setReminder(habit, '08:30', app);
    await setReminder({ id: 'otro', name: 'Correr' }, '19:00', app);
    await clearAllReminders(app);
    expect(getReminder('abc123')).toBeNull();
    expect(app.LocalNotifications.cancel).toHaveBeenLastCalledWith({
      notifications: [{ id: notificationId('abc123') }, { id: notificationId('otro') }],
    });
  });

  it('al subir los datos, el aviso pasa al id nuevo del hábito', async () => {
    const app = fakeApp();
    await setReminder({ id: 'local-1', name: 'Leer' }, '08:30', app);
    await moveReminders({ 'local-1': 'nuevo-1' }, { 'nuevo-1': { id: 'nuevo-1', name: 'Leer' } }, app);
    expect(getReminder('local-1')).toBeNull();
    expect(getReminder('nuevo-1')).toBe('08:30');
    expect(app.LocalNotifications.schedule).toHaveBeenLastCalledWith({
      notifications: [expect.objectContaining({ id: notificationId('nuevo-1') })],
    });
  });
});

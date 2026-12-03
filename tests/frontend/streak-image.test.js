import { describe, expect, it } from 'vitest';

import { streakShareContent } from '../../frontend/js/streak-image.js';

const stats = (current, best, unit = 'days') => ({ current_streak: current, best_streak: best, streak_unit: unit });

describe('streakShareContent', () => {
  it('racha diaria', () => {
    const c = streakShareContent({ name: 'Leer 20 minutos', emoji: '📚' }, stats(12, 30));
    expect(c).toMatchObject({
      emoji: '📚',
      number: '12',
      unit: 'días seguidos',
      best: 'Mejor racha: 30 días',
      text: 'Llevo 12 días seguidos con «Leer 20 minutos» 🔥',
      filename: 'racha-leer-20-minutos.png',
    });
  });

  it('singular y semanas (femenino)', () => {
    expect(streakShareContent({ name: 'X' }, stats(1, 1)).unit).toBe('día seguido');
    const weekly = streakShareContent({ name: 'Correr' }, stats(1, 4, 'weeks'));
    expect(weekly.unit).toBe('semana seguida');
    expect(weekly.best).toBe('Mejor racha: 4 semanas');
    expect(streakShareContent({ name: 'Correr' }, stats(3, 4, 'weeks')).text).toBe(
      'Llevo 3 semanas seguidas con «Correr» 🔥',
    );
  });

  it('sin emoji usa 🔥 y el nombre del fichero no lleva tildes ni símbolos', () => {
    const c = streakShareContent({ name: 'Música ¡¡a tope!!' }, stats(2, 2));
    expect(c.emoji).toBe('🔥');
    expect(c.filename).toBe('racha-musica-a-tope.png');
    expect(streakShareContent({ name: '💧💧' }, stats(2, 2)).filename).toBe('racha-habito.png');
  });
});

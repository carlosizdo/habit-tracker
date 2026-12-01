// @vitest-environment jsdom
// renderHeatmap crea elementos del DOM: jsdom simula el navegador.

import { describe, expect, it } from 'vitest';

import { fromISO, toISO } from '../../frontend/js/dates.js';
import { heatmapStart, renderHeatmap } from '../../frontend/js/heatmap.js';

const WEDNESDAY = fromISO('2026-11-25');

describe('heatmapStart', () => {
  it('es el lunes de hace (semanas - 1) semanas', () => {
    const start = heatmapStart(WEDNESDAY, 26);
    expect(start.getDay()).toBe(1); // lunes
    expect(toISO(start)).toBe('2026-06-01'); // 25 semanas antes del lunes 23/11
  });

  it('con 1 semana es el lunes de la semana actual', () => {
    expect(toISO(heatmapStart(WEDNESDAY, 1))).toBe('2026-11-23');
  });
});

describe('renderHeatmap', () => {
  const render = (done = []) => renderHeatmap({ done: new Set(done), weeks: 26, today: WEDNESDAY, label: 'Leer' });

  it('tiene una celda por día: semanas × 7', () => {
    const cells = render().querySelectorAll('.heatmap-grid .cell');
    expect(cells).toHaveLength(26 * 7);
  });

  it('oculta los días futuros de la semana actual (jueves a domingo)', () => {
    expect(render().querySelectorAll('.cell.future')).toHaveLength(4);
  });

  it('marca los días hechos, ignora fechas fuera del rango y resalta hoy', () => {
    const el = render(['2026-11-25', '2026-11-24', '2026-11-20', '2020-01-01']);
    expect(el.querySelectorAll('.cell.done')).toHaveLength(3);

    const todayCell = el.querySelector('.cell.today');
    expect(todayCell.classList.contains('done')).toBe(true);
    expect(todayCell.title).toContain('25 de noviembre de 2026');
    expect(todayCell.title).toContain('hecho');
  });

  it('tiene un texto accesible con el total', () => {
    const grid = render(['2026-11-24', '2026-11-25']).querySelector('.heatmap-grid');
    expect(grid.getAttribute('role')).toBe('img');
    expect(grid.getAttribute('aria-label')).toBe('Leer: 2 días hechos en las últimas 26 semanas');
  });

  it('pone una etiqueta de mes en la primera columna y cuando empieza un mes', () => {
    const months = [...render().querySelectorAll('.heatmap-months span')].map((s) => s.textContent);
    expect(months).toHaveLength(26);
    expect(months[0]).toBe('jun');
    expect(months.filter(Boolean)).toEqual(['jun', 'jul', 'ago', 'sept', 'oct', 'nov']);
  });
});

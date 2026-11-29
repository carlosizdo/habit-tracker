// Heatmap estilo GitHub: cada columna es una semana (lunes arriba, domingo
// abajo) y cada celda un día, coloreada si el hábito se hizo ese día.

import * as dates from './dates.js';

const WEEKDAY_LABELS = ['L', '', 'X', '', 'V', '', ''];

/**
 * @param {object} opts
 * @param {Set<string>} opts.done   Fechas ISO (YYYY-MM-DD) hechas
 * @param {number} opts.weeks       Número de semanas a mostrar
 * @param {Date} opts.today
 * @param {string} opts.label       Texto accesible (nombre del hábito)
 */
export function renderHeatmap({ done, weeks, today, label }) {
  const start = heatmapStart(today, weeks);
  const todayISO = dates.toISO(today);

  const wrap = document.createElement('div');
  wrap.className = 'heatmap';
  wrap.style.setProperty('--weeks', weeks);

  // Fila de meses: etiqueta en la primera semana que contiene un día 1
  const months = document.createElement('div');
  months.className = 'heatmap-months';
  months.setAttribute('aria-hidden', 'true');
  for (let w = 0; w < weeks; w++) {
    const span = document.createElement('span');
    const weekDays = Array.from({ length: 7 }, (_, i) => dates.addDays(start, w * 7 + i));
    const first = weekDays.find((d) => d.getDate() === 1);
    if (first || w === 0) {
      const ref = first || weekDays[0];
      span.textContent = ref.toLocaleDateString('es-ES', { month: 'short' }).replace('.', '');
    }
    months.append(span);
  }

  const weekdays = document.createElement('div');
  weekdays.className = 'heatmap-weekdays';
  weekdays.setAttribute('aria-hidden', 'true');
  weekdays.innerHTML = WEEKDAY_LABELS.map((l) => `<span>${l}</span>`).join('');

  const grid = document.createElement('div');
  grid.className = 'heatmap-grid';
  let count = 0;
  for (let i = 0; i < weeks * 7; i++) {
    const day = dates.addDays(start, i);
    const iso = dates.toISO(day);
    const cell = document.createElement('span');
    cell.className = 'cell';
    if (day > today) {
      cell.classList.add('future');
    } else {
      const isDone = done.has(iso);
      if (isDone) {
        cell.classList.add('done');
        count++;
      }
      if (iso === todayISO) cell.classList.add('today');
      cell.title = `${dates.formatLong(day)}: ${isDone ? 'hecho' : 'no hecho'}`;
    }
    grid.append(cell);
  }

  grid.setAttribute('role', 'img');
  grid.setAttribute('aria-label', `${label}: ${count} días hechos en las últimas ${weeks} semanas`);

  wrap.append(document.createElement('span'), months, weekdays, grid);
  return wrap;
}

/** Lunes de la primera semana del heatmap. */
export function heatmapStart(today, weeks) {
  return dates.addDays(dates.weekStart(today), -(weeks - 1) * 7);
}

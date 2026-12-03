// Vista "Historial": por cada hábito, sus estadísticas y un heatmap
// de las últimas semanas.

import { store } from '../store.js';
import * as dates from '../dates.js';
import { heatmapStart, renderHeatmap } from '../heatmap.js';
import { shareImage } from '../native.js';
import { drawStreakImage, streakShareContent } from '../streak-image.js';
import { errorState, escapeHtml, frequencyLabel, plural, skeleton, toast } from '../ui.js';

const WEEKS = 26; // ~6 meses; cabe en el ancho de un móvil

function streakText(n, unit) {
  return unit === 'days' ? plural(n, 'día', 'días') : plural(n, 'semana', 'semanas');
}

async function shareStreak(button, habit, stats) {
  button.disabled = true;
  try {
    const { text, filename } = streakShareContent(habit, stats);
    const result = await shareImage(await drawStreakImage(habit, stats), { filename, title: 'Mi racha', text });
    if (result === 'downloaded') toast('Imagen descargada ✔', 'success');
  } catch (err) {
    toast(`No se pudo compartir: ${err.message}`, 'error');
  } finally {
    button.disabled = false;
  }
}

export async function render(container, ctx, options = {}) {
  const { signal } = options;
  container.innerHTML = `<ul class="habit-list">${skeleton(3)}</ul>`;

  const today = dates.today();
  let habits, checks, stats;
  try {
    [habits, checks, stats] = await Promise.all([
      store.listHabits(),
      store.listChecks({ start: dates.toISO(heatmapStart(today, WEEKS)), end: dates.toISO(today) }),
      store.allStats(dates.toISO(today)),
    ]);
  } catch (err) {
    if (signal?.aborted) return;
    container.replaceChildren(errorState(err, { onRetry: () => render(container, ctx, options) }));
    return;
  }

  // Si mientras esperábamos cambiaste de pestaña, #view ya es de otra vista
  if (signal?.aborted) return;

  if (habits.length === 0) {
    container.innerHTML = `
      <div class="empty-state">
        <p>Cuando tengas hábitos, aquí verás tu progreso.</p>
        <button class="btn primary" id="create-first">Crear un hábito</button>
      </div>`;
    container.querySelector('#create-first').addEventListener('click', () => ctx.navigate('habitos', { create: true }));
    return;
  }

  const statsById = Object.fromEntries(stats.map((s) => [s.habit_id, s]));
  const doneById = {};
  for (const c of checks) {
    if (!c.done) continue;
    (doneById[c.habit_id] ??= new Set()).add(c.date);
  }

  container.replaceChildren(
    ...habits.map((h) => {
      const s = statsById[h.id];
      const card = document.createElement('article');
      card.className = 'history-card';
      card.style.setProperty('--habit-color', h.color);
      card.innerHTML = `
        <header class="history-head">
          <span class="habit-emoji" aria-hidden="true">${escapeHtml(h.emoji || '•')}</span>
          <span class="habit-text">
            <span class="habit-name">${escapeHtml(h.name)}</span>
            <span class="habit-meta">${escapeHtml(frequencyLabel(h))} · ${plural(s?.total_done ?? 0, 'vez', 'veces')} en total</span>
          </span>
          ${
            s?.current_streak > 0
              ? `<button type="button" class="btn small share-btn" aria-label="Compartir la racha de ${escapeHtml(h.name)}">Compartir</button>`
              : ''
          }
        </header>
        <dl class="stats-grid">
          <div><dt>Racha actual</dt><dd>${s ? streakText(s.current_streak, s.streak_unit) : '—'}</dd></div>
          <div><dt>Mejor racha</dt><dd>${s ? streakText(s.best_streak, s.streak_unit) : '—'}</dd></div>
          <div><dt>Últimos 7 días</dt><dd>${s ? Math.round(s.last_7_days_pct) : 0} %</dd></div>
          <div><dt>Últimos 30 días</dt><dd>${s ? Math.round(s.last_30_days_pct) : 0} %</dd></div>
        </dl>`;
      card.querySelector('.share-btn')?.addEventListener('click', (e) => shareStreak(e.currentTarget, h, s));
      card.append(renderHeatmap({ done: doneById[h.id] ?? new Set(), weeks: WEEKS, today, label: h.name }));
      return card;
    }),
  );
}

// Vista "Hoy": lista de hábitos con checkbox para el día seleccionado.
// Con las flechas puedes ir a días pasados y marcar lo que se te olvidó.

import { api } from '../api.js';
import * as dates from '../dates.js';
import { errorState, escapeHtml, frequencyLabel, streakLabel, toast } from '../ui.js';

let selected = dates.today();

export async function render(container, ctx, { signal } = {}) {
  // Si la app se quedó abierta de un día para otro, no dejamos "selected" en el futuro
  if (selected > dates.today()) selected = dates.today();

  container.innerHTML = `
    <div class="day-nav">
      <button class="icon-btn" data-nav="-1" aria-label="Día anterior">‹</button>
      <div class="day-label">
        <strong id="day-name"></strong>
        <span id="day-date" class="muted small"></span>
      </div>
      <button class="icon-btn" data-nav="1" aria-label="Día siguiente">›</button>
    </div>
    <button class="link-btn" id="back-today" hidden>Volver a hoy</button>
    <div id="today-summary"></div>
    <ul class="habit-list" id="today-list"><li class="muted center">Cargando…</li></ul>
  `;

  const list = container.querySelector('#today-list');
  const summary = container.querySelector('#today-summary');
  const nextBtn = container.querySelector('[data-nav="1"]');
  const backToday = container.querySelector('#back-today');
  let loadId = 0;

  function paintNav() {
    const isToday = dates.isSameDay(selected, dates.today());
    container.querySelector('#day-name').textContent = dates.dayLabel(selected);
    container.querySelector('#day-date').textContent = dates.formatLong(selected);
    nextBtn.disabled = isToday;
    backToday.hidden = isToday;
  }

  async function fetchData() {
    const day = dates.toISO(selected);
    // Toda la semana del día seleccionado (lunes a domingo), sin pasar de hoy
    const monday = dates.weekStart(selected);
    const sunday = dates.addDays(monday, 6);
    const weekEnd = sunday < dates.today() ? sunday : dates.today();
    const [habits, checks, stats] = await Promise.all([
      api.listHabits(),
      api.listChecks({ start: dates.toISO(monday), end: dates.toISO(weekEnd) }),
      api.allStats(dates.toISO(dates.today())),
    ]);
    return { day, habits, checks, stats };
  }

  async function load() {
    const id = ++loadId;
    paintNav();
    // Respuesta obsoleta: cambiaste de día (loadId) o de pestaña (signal)
    const stale = () => id !== loadId || signal?.aborted;
    try {
      const data = await fetchData();
      if (!stale()) paint(data);
    } catch (err) {
      if (stale()) return;
      summary.replaceChildren();
      list.replaceChildren(errorState(err, { onRetry: load }));
    }
  }

  function paint({ day, habits, checks, stats }) {
    if (habits.length === 0) {
      summary.replaceChildren();
      list.innerHTML = `
        <li class="empty-state">
          <p>Aún no tienes hábitos.</p>
          <button class="btn primary" id="create-first">Crear mi primer hábito</button>
        </li>`;
      list.querySelector('#create-first').addEventListener('click', () => ctx.navigate('habitos', { create: true }));
      return;
    }

    const doneToday = new Set(checks.filter((c) => c.done && c.date === day).map((c) => c.habit_id));
    const weekCount = {};
    for (const c of checks) if (c.done) weekCount[c.habit_id] = (weekCount[c.habit_id] || 0) + 1;
    const statsById = Object.fromEntries(stats.map((s) => [s.habit_id, s]));
    const thisWeek = dates.isSameDay(dates.weekStart(selected), dates.weekStart(dates.today()));

    const done = habits.filter((h) => doneToday.has(h.id)).length;
    const pct = Math.round((done / habits.length) * 100);
    summary.innerHTML = `
      <div class="summary">
        <span><strong>${done}</strong> de ${habits.length} hechos</span>
        <div class="progress" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100">
          <div style="width:${pct}%"></div>
        </div>
      </div>`;

    list.innerHTML = habits
      .map((h) => {
        const checked = doneToday.has(h.id);
        const meta = [streakLabel(statsById[h.id])];
        if (h.frequency.type === 'weekly') {
          meta.push(`${weekCount[h.id] || 0}/${h.frequency.times_per_week} ${thisWeek ? 'esta semana' : 'esa semana'}`);
        } else {
          meta.push(frequencyLabel(h));
        }
        return `
          <li class="habit-item${checked ? ' done' : ''}" style="--habit-color:${h.color}">
            <label class="check">
              <input type="checkbox" data-habit="${escapeHtml(h.id)}" ${checked ? 'checked' : ''}>
              <span class="check-box" aria-hidden="true"></span>
              <span class="habit-emoji" aria-hidden="true">${escapeHtml(h.emoji || '•')}</span>
              <span class="habit-text">
                <span class="habit-name">${escapeHtml(h.name)}</span>
                <span class="habit-meta">${meta.map(escapeHtml).join(' · ')}</span>
              </span>
            </label>
          </li>`;
      })
      .join('');
  }

  list.addEventListener('change', async (e) => {
    const input = e.target.closest('input[data-habit]');
    if (!input) return;
    const done = input.checked;
    input.closest('.habit-item').classList.toggle('done', done);
    input.disabled = true;
    try {
      await api.setCheck(input.dataset.habit, dates.toISO(selected), done);
      await load();
    } catch (err) {
      input.checked = !done;
      input.closest('.habit-item').classList.toggle('done', !done);
      toast(err.message, 'error');
    } finally {
      input.disabled = false;
    }
  });

  container.querySelectorAll('[data-nav]').forEach((btn) => {
    btn.addEventListener('click', () => {
      selected = dates.addDays(selected, Number(btn.dataset.nav));
      load();
    });
  });
  backToday.addEventListener('click', () => {
    selected = dates.today();
    load();
  });

  await load();
}

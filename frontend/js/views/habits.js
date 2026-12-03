// Vista "Hábitos": crear, editar, archivar y borrar.

import { clearReminder } from '../reminders.js';
import { store } from '../store.js';
import { errorState, escapeHtml, frequencyLabel, skeleton, toast } from '../ui.js';
import { openHabitForm } from './habit-form.js';

let showArchived = false;

export async function render(container, ctx, options = {}) {
  container.innerHTML = `
    <div class="toolbar">
      <button class="btn primary" id="new-habit">+ Nuevo hábito</button>
      <label class="toggle">
        <input type="checkbox" id="show-archived" ${showArchived ? 'checked' : ''}>
        <span>Archivados</span>
      </label>
    </div>
    <ul class="manage-list" id="manage-list">${skeleton(3)}</ul>
  `;

  const list = container.querySelector('#manage-list');
  let habits = [];

  const { signal } = options;

  async function load() {
    try {
      habits = await store.listHabits(true);
      if (signal?.aborted) return; // cambiaste de pestaña mientras cargaba
      paint();
    } catch (err) {
      if (signal?.aborted) return;
      list.replaceChildren(errorState(err, { onRetry: load }));
    }
  }

  function paint() {
    const visible = habits.filter((h) => showArchived || !h.archived);
    if (visible.length === 0) {
      list.innerHTML = `<li class="empty-state"><p>${
        habits.length ? 'No hay hábitos activos.' : 'Aún no tienes hábitos. ¡Crea el primero!'
      }</p></li>`;
      return;
    }
    list.innerHTML = visible
      .map(
        (h) => `
        <li class="manage-item${h.archived ? ' archived' : ''}" style="--habit-color:${h.color}">
          <span class="habit-emoji" aria-hidden="true">${escapeHtml(h.emoji || '•')}</span>
          <span class="habit-text">
            <span class="habit-name">${escapeHtml(h.name)}</span>
            <span class="habit-meta">${escapeHtml(frequencyLabel(h))}${h.archived ? ' · Archivado' : ''}</span>
          </span>
          <span class="item-actions">
            <button class="btn small" data-action="edit" data-id="${escapeHtml(h.id)}">Editar</button>
            <button class="btn small" data-action="${h.archived ? 'unarchive' : 'archive'}" data-id="${escapeHtml(h.id)}">
              ${h.archived ? 'Restaurar' : 'Archivar'}
            </button>
            <button class="btn small danger" data-action="delete" data-id="${escapeHtml(h.id)}" aria-label="Borrar ${escapeHtml(h.name)}">Borrar</button>
          </span>
        </li>`,
      )
      .join('');
  }

  async function create() {
    const saved = await openHabitForm();
    if (saved) {
      toast(`“${saved.name}” creado`, 'success');
      await load();
    }
  }

  list.addEventListener('click', async (e) => {
    const btn = e.target.closest('[data-action]');
    if (!btn) return;
    const habit = habits.find((h) => h.id === btn.dataset.id);
    if (!habit) return;

    try {
      switch (btn.dataset.action) {
        case 'edit': {
          const saved = await openHabitForm(habit);
          if (saved) toast('Cambios guardados', 'success');
          else return;
          break;
        }
        case 'archive':
          await store.archiveHabit(habit.id);
          await clearReminder(habit).catch(() => {});
          toast(`“${habit.name}” archivado`);
          break;
        case 'unarchive':
          await store.unarchiveHabit(habit.id);
          toast(`“${habit.name}” restaurado`);
          break;
        case 'delete':
          if (!confirm(`¿Borrar “${habit.name}” y todo su historial? No se puede deshacer.`)) return;
          await store.deleteHabit(habit.id);
          await clearReminder(habit).catch(() => {});
          toast(`“${habit.name}” borrado`);
          break;
      }
      await load();
    } catch (err) {
      toast(err.message, 'error');
    }
  });

  container.querySelector('#new-habit').addEventListener('click', create);
  container.querySelector('#show-archived').addEventListener('change', (e) => {
    showArchived = e.target.checked;
    paint();
  });

  await load();
  if (options.create && !signal?.aborted) create();
}

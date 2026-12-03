// Diálogo para crear o editar un hábito.
// openHabitForm(habit?) devuelve una promesa con el hábito guardado,
// o null si se cancela.

import { getReminder, remindersSupported, setReminder } from '../reminders.js';
import { store } from '../store.js';
import { toast } from '../ui.js';

const COLORS = ['#22c55e', '#14b8a6', '#3b82f6', '#a855f7', '#ec4899', '#ef4444', '#f97316', '#eab308'];
const EMOJIS = ['📚', '💪', '🏃', '🧘', '💧', '🥗', '😴', '✍️', '🎸', '🧹'];

const dialog = document.getElementById('habit-dialog');
const form = document.getElementById('habit-form');
const errorEl = document.getElementById('habit-form-error');
const timesField = document.getElementById('times-field');

// Construye los botones de emoji y colores una sola vez
document.getElementById('emoji-presets').innerHTML = EMOJIS.map(
  (e) => `<button type="button" class="emoji-btn" data-emoji="${e}" aria-label="Usar ${e}">${e}</button>`,
).join('');

document.getElementById('color-swatches').innerHTML = COLORS.map(
  (c) =>
    `<label class="swatch" style="--c:${c}"><input type="radio" name="color" value="${c}" aria-label="Color ${c}"></label>`,
).join('');

form.addEventListener('click', (e) => {
  const btn = e.target.closest('[data-emoji]');
  if (btn) form.emoji.value = btn.dataset.emoji;
});

function syncFrequency() {
  timesField.hidden = form.freq.value !== 'weekly';
}
form.addEventListener('change', (e) => {
  if (e.target.name === 'freq') syncFrequency();
});

function fill(habit) {
  form.name.value = habit?.name ?? '';
  form.emoji.value = habit?.emoji ?? '';
  const color = habit?.color ?? COLORS[0];
  const radio = [...form.color].find((r) => r.value === color);
  if (radio) radio.checked = true;
  else form.color[0].checked = true;
  form.freq.value = habit?.frequency.type ?? 'daily';
  form.times_per_week.value = String(habit?.frequency.times_per_week ?? 3);
  syncFrequency();
  document.getElementById('reminder-field').hidden = !remindersSupported();
  form.reminder.value = (habit && getReminder(habit.id)) ?? '';
}

function readPayload() {
  const weekly = form.freq.value === 'weekly';
  return {
    name: form.name.value.trim(),
    emoji: form.emoji.value.trim() || null,
    color: form.color.value,
    frequency: weekly
      ? { type: 'weekly', times_per_week: Number(form.times_per_week.value) }
      : { type: 'daily', times_per_week: null },
  };
}

export function openHabitForm(habit = null) {
  return new Promise((resolve) => {
    let finished = false;
    const submit = form.querySelector('[type=submit]');

    document.getElementById('habit-dialog-title').textContent = habit ? 'Editar hábito' : 'Nuevo hábito';
    errorEl.hidden = true;
    fill(habit);

    function finish(value) {
      if (finished) return;
      finished = true;
      form.removeEventListener('submit', onSubmit);
      dialog.removeEventListener('close', onClose);
      if (dialog.open) dialog.close();
      resolve(value);
    }

    function onClose() {
      finish(null);
    }

    async function onSubmit(e) {
      e.preventDefault();
      const payload = readPayload();
      if (!payload.name) {
        errorEl.textContent = 'Ponle un nombre al hábito';
        errorEl.hidden = false;
        form.name.focus();
        return;
      }
      submit.disabled = true;
      try {
        const saved = habit ? await store.updateHabit(habit.id, payload) : await store.createHabit(payload);
        if (remindersSupported()) {
          // El hábito ya está guardado: si el aviso falla (p. ej. sin permiso), solo se avisa
          await setReminder(saved, form.reminder.value || null).catch((err) => toast(err.message, 'error', 6000));
        }
        finish(saved);
      } catch (err) {
        errorEl.textContent = err.message;
        errorEl.hidden = false;
      } finally {
        submit.disabled = false;
      }
    }

    form.addEventListener('submit', onSubmit);
    dialog.addEventListener('close', onClose);
    dialog.showModal();
    if (!habit) form.name.focus();
  });
}

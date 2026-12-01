// Pequeñas utilidades de interfaz compartidas por las vistas.

/** Escapa texto del usuario antes de meterlo en innerHTML. */
export function escapeHtml(s) {
  return String(s ?? '').replace(
    /[&<>"']/g,
    (c) =>
      ({
        '&': '&amp;',
        '<': '&lt;',
        '>': '&gt;',
        '"': '&quot;',
        "'": '&#39;',
      })[c],
  );
}

export function toast(message, type = 'info', duration = 2600) {
  const area = document.getElementById('toasts');
  const el = document.createElement('div');
  el.className = `toast ${type}`;
  // La zona de avisos es aria-live="polite"; los errores interrumpen (role=alert)
  if (type === 'error') el.setAttribute('role', 'alert');
  el.textContent = message;
  area.append(el);
  setTimeout(() => el.classList.add('hide'), duration);
  setTimeout(() => el.remove(), duration + 400);
}

export function frequencyLabel(habit) {
  const f = habit.frequency;
  return f.type === 'daily' ? 'Cada día' : `${f.times_per_week} ${f.times_per_week === 1 ? 'día' : 'días'}/semana`;
}

export function plural(n, one, many) {
  return `${n} ${n === 1 ? one : many}`;
}

export function streakLabel(stats) {
  if (!stats || stats.current_streak === 0) return 'Sin racha';
  const unit = stats.streak_unit === 'days' ? ['día', 'días'] : ['semana', 'semanas'];
  return `🔥 ${plural(stats.current_streak, ...unit)}`;
}

export function errorState(err, { onRetry } = {}) {
  const box = document.createElement('div');
  box.className = 'empty-state';
  box.innerHTML = `<p>⚠️ ${escapeHtml(err.message)}</p>`;
  if (onRetry) {
    const btn = document.createElement('button');
    btn.className = 'btn';
    btn.textContent = 'Reintentar';
    btn.addEventListener('click', onRetry);
    box.append(btn);
  }
  return box;
}

/**
 * Esqueleto de carga: `n` filas grises que imitan la lista mientras llegan los
 * datos. Si tarda más de 4 s (Render despertando), CSS muestra un aviso.
 * Devuelve HTML para meter dentro de un <ul>.
 */
export function skeleton(n = 3) {
  const row = `
    <li class="skeleton-item" aria-hidden="true">
      <span class="sk-circle"></span>
      <span class="sk-lines"><span></span><span></span></span>
    </li>`;
  return `
    <li class="visually-hidden" role="status">Cargando…</li>
    ${row.repeat(n)}
    <li class="loading-note" role="status">
      Despertando el servidor… La primera carga tras un rato sin uso puede tardar hasta un minuto.
    </li>`;
}

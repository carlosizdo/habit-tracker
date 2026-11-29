// Vista "Historial": heatmap y estadísticas (se implementa en el siguiente paso).

export async function render(container) {
  container.innerHTML = `
    <div class="empty-state">
      <p>📅 Aquí verás el heatmap y las estadísticas de cada hábito.</p>
      <p class="muted small">Próximamente.</p>
    </div>`;
}

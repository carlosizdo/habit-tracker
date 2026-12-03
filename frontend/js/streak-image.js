// Imagen de la racha para compartir (1080×1080, cabe en cualquier red social).
// Se dibuja en un <canvas> en el propio dispositivo: no se manda nada a ningún
// servidor.

const SIZE = 1080;

/** 'día'/'días' o 'semana'/'semanas'. */
function units(n, weeks) {
  const word = weeks ? 'semana' : 'día';
  return n === 1 ? word : `${word}s`;
}

/** Textos de la imagen y del mensaje (separados para testearlos sin canvas). */
export function streakShareContent(habit, stats) {
  const n = stats.current_streak;
  const weeks = stats.streak_unit === 'weeks';
  const followed = (weeks ? 'seguida' : 'seguido') + (n === 1 ? '' : 's');
  const slug = habit.name
    .toLowerCase()
    .normalize('NFD') // «á» → «a» + tilde suelta…
    .replace(/[\u0300-\u036f]/g, '') // …y se quita la tilde
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  return {
    emoji: habit.emoji || '🔥',
    number: String(n),
    unit: `${units(n, weeks)} ${followed}`,
    name: habit.name,
    best: `Mejor racha: ${stats.best_streak} ${units(stats.best_streak, weeks)}`,
    text: `Llevo ${n} ${units(n, weeks)} ${followed} con «${habit.name}» 🔥`,
    filename: `racha-${slug || 'habito'}.png`,
  };
}

/** Recorta `text` con «…» para que quepa en `maxWidth`. */
function fit(ctx, text, maxWidth) {
  if (ctx.measureText(text).width <= maxWidth) return text;
  let t = text;
  while (t.length > 1 && ctx.measureText(`${t}…`).width > maxWidth) t = t.slice(0, -1);
  return `${t.trimEnd()}…`;
}

/** Dibuja la imagen y devuelve un Blob PNG. */
export function drawStreakImage(habit, stats) {
  const c = streakShareContent(habit, stats);
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = SIZE;
  const ctx = canvas.getContext('2d');
  const font = (weight, px) => `${weight} ${px}px system-ui, -apple-system, "Segoe UI", Roboto, sans-serif`;

  // Fondo con el color del hábito
  const bg = ctx.createLinearGradient(0, 0, SIZE, SIZE);
  bg.addColorStop(0, habit.color || '#22c55e');
  bg.addColorStop(1, '#0f1115');
  ctx.fillStyle = bg;
  ctx.fillRect(0, 0, SIZE, SIZE);

  // Tarjeta blanca
  ctx.fillStyle = '#ffffff';
  ctx.beginPath();
  ctx.roundRect(90, 90, SIZE - 180, SIZE - 180, 56);
  ctx.fill();

  ctx.textAlign = 'center';
  ctx.textBaseline = 'alphabetic';
  ctx.fillStyle = '#15181e';
  ctx.font = font(400, 150);
  ctx.fillText(c.emoji, SIZE / 2, 330);

  ctx.font = font(800, 260);
  ctx.fillText(c.number, SIZE / 2, 590);

  ctx.font = font(600, 56);
  ctx.fillStyle = '#646b78';
  ctx.fillText(c.unit, SIZE / 2, 670);

  ctx.font = font(700, 64);
  ctx.fillStyle = '#15181e';
  ctx.fillText(fit(ctx, c.name, SIZE - 300), SIZE / 2, 780);

  ctx.font = font(500, 44);
  ctx.fillStyle = '#646b78';
  ctx.fillText(c.best, SIZE / 2, 850);

  ctx.font = font(700, 40);
  ctx.fillStyle = '#15803d';
  ctx.fillText('✓ Hábitos', SIZE / 2, 940);

  return new Promise((resolve, reject) =>
    canvas.toBlob((blob) => (blob ? resolve(blob) : reject(new Error('No se pudo crear la imagen'))), 'image/png'),
  );
}

"""Genera los iconos PNG de la PWA sin dependencias (solo la librería estándar).

Dibuja un fondo verde a sangre (sirve como icono "maskable": Android lo
recorta en círculo o squircle) con un check blanco centrado dentro de la
zona segura (el 80 % central).

Uso (desde la raíz del repo):
    python3 scripts/make_icons.py
"""

import math
import struct
import zlib
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "frontend" / "icons"

BG = (22, 163, 74)  # #16a34a, el --primary del modo claro
FG = (255, 255, 255)

# Check en coordenadas normalizadas (0-1) y grosor del trazo
CHECK = [(0.30, 0.52), (0.44, 0.66), (0.71, 0.37)]
STROKE = 0.085

SIZES = {
    "icon-192.png": 192,
    "icon-512.png": 512,
    "apple-touch-icon.png": 180,
}


def dist_to_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def render(size: int) -> bytes:
    pts = [(x * size, y * size) for x, y in CHECK]
    half = STROKE * size / 2
    rows = []
    for y in range(size):
        row = bytearray([0])  # filtro PNG "None" al inicio de cada fila
        for x in range(size):
            cx, cy = x + 0.5, y + 0.5
            d = min(dist_to_segment(cx, cy, *pts[i], *pts[i + 1]) for i in range(len(pts) - 1))
            # Antialiasing analítico: cobertura según la distancia al borde del trazo
            a = max(0.0, min(1.0, half - d + 0.5))
            row += bytes(round(b + (f - b) * a) for b, f in zip(BG, FG))
        rows.append(bytes(row))
    return png(size, size, b"".join(rows))


def png(w: int, h: int, raw: bytes) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)  # 8 bits, RGB
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for name, size in SIZES.items():
        (OUT / name).write_bytes(render(size))
        print(f"✔ {OUT.relative_to(OUT.parent.parent)}/{name} ({size}x{size})")


if __name__ == "__main__":
    main()

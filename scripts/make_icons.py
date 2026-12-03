"""Genera los iconos y pantallas de carga de la web y de las apps, sin
dependencias (solo la librería estándar).

Dibuja un fondo verde a sangre con un check blanco centrado:
- Web (PWA): el check ocupa el 80 % central, así el icono sirve como
  "maskable" (Android lo recorta en círculo o squircle).
- iOS: icono de 1024×1024 sin transparencia (lo exige el App Store).
- Android: iconos clásicos (cuadrado y redondo) y el adaptativo, cuyo primer
  plano lleva el check dentro de la zona segura (el 61 % central: el
  sistema puede recortar el resto); el fondo es el color ic_launcher_background.
- Pantallas de carga (splash) de iOS y Android: verde con el check pequeño.

Uso (desde la raíz del repo):
    python3 scripts/make_icons.py
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ANDROID_RES = ROOT / "android" / "app" / "src" / "main" / "res"
IOS_ASSETS = ROOT / "ios" / "App" / "App" / "Assets.xcassets"

BG = (22, 163, 74)  # #16a34a, el --primary del modo claro
FG = (255, 255, 255)
BG_HEX = "#16A34A"

# Check en coordenadas normalizadas (0-1) dentro de su cuadro y grosor del trazo
CHECK = [(0.30, 0.52), (0.44, 0.66), (0.71, 0.37)]
STROKE = 0.085


def dist_to_segment(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def render(w: int, h: int, box: float, circle: bool = False) -> bytes:
    """PNG de w×h con el check en un cuadro de lado `box` (en píxeles) centrado.

    circle=True: fuera del círculo inscrito es transparente (icono redondo).
    """
    ox, oy = (w - box) / 2, (h - box) / 2
    pts = [(ox + x * box, oy + y * box) for x, y in CHECK]
    half = STROKE * box / 2
    # Solo se calcula la distancia al check cerca de él: el resto es fondo
    x0 = max(0, int(min(p[0] for p in pts) - half - 2))
    x1 = min(w, int(max(p[0] for p in pts) + half + 2))
    y0 = max(0, int(min(p[1] for p in pts) - half - 2))
    y1 = min(h, int(max(p[1] for p in pts) + half + 2))

    channels = 4 if circle else 3
    radius = min(w, h) / 2
    rows = []
    for y in range(h):
        row = bytearray([0])  # filtro PNG "None" al inicio de cada fila
        for x in range(w):
            cx, cy = x + 0.5, y + 0.5
            a = 0.0
            if x0 <= x < x1 and y0 <= y < y1:
                d = min(dist_to_segment(cx, cy, *pts[i], *pts[i + 1]) for i in range(len(pts) - 1))
                # Antialiasing analítico: cobertura según la distancia al borde del trazo
                a = max(0.0, min(1.0, half - d + 0.5))
            pixel = bytes(round(b + (f - b) * a) for b, f in zip(BG, FG, strict=True))
            if circle:
                edge = radius - math.hypot(cx - w / 2, cy - h / 2)
                pixel += bytes([round(255 * max(0.0, min(1.0, edge + 0.5)))])
            row += pixel
        rows.append(bytes(row))
    return png(w, h, b"".join(rows), channels)


def png(w: int, h: int, raw: bytes, channels: int = 3) -> bytes:
    def chunk(kind: bytes, data: bytes) -> bytes:
        crc = struct.pack(">I", zlib.crc32(kind + data))
        return struct.pack(">I", len(data)) + kind + data + crc

    color_type = 6 if channels == 4 else 2  # RGBA o RGB, 8 bits
    ihdr = struct.pack(">IIBBBBB", w, h, 8, color_type, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", zlib.compress(raw, 9))
        + chunk(b"IEND", b"")
    )


def targets():
    """(ruta, ancho, alto, lado del check, redondo)"""
    web = ROOT / "frontend" / "icons"
    yield web / "icon-192.png", 192, 192, 192, False
    yield web / "icon-512.png", 512, 512, 512, False
    yield web / "apple-touch-icon.png", 180, 180, 180, False

    yield IOS_ASSETS / "AppIcon.appiconset" / "AppIcon-512@2x.png", 1024, 1024, 1024, False
    for name in ("splash-2732x2732.png", "splash-2732x2732-1.png", "splash-2732x2732-2.png"):
        yield IOS_ASSETS / "Splash.imageset" / name, 2732, 2732, 2732 * 0.2, False

    for density, scale in {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}.items():
        icon, fg = round(48 * scale), round(108 * scale)
        folder = ANDROID_RES / f"mipmap-{density}"
        yield folder / "ic_launcher.png", icon, icon, icon, False
        yield folder / "ic_launcher_round.png", icon, icon, icon, True
        # 108 dp de lienzo, 66 dp visibles seguro: el check en un cuadro de 66 dp
        yield folder / "ic_launcher_foreground.png", fg, fg, fg * 66 / 108, False

    for splash in sorted(ANDROID_RES.glob("drawable*/splash.png")):
        w, h = struct.unpack(">II", splash.read_bytes()[16:24])
        yield splash, w, h, min(w, h) * 0.3, False


def main():
    cache: dict[tuple, bytes] = {}
    for path, w, h, box, circle in targets():
        if not path.parent.exists():
            continue  # p. ej. sin la carpeta android/ o ios/
        key = (w, h, round(box, 3), circle)
        if key not in cache:
            cache[key] = render(w, h, box, circle)
        path.write_bytes(cache[key])
        print(f"✔ {path.relative_to(ROOT)} ({w}x{h})")

    # Fondo del icono adaptativo de Android: el mismo verde
    colors = ANDROID_RES / "values" / "ic_launcher_background.xml"
    if colors.exists():
        colors.write_text(
            '<?xml version="1.0" encoding="utf-8"?>\n<resources>\n'
            f'    <color name="ic_launcher_background">{BG_HEX}</color>\n</resources>\n'
        )
        print(f"✔ {colors.relative_to(ROOT)} ({BG_HEX})")


if __name__ == "__main__":
    main()

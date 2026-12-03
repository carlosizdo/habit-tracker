"""Comprueba que los textos de las tiendas caben en los límites de caracteres.

Cada campo de textos-*.md va precedido de un comentario
`<!-- campo: nombre | max: 30 -->`; su texto es todo lo que sigue hasta el
siguiente título (##). Las tiendas cuentan caracteres, no bytes.

Uso: python3 docs/store/check_lengths.py
"""

import re
import sys
from pathlib import Path

FIELD = re.compile(r"<!-- campo: (\w+) \| max: (\d+) -->\n(.*?)(?=\n## |\Z)", re.S)


def main() -> int:
    ok = True
    for path in sorted(Path(__file__).parent.glob("text*-*.md")):
        print(path.name)
        for name, limit, text in FIELD.findall(path.read_text(encoding="utf-8")):
            length = len(text.strip())
            fits = length <= int(limit)
            ok &= fits
            print(f"  {'✔' if fits else '✘'} {name}: {length}/{limit}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())

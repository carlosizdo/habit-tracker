"""Servidor estático para desarrollar el frontend sin caché.

`python -m http.server` deja que el navegador guarde en caché el CSS y el JS,
así que al editar a veces ves la versión vieja. Este servidor añade
`Cache-Control: no-store` para que cada recarga use los ficheros actuales.

Uso (desde la raíz del repo):
    python3 scripts/serve_frontend.py            # http://127.0.0.1:5500
    python3 scripts/serve_frontend.py --port 8080
"""

import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"


class NoCacheHandler(SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


class Server(ThreadingHTTPServer):
    # La cola por defecto es de 5 conexiones: el navegador pide todos los
    # módulos JS a la vez y, en macOS, las que no caben se cortan
    # (ERR_CONNECTION_RESET) y la app no arranca. Hacía fallar los E2E a veces.
    request_queue_size = 128


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--port", type=int, default=5500)
    parser.add_argument("--host", default="127.0.0.1")
    args = parser.parse_args()

    handler = partial(NoCacheHandler, directory=str(FRONTEND_DIR))
    with Server((args.host, args.port), handler) as server:
        print(f"Frontend en http://{args.host}:{args.port} (sin caché). Ctrl+C para parar.")
        server.serve_forever()


if __name__ == "__main__":
    main()

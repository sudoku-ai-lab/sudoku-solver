from __future__ import annotations

import argparse
import sys
import threading
import webbrowser
from collections.abc import Sequence

HOST = "127.0.0.1"
DEFAULT_PORT = 8000


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m sudoku.web",
        description="Sobe a interface de demonstração em http://127.0.0.1:<porta>.",
    )
    parser.add_argument(
        "-p", "--port", type=int, default=DEFAULT_PORT, help=f"porta (padrão: {DEFAULT_PORT})"
    )
    parser.add_argument("--no-browser", action="store_true", help="não abre o navegador ao iniciar")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        import uvicorn

        from sudoku.web.app import create_app
    except ImportError:
        print(
            'erro: a interface precisa do extra web; instale com `pip install -e ".[web]"`.',
            file=sys.stderr,
        )
        return 2
    url = f"http://{HOST}:{args.port}"
    print(f"interface em {url} (Ctrl+C para parar)", file=sys.stderr)
    if not args.no_browser:
        threading.Timer(1.5, webbrowser.open, args=(url,)).start()
    uvicorn.run(create_app(), host=HOST, port=args.port, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""CLI principal: `remove-bg serve` (servidor web local)."""

from __future__ import annotations

import argparse
import errno
import socket
import sys
import threading
import time
import webbrowser
from pathlib import Path

from app.config import APP_VERSION, DEFAULT_HOST, DEFAULT_PORT, get_paths


def _bind_error(host: str, port: int) -> int | None:
    """Testa se a porta pode ser aberta. Retorna errno do erro ou None."""
    family = socket.AF_INET6 if ":" in host else socket.AF_INET
    with socket.socket(family, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return None
        except OSError as exc:
            return exc.errno


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="remove-bg",
        description="Remoção de fundo, compressão, avatar e vetorização (CLI + web local).",
    )
    parser.add_argument(
        "--version", action="version", version=f"remove-bg {APP_VERSION}"
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="comando")

    serve = sub.add_parser("serve", help="Inicia o servidor web local e a API")
    serve.add_argument("--host", default=DEFAULT_HOST)
    serve.add_argument(
        "--port",
        type=int,
        default=DEFAULT_PORT,
        help=f"Porta (padrão: {DEFAULT_PORT})",
    )
    serve.add_argument(
        "--open",
        action="store_true",
        dest="open_browser",
        help="Abre o navegador padrão ao iniciar",
    )
    serve.add_argument(
        "--base",
        type=Path,
        default=None,
        help="Diretório de trabalho com images/, originals/ etc. (padrão: app/)",
    )
    serve.add_argument(
        "--data-dir",
        type=Path,
        default=None,
        help="Diretório do banco SQLite e temporários (padrão: data/)",
    )
    serve.add_argument(
        "--web-dir",
        type=Path,
        default=None,
        help="Diretório do build do frontend (padrão: web/dist)",
    )
    serve.add_argument(
        "--workers",
        type=int,
        default=None,
        help="Número de processos trabalhadores em paralelo",
    )
    return parser


def _serve(args: argparse.Namespace) -> int:
    from app.server import create_app

    paths = get_paths(
        base=args.base, data_dir=args.data_dir, web_dir=args.web_dir
    )
    port = int(args.port)
    error = _bind_error(args.host, port)
    if error is not None:
        if error == errno.EADDRINUSE:
            print(
                f"❌ A porta {port} já está em uso. Escolha outra com --port <número>.",
                file=sys.stderr,
                flush=True,
            )
        elif error == errno.EACCES:
            print(
                f"❌ Sem permissão para abrir a porta {port}. Portas abaixo de 1024 exigem "
                "root no macOS/Linux; escolha outra com --port <número>.",
                file=sys.stderr,
                flush=True,
            )
        else:
            print(
                f"❌ Não foi possível abrir {args.host}:{port} (errno {error}).",
                file=sys.stderr,
                flush=True,
            )
        return 1

    app = create_app(paths=paths, workers=args.workers)
    url = f"http://{args.host}:{port}/"
    if args.open_browser:

        def _open_browser() -> None:
            time.sleep(0.9)
            webbrowser.open(url)

        threading.Thread(target=_open_browser, daemon=True).start()
    if args.host not in ("127.0.0.1", "localhost", "::1"):
        print(
            "⚠️  O app não possui autenticação. Use em rede local confiável e não exponha à internet.",
            flush=True,
        )
    print(
        f"remove-bg disponível em {url} (base: {paths.base})",
        flush=True,
    )
    import uvicorn

    uvicorn.run(app, host=args.host, port=port, log_level="info")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.command == "serve":
        return _serve(args)
    parser.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())

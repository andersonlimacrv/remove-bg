#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHONUTF8=1

# Garante o build do frontend (web/dist) antes de subir o servidor.
if [ ! -f "web/dist/index.html" ] && command -v npm >/dev/null 2>&1; then
  echo "Frontend não compilado; instalando dependências e gerando build em web/dist…"
  (cd web && npm install && npm run build)
fi

if command -v uv >/dev/null 2>&1; then
  exec uv run remove-bg serve --open "$@"
fi

export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
if command -v python3 >/dev/null 2>&1; then
  exec python3 -m app.cli serve --open "$@"
fi
if command -v python >/dev/null 2>&1; then
  exec python -m app.cli serve --open "$@"
fi

echo "Não foi possível encontrar uv ou python no PATH." >&2
exit 1

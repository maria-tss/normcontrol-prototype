#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v python3 >/dev/null; then
  printf '%s\n' 'Нужен Python 3.10 или новее.'
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,10) else "Нужен Python 3.10 или новее.")'
if [ ! -x .venv/bin/python ]; then python3 -m venv .venv; fi
if ! .venv/bin/python -c 'import fastapi, uvicorn, multipart, docx' 2>/dev/null; then
  .venv/bin/python -m pip install --disable-pip-version-check -r requirements.txt
fi
port="$(printenv PORT || printf 8000)"
printf 'NormControl: http://127.0.0.1:%s\n' "$port"
exec .venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port "$port"

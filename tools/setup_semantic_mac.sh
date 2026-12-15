#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
if [[ "$(uname -s)" != Darwin || "$(uname -m)" != arm64 ]]; then
  echo 'Локальная LLM-версия рассчитана на macOS Apple Silicon.' >&2
  exit 1
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else "Нужен Python 3.10+")'
mkdir -p .runtime
python3 -m pip install --target .runtime/mlx-deps 'mlx-lm<0.40'
choice="$(cat profiles/semantic-model.txt 2>/dev/null || echo qwen25)"
case "$choice" in
  qwen25) repo=mlx-community/Qwen2.5-1.5B-Instruct-4bit; dir=model; revision=8b403126fc14f14cfc99bb4cfa72ecbc129ea677;;
  qwen3) repo=mlx-community/Qwen3-4B-Instruct-2507-4bit; dir=model-qwen3; revision=50d427756c6b1b2fe0c0a10f67fbda1fc8e82c1b;;
  *) echo 'Неизвестный профиль модели.' >&2; exit 1;;
esac
PYTHONPATH="$PWD/.runtime/mlx-deps" python3 -c 'import sys; from huggingface_hub import snapshot_download; snapshot_download(sys.argv[1], local_dir=sys.argv[2], revision=sys.argv[3], allow_patterns=["*.json","*.safetensors","*.txt","*.jinja","*.md","LICENSE*"])' "$repo" ".runtime/$dir" "$revision"

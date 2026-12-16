#!/usr/bin/env bash
set -euo pipefail
out="${1:-model-smolvlm}"
revision=2dc2b1f7d13f6ba939bdb21811852ffb5f066727
mkdir -p "$out"
for filename in config.json generation_config.json model.safetensors preprocessor_config.json processor_config.json special_tokens_map.json tokenizer.json tokenizer_config.json; do
  curl -fLsS --retry 2 "https://huggingface.co/HuggingFaceTB/SmolVLM-256M-Instruct/resolve/$revision/$filename" -o "$out/$filename.partial"
  mv "$out/$filename.partial" "$out/$filename"
done
printf '%s\n' "$revision" > "$out/revision.txt"

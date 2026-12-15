"""Isolated MLX worker. The model path is a local directory."""
import json
import sys
from mlx_lm import generate, load

request = json.load(sys.stdin)
model, tokenizer = load(request["model"])
passage = "\n".join(f"{n}: {p}" for n, p in request["paragraphs"])
chat = [{"role": "system", "content": request["prompt"]},
        {"role": "user", "content": "<document>\n" + passage + "\n</document>"}]
prompt = tokenizer.apply_chat_template(chat, tokenize=False, add_generation_prompt=True)
output = generate(model, tokenizer, prompt=prompt, max_tokens=14, verbose=False)
print(json.dumps({"output": output}, ensure_ascii=False))

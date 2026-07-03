"""
generate_tests.py
Generates pytest unit tests for a given Python file, function-by-function.

Two modes (auto-detected):
  1. LORA MODE: if test_generator/models/test_gen_lora_adapter/ exists (the
     adapter you downloaded from Colab), loads the base model + adapter with
     transformers/peft. Needs a few GB RAM; works on CPU but is slow — a
     decent free option if you don't want to install anything else.
  2. OLLAMA MODE (recommended if your PC is weak): falls back to a local
     Ollama model (free, quantized, much faster on CPU). Install Ollama and
     `ollama pull qwen2.5-coder:7b` (or a smaller tag) first.

Usage:
    python generate_tests.py path/to/module.py
"""
import argparse
import ast
import os

ADAPTER_DIR = os.path.join(os.path.dirname(__file__), "models", "test_gen_lora_adapter")
BASE_MODEL = "deepseek-ai/deepseek-coder-1.3b-instruct"
OLLAMA_MODEL = "qwen2.5-coder:7b"

PROMPT = (
    "Write a pytest unit test for the following Python function. "
    "Cover the normal case and at least one edge case.\n\n"
    "```python\n{function}\n```\n\nTest:\n"
)


def get_functions(file_path: str) -> list[dict]:
    with open(file_path, encoding="utf-8", errors="ignore") as f:
        src = f.read()
    tree = ast.parse(src)
    lines = src.splitlines()
    out = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            start, end = node.lineno - 1, getattr(node, "end_lineno", node.lineno)
            out.append({"name": node.name, "source": "\n".join(lines[start:end])})
    return out


_LORA_CACHE = {}  # module-level cache so we don't reload the model per-function


def _load_lora_model():
    """Loads (and caches) the base model + LoRA adapter once per run."""
    if "model" in _LORA_CACHE:
        return _LORA_CACHE["tokenizer"], _LORA_CACHE["model"]

    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM
    from peft import PeftModel

    # IMPORTANT: load the tokenizer from the BASE model on the Hub, not from
    # the adapter folder. The adapter folder's tokenizer.json was saved by
    # whatever (newer) `tokenizers` version Colab had installed, which can
    # produce a format your local (older/pinned) `tokenizers` can't parse —
    # that's the "did not match any variant of untagged enum ModelWrapper"
    # error. The tokenizer itself is unchanged by fine-tuning, so loading it
    # fresh from the Hub (matching your local library version) is safe and
    # avoids the incompatibility entirely.
    try:
        tokenizer = AutoTokenizer.from_pretrained(BASE_MODEL, legacy=False)
    except Exception as fast_err:
        # Some tokenizer.json formats need a newer `tokenizers` library than
        # what's installed. Fall back to the slow (sentencepiece-based)
        # tokenizer, which doesn't depend on tokenizer.json at all.
        print("Fast tokenizer failed to load (likely a `tokenizers` version "
              "mismatch) — falling back to the slow tokenizer. For best "
              "performance, consider running: "
              "pip install -U tokenizers transformers")
        try:
            tokenizer = AutoTokenizer.from_pretrained(
                BASE_MODEL, use_fast=False, legacy=False
            )
        except Exception as e:
            raise RuntimeError(
                "Failed to load the tokenizer via both fast and slow paths. "
                "Try: pip install -U transformers tokenizers sentencepiece"
            ) from e

    base = AutoModelForCausalLM.from_pretrained(
        BASE_MODEL, dtype=torch.float32, device_map="cpu"
    )
    model = PeftModel.from_pretrained(base, ADAPTER_DIR)
    model.eval()

    _LORA_CACHE["tokenizer"] = tokenizer
    _LORA_CACHE["model"] = model
    return tokenizer, model


def _generate_with_lora(function_src: str) -> str:
    import torch

    tokenizer, model = _load_lora_model()

    prompt = PROMPT.format(function=function_src)
    inputs = tokenizer(prompt, return_tensors="pt")
    with torch.no_grad():
        out = model.generate(
            **inputs,
            max_new_tokens=600,
            temperature=0.2,
            do_sample=True,
            pad_token_id=tokenizer.eos_token_id,
        )
    text = tokenizer.decode(
        out[0], skip_special_tokens=True, clean_up_tokenization_spaces=True
    )
    return text[len(prompt):]


def _generate_with_ollama(function_src: str) -> str:
    import ollama
    prompt = PROMPT.format(function=function_src)
    response = ollama.chat(model=OLLAMA_MODEL, messages=[{"role": "user", "content": prompt}])
    return response["message"]["content"]


def generate_for_file(file_path: str, use_lora: bool | None = None) -> str:
    if use_lora is None:
        use_lora = os.path.isdir(ADAPTER_DIR)

    functions = get_functions(file_path)
    output_chunks = [f"# Auto-generated tests for {file_path}\nimport pytest\n"]

    for fn in functions:
        print(f"Generating test for {fn['name']}() "
              f"[{'LoRA' if use_lora else 'Ollama'} mode]...")
        try:
            generated = _generate_with_lora(fn["source"]) if use_lora \
                else _generate_with_ollama(fn["source"])
        except Exception as e:
            print(f"  -> failed ({e}), skipping")
            continue
        output_chunks.append(f"\n# --- test for {fn['name']} ---\n{generated}")

    return "\n".join(output_chunks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file_path")
    parser.add_argument("--out", default=None)
    parser.add_argument("--lora", action="store_true", help="force LoRA mode")
    args = parser.parse_args()

    result = generate_for_file(args.file_path, use_lora=args.lora or None)
    out_path = args.out or f"test_{os.path.basename(args.file_path)}"
    with open(out_path, "w") as f:
        f.write(result)
    print(f"\nSaved generated tests -> {out_path}")
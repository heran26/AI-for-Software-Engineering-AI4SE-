"""
generate_tests.py
Generates pytest unit tests for a given Python file, function-by-function.

Two modes:
  1. OLLAMA MODE (default): uses a local Ollama model (free, quantized, fast
     even on CPU). Install Ollama and `ollama pull qwen2.5-coder:7b` (or a
     smaller tag) first.
  2. LORA MODE (pass --lora): loads the base model + your fine-tuned LoRA
     adapter from test_generator/models/test_gen_lora_adapter/ using
     transformers/peft. Slower on CPU, and only worth using once you've
     fine-tuned on a properly-sized dataset with the chat template (see
     colab_finetune.ipynb) — a small/undertrained adapter can produce
     degenerate output.

Usage:
    python generate_tests.py path/to/module.py          # Ollama (default)
    python generate_tests.py path/to/module.py --lora    # your fine-tuned model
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

    # Use the model's own chat template rather than a raw concatenated
    # string — deepseek-coder-1.3b-instruct was instruction-tuned expecting
    # this exact turn structure, and feeding it raw text is a mismatch that
    # can produce degenerate/malformed output, especially after a small
    # LoRA fine-tune. This only helps if the adapter was ALSO fine-tuned
    # with the chat template (see colab_finetune.ipynb) — with an adapter
    # trained on the old raw-text format, expect inconsistent results until
    # you retrain.
    user_content = (
        "Write a pytest unit test for the following Python function. "
        "Cover the normal case and at least one edge case.\n\n"
        f"```python\n{function_src}\n```"
    )
    messages = [{"role": "user", "content": user_content}]
    encoded = tokenizer.apply_chat_template(
        messages, add_generation_prompt=True, return_tensors="pt", return_dict=True
    )
    input_ids = encoded["input_ids"]
    attention_mask = encoded.get("attention_mask")

    with torch.no_grad():
        out = model.generate(
            input_ids=input_ids,
            attention_mask=attention_mask,
            max_new_tokens=600,
            temperature=0.3,
            top_p=0.9,
            do_sample=True,
            repetition_penalty=1.3,
            no_repeat_ngram_size=4,
            pad_token_id=tokenizer.eos_token_id,
        )

    # Decode only the newly generated tokens, not the prompt, to avoid any
    # prompt-echoing weirdness.
    new_tokens = out[0][input_ids.shape[1]:]
    return tokenizer.decode(new_tokens, skip_special_tokens=True)


def _generate_with_ollama(function_src: str) -> str:
    import ollama
    prompt = PROMPT.format(function=function_src)
    response = ollama.chat(model=OLLAMA_MODEL, messages=[{"role": "user", "content": prompt}])
    return response["message"]["content"]


def generate_for_file(file_path: str, use_lora: bool = False) -> str:
    # NOTE: defaults to Ollama now. The LoRA adapter needs a properly-sized,
    # chat-template-formatted fine-tune (see colab_finetune.ipynb) before its
    # output is reliable — pass --lora explicitly once you've retrained it
    # and are happy with quality.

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

    result = generate_for_file(args.file_path, use_lora=args.lora)
    out_path = args.out or f"test_{os.path.basename(args.file_path)}"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(result)
    print(f"\nSaved generated tests -> {out_path}")

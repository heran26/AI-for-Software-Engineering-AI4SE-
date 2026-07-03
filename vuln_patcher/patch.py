"""
patch.py
For each vulnerability bandit finds, asks a FREE local LLM (served by Ollama,
running entirely on your own machine — no API keys, no cost) to propose a
secure fix. Ollama runs quantized models efficiently even on modest CPUs;
recommended free models: qwen2.5-coder:7b or codellama:7b-instruct
(use the :1.5b / :3b variants if your PC is weak).

Prereqs:
    1. Install Ollama: https://ollama.com/download
    2. ollama pull qwen2.5-coder:7b      (or a smaller variant, see README)

Usage:
    python patch.py /path/to/repo
"""
import argparse
import json
import ollama
from scan import run_bandit, get_function_context

MODEL_NAME = "qwen2.5-coder:7b"  # change to a smaller tag if your PC is weak

PROMPT_TEMPLATE = """You are a secure-coding assistant. Below is a Python code
snippet flagged by a static analyzer for a security issue.

Issue: {issue}
Severity: {severity}
Bandit rule: {test_id}

Code (with surrounding context):
```python
{code}
```

Rewrite ONLY the vulnerable lines to fix the issue while preserving behavior.
Respond with:
1. A one-sentence explanation of the fix.
2. The corrected code block (just the fixed snippet, in a ```python fence).
Do not add unrelated changes.
"""


def suggest_patch(finding: dict) -> str:
    context = get_function_context(finding["file"], finding["line"])
    prompt = PROMPT_TEMPLATE.format(
        issue=finding["issue"],
        severity=finding["severity"],
        test_id=finding["test_id"],
        code=context,
    )
    response = ollama.chat(
        model=MODEL_NAME,
        messages=[{"role": "user", "content": prompt}],
    )
    return response["message"]["content"]


def patch_repo(repo_path: str, out_json: str = "patch_suggestions.json"):
    findings = run_bandit(repo_path)
    results = []
    for finding in findings:
        print(f"Patching {finding['file']}:{finding['line']} ({finding['test_id']}) ...")
        suggestion = suggest_patch(finding)
        results.append({**finding, "suggested_patch": suggestion})

    with open(out_json, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved {len(results)} patch suggestions -> {out_json}")
    print("Review each suggestion manually before applying — this is a "
          "suggestion tool, not an auto-committer.")
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_path")
    parser.add_argument("--out", default="patch_suggestions.json")
    args = parser.parse_args()
    patch_repo(args.repo_path, args.out)

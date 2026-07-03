"""
build_dataset.py
Mines (source_function -> unit_test) pairs from repos that already have
pytest-style tests, to build a supervised fine-tuning dataset.

Heuristic: for a function `foo` defined in module `bar.py`, we look for a
test function whose name contains `foo` inside any `test_*.py` file, and
pair them up. This is weak/noisy supervision but works well in practice for
teaching a small model the *style* of your codebase's tests.

Usage:
    python build_dataset.py /path/to/repo -o data/test_pairs.jsonl
"""
import argparse
import ast
import json
import os


def _source_of(node: ast.AST, full_src: str) -> str:
    lines = full_src.splitlines()
    start = node.lineno - 1
    end = getattr(node, "end_lineno", start + 1)
    return "\n".join(lines[start:end])


def collect_functions(repo_path: str) -> dict:
    """name -> source, for every non-test function in the repo."""
    funcs = {}
    for root, _, files in os.walk(repo_path):
        if any(s in root for s in (".git", "venv", "__pycache__")):
            continue
        for fname in files:
            if fname.endswith(".py") and not fname.startswith("test_"):
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8", errors="ignore") as f:
                    src = f.read()
                try:
                    tree = ast.parse(src)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                        funcs[node.name] = _source_of(node, src)
    return funcs


def collect_tests(repo_path: str) -> list[tuple]:
    """Returns list of (target_func_name_guess, test_source)."""
    tests = []
    for root, _, files in os.walk(repo_path):
        if any(s in root for s in (".git", "venv", "__pycache__")):
            continue
        for fname in files:
            if fname.startswith("test_") and fname.endswith(".py"):
                fpath = os.path.join(root, fname)
                with open(fpath, encoding="utf-8", errors="ignore") as f:
                    src = f.read()
                try:
                    tree = ast.parse(src)
                except SyntaxError:
                    continue
                for node in ast.walk(tree):
                    if isinstance(node, ast.FunctionDef) and node.name.startswith("test_"):
                        guess = node.name[len("test_"):].split("_")[0]
                        tests.append((guess, _source_of(node, src)))
    return tests


def build_pairs(repo_path: str) -> list[dict]:
    funcs = collect_functions(repo_path)
    tests = collect_tests(repo_path)
    pairs = []
    for guess_name, test_src in tests:
        if guess_name in funcs:
            pairs.append({
                "function": funcs[guess_name],
                "test": test_src,
            })
    return pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repos", nargs="+")
    parser.add_argument("-o", "--out", default="data/test_pairs.jsonl")
    args = parser.parse_args()

    all_pairs = []
    for repo in args.repos:
        all_pairs.extend(build_pairs(repo))

    os.makedirs(os.path.dirname(args.out), exist_ok=True)
    with open(args.out, "w") as f:
        for p in all_pairs:
            f.write(json.dumps(p) + "\n")

    print(f"Mined {len(all_pairs)} (function, test) pairs -> {args.out}")
    if len(all_pairs) < 50:
        print("WARNING: very small dataset. Point this at a few larger "
              "well-tested repos (e.g. clone some popular pytest-using "
              "GitHub projects) to get more pairs, or rely more on the "
              "base model's own coding ability at inference time.")

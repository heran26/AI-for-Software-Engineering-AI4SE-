"""
features.py
Extracts per-function static-analysis metrics that we'll feed into an ML
classifier to predict whether a function is a "code smell".

All tools used here (radon, pylint) are free and run 100% locally/offline.
"""
import ast
import subprocess
import json
import tempfile
import os
from radon.complexity import cc_visit
from radon.metrics import mi_visit, h_visit
from radon.raw import analyze as raw_analyze


def _get_function_source(file_source: str, node: ast.FunctionDef) -> str:
    lines = file_source.splitlines()
    start = node.lineno - 1
    end = getattr(node, "end_lineno", start + 1)
    return "\n".join(lines[start:end])


def _pylint_score(file_path: str) -> float:
    """Run pylint on a single file and return its overall score (0-10)."""
    try:
        result = subprocess.run(
            ["pylint", "--score=y", "--disable=all", "--enable=C,R", file_path],
            capture_output=True, text=True, timeout=30
        )
        for line in result.stdout.splitlines():
            if "Your code has been rated at" in line:
                # e.g. "Your code has been rated at 7.50/10"
                return float(line.split("rated at")[1].split("/")[0].strip())
    except Exception:
        pass
    return 5.0  # neutral fallback


def extract_function_features(file_path: str) -> list[dict]:
    """
    Returns a list of dicts, one per top-level/nested function found in
    file_path, containing numeric features used for smell classification.
    """
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        source = f.read()

    try:
        tree = ast.parse(source)
    except SyntaxError:
        return []

    # Cyclomatic complexity per function (radon)
    try:
        cc_results = {block.name: block.complexity for block in cc_visit(source)}
    except Exception:
        cc_results = {}

    # Maintainability index for whole file (radon)
    try:
        mi_score = mi_visit(source, multi=True)
    except Exception:
        mi_score = 50.0

    # Raw metrics (LOC, comments etc.) for whole file
    try:
        raw = raw_analyze(source)
        loc_total, comment_ratio = raw.loc, (raw.comments / raw.loc if raw.loc else 0)
    except Exception:
        loc_total, comment_ratio = len(source.splitlines()), 0.0

    pylint_score = _pylint_score(file_path)

    features = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_src = _get_function_source(source, node)
            num_lines = func_src.count("\n") + 1
            num_args = len(node.args.args)
            num_nested_ifs = sum(1 for n in ast.walk(node) if isinstance(n, ast.If))
            num_loops = sum(1 for n in ast.walk(node) if isinstance(n, (ast.For, ast.While)))
            has_docstring = ast.get_docstring(node) is not None
            complexity = cc_results.get(node.name, 1)

            features.append({
                "file": file_path,
                "function_name": node.name,
                "start_line": node.lineno,
                "num_lines": num_lines,
                "num_args": num_args,
                "cyclomatic_complexity": complexity,
                "num_nested_ifs": num_nested_ifs,
                "num_loops": num_loops,
                "has_docstring": int(has_docstring),
                "maintainability_index": mi_score,
                "comment_ratio": round(comment_ratio, 3),
                "pylint_file_score": pylint_score,
                "source": func_src,
            })
    return features


def extract_repo_features(repo_path: str) -> list[dict]:
    """Walk a repo directory and extract function-level features for every .py file."""
    all_features = []
    for root, _, files in os.walk(repo_path):
        if any(skip in root for skip in (".git", "venv", "__pycache__", "node_modules")):
            continue
        for fname in files:
            if fname.endswith(".py"):
                fpath = os.path.join(root, fname)
                all_features.extend(extract_function_features(fpath))
    return all_features


if __name__ == "__main__":
    import sys
    feats = extract_repo_features(sys.argv[1] if len(sys.argv) > 1 else ".")
    print(json.dumps(feats[:3], indent=2))
    print(f"\nExtracted features for {len(feats)} functions.")

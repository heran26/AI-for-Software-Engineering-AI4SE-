"""
dataset_builder.py
Builds a CSV training set by scanning one or more Python repos and applying
well-known code-smell heuristics (Fowler/Lanza thresholds) as WEAK LABELS.

Why heuristic labels? Hand-labeling thousands of functions is expensive.
Using established thresholds (Long Method, Long Parameter List, High
Complexity, God Function) to bootstrap labels is a standard technique in
SE research and works well as a starting point. You can always relabel a
sample by hand later to improve accuracy (see README).

Usage:
    python dataset_builder.py /path/to/repo1 /path/to/repo2 -o data/dataset.csv
"""
import argparse
import pandas as pd
from features import extract_repo_features

# Thresholds based on common code-smell literature (Fowler, Lanza & Marinescu)
THRESHOLDS = {
    "num_lines": 40,           # Long Method
    "num_args": 5,             # Long Parameter List
    "cyclomatic_complexity": 10,  # High Complexity
    "num_nested_ifs": 4,       # Deep nesting
}


def heuristic_label(row: dict) -> int:
    """Return 1 (smelly) if function violates >=2 thresholds, else 0 (clean)."""
    violations = 0
    if row["num_lines"] > THRESHOLDS["num_lines"]:
        violations += 1
    if row["num_args"] > THRESHOLDS["num_args"]:
        violations += 1
    if row["cyclomatic_complexity"] > THRESHOLDS["cyclomatic_complexity"]:
        violations += 1
    if row["num_nested_ifs"] > THRESHOLDS["num_nested_ifs"]:
        violations += 1
    if row["maintainability_index"] < 20:
        violations += 1
    return int(violations >= 2)


def build_dataset(repo_paths: list[str]) -> pd.DataFrame:
    rows = []
    for repo in repo_paths:
        print(f"Scanning {repo} ...")
        rows.extend(extract_repo_features(repo))

    df = pd.DataFrame(rows)
    if df.empty:
        raise SystemExit("No functions found — check your repo paths.")
    df["label"] = df.apply(heuristic_label, axis=1)
    print(f"Total functions: {len(df)} | Smelly: {df['label'].sum()} "
          f"({df['label'].mean()*100:.1f}%)")
    return df


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repos", nargs="+", help="One or more local repo paths to scan")
    parser.add_argument("-o", "--out", default="data/dataset.csv")
    args = parser.parse_args()

    df = build_dataset(args.repos)
    df.to_csv(args.out, index=False)
    print(f"Saved dataset -> {args.out}")

"""
predict.py
Loads the model trained on Colab (smell_classifier.joblib) and scans a repo
locally (in VSCode / terminal), printing every function predicted to be a
code smell along with its probability score.

Usage:
    python predict.py /path/to/repo --model models/smell_classifier.joblib
"""
import argparse
import joblib
import pandas as pd
from features import extract_repo_features


def load_model(model_path: str):
    bundle = joblib.load(model_path)
    return bundle["model"], bundle["features"]


def scan_repo(repo_path: str, model_path: str, threshold: float = 0.6):
    clf, feature_cols = load_model(model_path)
    feats = extract_repo_features(repo_path)
    if not feats:
        print("No functions found.")
        return []

    df = pd.DataFrame(feats)
    X = df[feature_cols]
    probs = clf.predict_proba(X)[:, 1]
    df["smell_probability"] = probs

    smelly = df[df["smell_probability"] >= threshold].sort_values(
        "smell_probability", ascending=False
    )

    for _, row in smelly.iterrows():
        print(f"[{row['smell_probability']:.2f}] {row['file']}:{row['start_line']} "
              f"-> {row['function_name']}()  "
              f"(lines={row['num_lines']}, complexity={row['cyclomatic_complexity']}, "
              f"args={row['num_args']})")

    print(f"\n{len(smelly)}/{len(df)} functions flagged as smelly "
          f"(threshold={threshold}).")
    return smelly.to_dict("records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_path")
    parser.add_argument("--model", default="models/smell_classifier.joblib")
    parser.add_argument("--threshold", type=float, default=0.6)
    args = parser.parse_args()
    scan_repo(args.repo_path, args.model, args.threshold)

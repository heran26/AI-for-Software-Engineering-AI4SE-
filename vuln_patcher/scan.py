"""
scan.py
Runs `bandit` (free, offline, open-source security linter for Python) over a
repo and returns structured vulnerability findings: file, line, issue type,
severity, and the offending code snippet.
"""
import subprocess
import json
import os


def run_bandit(repo_path: str) -> list[dict]:
    try:
        result = subprocess.run(
            ["bandit", "-r", repo_path, "-f", "json"],
            capture_output=True, text=True, timeout=120
        )
        data = json.loads(result.stdout) if result.stdout else {"results": []}
    except FileNotFoundError:
        raise SystemExit("bandit not installed. Run: pip install bandit")
    except json.JSONDecodeError:
        data = {"results": []}

    findings = []
    for item in data.get("results", []):
        findings.append({
            "file": item["filename"],
            "line": item["line_number"],
            "issue": item["issue_text"],
            "severity": item["issue_severity"],
            "confidence": item["issue_confidence"],
            "test_id": item["test_id"],
            "code": item["code"],
        })
    return findings


def get_function_context(file_path: str, line_number: int, context_lines: int = 15) -> str:
    """Grab a chunk of surrounding source so the LLM has enough context to patch."""
    with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
        lines = f.readlines()
    start = max(0, line_number - context_lines)
    end = min(len(lines), line_number + context_lines)
    return "".join(lines[start:end])


if __name__ == "__main__":
    import sys
    findings = run_bandit(sys.argv[1] if len(sys.argv) > 1 else ".")
    for f in findings:
        print(f"[{f['severity']}] {f['file']}:{f['line']} ({f['test_id']}) - {f['issue']}")
    print(f"\n{len(findings)} findings.")

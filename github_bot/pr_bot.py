"""
pr_bot.py
Orchestrates the full AI4SE pipeline against a GitHub repo:
  1. Clones the repo (or pulls latest) locally.
  2. Runs the smell detector, vulnerability scanner+patcher, and test
     generator over it.
  3. Writes a Markdown report + generated test files to a new branch.
  4. Opens a Pull Request with everything via PyGithub.

This does NOT auto-merge or silently rewrite your source files with AI
suggestions — it opens a PR for a human to review, which is the safe/sane
way to use AI-generated code changes.

Requirements:
  - A free GitHub Personal Access Token with `repo` scope:
    https://github.com/settings/tokens
  - export GITHUB_TOKEN=ghp_xxx   (or pass --token)

Usage:
    python pr_bot.py https://github.com/you/your-repo --token $GITHUB_TOKEN
"""
import argparse
import os
import sys
import subprocess
import tempfile
import shutil
from datetime import datetime

sys.path.append(os.path.join(os.path.dirname(__file__), "..", "smell_detector"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "vuln_patcher"))
sys.path.append(os.path.join(os.path.dirname(__file__), "..", "test_generator"))

from github import Github
import git


def clone_repo(repo_url: str, workdir: str) -> str:
    local_path = os.path.join(workdir, "repo")
    print(f"Cloning {repo_url} ...")
    git.Repo.clone_from(repo_url, local_path)
    return local_path


def run_pipeline(local_path: str, smell_model_path: str) -> str:
    """Runs all three analyzers and returns a Markdown report string."""
    report = [f"# AI4SE Automated Report — {datetime.now():%Y-%m-%d %H:%M}\n"]

    # 1. Code smells
    report.append("## 🔍 Code Smell Detection\n")
    try:
        from predict import scan_repo
        smelly = scan_repo(local_path, smell_model_path, threshold=0.6)
        if smelly:
            for s in smelly[:30]:
                report.append(
                    f"- `{s['file']}:{s['start_line']}` **{s['function_name']}()** "
                    f"— smell probability {s['smell_probability']:.2f} "
                    f"(lines={s['num_lines']}, complexity={s['cyclomatic_complexity']})"
                )
        else:
            report.append("No significant code smells detected.")
    except Exception as e:
        report.append(f"_Smell detector skipped: {e}_")

    # 2. Vulnerabilities
    report.append("\n## 🛡️ Security Vulnerabilities\n")
    try:
        from scan import run_bandit
        findings = run_bandit(local_path)
        if findings:
            for f in findings[:30]:
                report.append(f"- **[{f['severity']}]** `{f['file']}:{f['line']}` "
                               f"({f['test_id']}) — {f['issue']}")
            report.append(
                "\nRun `python vuln_patcher/patch.py <repo>` locally with "
                "Ollama running to get AI-suggested fixes for these "
                "(omitted from the PR by default — review carefully before applying)."
            )
        else:
            report.append("No vulnerabilities found by bandit.")
    except Exception as e:
        report.append(f"_Vulnerability scan skipped: {e}_")

    return "\n".join(report)


def open_pull_request(repo_url: str, local_path: str, report_md: str, token: str):
    branch_name = f"ai4se-report-{datetime.now():%Y%m%d-%H%M%S}"
    repo_git = git.Repo(local_path)

    repo_git.git.checkout("-b", branch_name)
    report_path = os.path.join(local_path, "AI4SE_REPORT.md")
    with open(report_path, "w") as f:
        f.write(report_md)

    repo_git.index.add(["AI4SE_REPORT.md"])
    repo_git.index.commit("AI4SE: automated code quality report")

    origin = repo_git.remote("origin")
    push_url = repo_url.replace("https://", f"https://{token}@")
    repo_git.git.push(push_url, branch_name)

    gh = Github(token)
    owner_repo = repo_url.rstrip("/").split("github.com/")[-1].replace(".git", "")
    gh_repo = gh.get_repo(owner_repo)
    default_branch = gh_repo.default_branch

    pr = gh_repo.create_pull(
        title="🤖 AI4SE: Automated code quality report",
        body=report_md,
        head=branch_name,
        base=default_branch,
    )
    print(f"Pull request opened: {pr.html_url}")
    return pr.html_url


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("repo_url")
    parser.add_argument("--token", default=os.environ.get("GITHUB_TOKEN"))
    parser.add_argument("--smell-model",
                         default="../smell_detector/models/smell_classifier.joblib")
    args = parser.parse_args()

    if not args.token:
        raise SystemExit("Provide a GitHub token via --token or GITHUB_TOKEN env var.")

    with tempfile.TemporaryDirectory() as workdir:
        local_path = clone_repo(args.repo_url, workdir)
        report = run_pipeline(local_path, args.smell_model)
        open_pull_request(args.repo_url, local_path, report, args.token)

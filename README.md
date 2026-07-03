# AI4SE Toolkit — Code Smell Detector, Test Generator, Vulnerability Patcher

Three tools that merge AI with code quality, built entirely with free tools:

| Tool | Trained on | Runs on |
|---|---|---|
| Code Smell Detector | Google Colab (free CPU/GPU) | Your PC (VSCode) |
| Test Case Generator | Google Colab (free T4 GPU, LoRA) | Your PC (CPU is fine) |
| Vulnerability Patcher | No training needed (uses `bandit` + a local free LLM) | Your PC |
| GitHub PR Bot | — | Your PC, opens real PRs |

No paid APIs anywhere. LLM inference uses **Ollama** (free, runs locally).

---

## 0. One-time setup (on your PC, in VSCode terminal)

```bash
git clone <this-folder-or-your-repo>   # or just unzip the project
cd ai4se-toolkit
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Install **Ollama** (free, local LLM runtime — powers the vuln patcher and,
optionally, the test generator):
- Download: https://ollama.com/download
- Then pull a model. Pick based on your PC's RAM:
  ```bash
  ollama pull qwen2.5-coder:7b      # needs ~8GB RAM, best quality
  # OR if your PC is weak:
  ollama pull qwen2.5-coder:1.5b    # needs ~2GB RAM
  ```

---

## 1. Code Smell Detector

### Step 1 — Build a training dataset (locally, in VSCode)
Point it at any Python repo(s) you have locally (your own projects, or
`git clone` a few popular open-source Python repos to get more data):

```bash
cd smell_detector
python dataset_builder.py /path/to/repo1 /path/to/repo2 -o data/dataset.csv
```

This walks every `.py` file, extracts function-level metrics (length,
complexity, nesting, args, maintainability index, pylint score) and applies
well-known smell thresholds (Long Method, Long Parameter List, High
Complexity, Deep Nesting, Low Maintainability) as weak labels.

### Step 2 — Train the classifier (on Google Colab — free)
1. Go to https://colab.research.google.com, upload
   `smell_detector/train_colab.ipynb`.
2. Runtime → Change runtime type → (CPU is fine for this one; GPU not needed).
3. Run all cells. When prompted, upload the `dataset.csv` from Step 1.
4. The last cell downloads `smell_classifier.joblib` to your computer.

### Step 3 — Use it locally
```bash
mkdir -p smell_detector/models
mv ~/Downloads/smell_classifier.joblib smell_detector/models/
python predict.py /path/to/repo/to/check --model models/smell_classifier.joblib
```
Prints every function flagged as smelly with a probability score.

---

## 2. Automated Test Case Generator

### Step 1 — Mine a training set from repos with existing tests (locally)
```bash
cd test_generator
python build_dataset.py /path/to/well-tested-repo -o data/test_pairs.jsonl
```
Point this at any repo that already has `test_*.py` pytest files (your own,
or clone a well-tested open-source repo). More pairs = better fine-tune.
Aim for 200+ pairs if possible.

### Step 2 — Fine-tune on Google Colab (free T4 GPU)
1. Upload `test_generator/colab_finetune.ipynb` to Colab.
2. **Runtime → Change runtime type → T4 GPU** (this is Colab's free GPU tier).
3. Run all cells, upload `test_pairs.jsonl` when prompted.
4. This LoRA-fine-tunes `deepseek-ai/deepseek-coder-1.3b-instruct`
   (a small, fully open model) — only ~1-2% of parameters are trained, so it
   fits the free tier and finishes in ~15-30 min for a few hundred examples.
5. Last cell downloads `test_gen_lora_adapter.zip` (small, ~20-50MB).

### Step 3 — Use it locally
```bash
mkdir -p test_generator/models
unzip ~/Downloads/test_gen_lora_adapter.zip -d test_generator/models/
python generate_tests.py path/to/your_module.py
```
If you skip fine-tuning entirely, this script auto-falls-back to your local
Ollama model — still fully functional, just using the un-fine-tuned model's
general coding ability instead of your codebase's specific test style.

---

## 3. Security Vulnerability Patcher

No training needed — uses `bandit` (a mature, free, offline static analyzer)
to find issues, then a local Ollama model to draft fixes.

```bash
cd vuln_patcher
python scan.py /path/to/repo              # just list findings
python patch.py /path/to/repo             # findings + AI-suggested fixes
```
Output: `patch_suggestions.json` — a suggestion for each finding. **Always
review AI-suggested security patches by hand before applying them.**

---

## 4. GitHub PR Bot (ties it all together)

Opens a real Pull Request on a GitHub repo with a combined report.

1. Create a free GitHub Personal Access Token (classic, `repo` scope):
   https://github.com/settings/tokens
2. ```bash
   export GITHUB_TOKEN=ghp_your_token_here
   cd github_bot
   python pr_bot.py https://github.com/yourname/yourrepo --token $GITHUB_TOKEN
   ```
3. This clones the repo to a temp dir, runs the smell detector + vuln scan,
   pushes a new branch, and opens a PR with `AI4SE_REPORT.md` attached.

---

## Cost summary
- Colab: free tier (T4 GPU, ~12hr/day limit) — used only for training.
- Ollama: 100% free, runs on your own CPU.
- bandit/radon/pylint: free, open-source, offline.
- GitHub token: free.
- **Total cost: $0.**

## Realistic expectations
- The smell detector's labels are heuristic (rule-based), not hand-curated —
  it's a solid, defensible baseline for a course project; mention this
  explicitly as a "weak supervision" design choice if this is for a class.
- The 1.3B fine-tuned model won't match GPT-4-quality test generation, but it
  will visibly adapt to your codebase's test style after fine-tuning — good
  material for a before/after comparison in a report or demo.
- Bandit finds real, well-known vulnerability patterns (SQLi, hardcoded
  secrets, unsafe eval, etc.) — it doesn't require any ML at all, which is
  worth explaining if a professor asks "where's the AI" for that component
  (the AI is in the *patch suggestion*, not the detection).

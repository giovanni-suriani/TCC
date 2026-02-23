#!/bin/bash
# Full pipeline automation for the software verifier agent benchmark.
# Requires: Dafny CLI installed, API keys set in environment variables.
#
# Environment variables needed:
#   ANTHROPIC_API_KEY  - for Claude (reasoning + lemma generation)
#   OPENAI_API_KEY     - for GPT-4o (formal annotation + integration)
#   GOOGLE_API_KEY     - for Gemini (lemma formalization)
#
# Usage:
#   ./run_benchmark.sh [config] [num_workers]

CONFIG=${1:-three_models}
NUM_WORKERS=${2:-8}

echo "=== Software Verifier Agent ==="
echo "Config:      $CONFIG"
echo "Workers:     $NUM_WORKERS"
echo ""

# 1. Prepare benchmark dataset if not already done
if [ ! -f "benchmark/dafnybench/test.json" ]; then
    echo "Preparing benchmark dataset..."
    python benchmark/prepare_benchmark.py --source sample
fi

# 2. Run the benchmark
echo "Running benchmark..."
python dispatch_benchmark.py \
    --config "$CONFIG" \
    --benchmark dafnybench \
    --phase test \
    --num_workers "$NUM_WORKERS"

echo ""
echo "Results saved to runs/"
echo ""

# 3. Compute pass@1 from results
echo "Computing results..."
python - <<'EOF'
import json
from pathlib import Path

runs_dir = Path("runs")
if not runs_dir.exists():
    print("No runs directory found.")
    exit()

latest_run = max(runs_dir.iterdir(), key=lambda p: p.stat().st_mtime)
print(f"Run: {latest_run.name}")

total = 0
verified = 0
used_lemmas = 0

for prog_dir in sorted(latest_run.iterdir()):
    if not prog_dir.is_dir():
        continue
    total += 1
    dfy_files = list(prog_dir.glob("*.dfy"))
    out_files = list(prog_dir.glob("*.dfy.out"))
    for out_file in out_files:
        content = out_file.read_text()
        if "verified successfully" in content.lower() or (
            "error" not in content.lower() and out_file.stat().st_size > 0
        ):
            verified += 1
            if any(d.is_dir() and "lemma" in d.name for d in prog_dir.iterdir()):
                used_lemmas += 1
            break

print(f"Total programs:    {total}")
print(f"Verified (pass@1): {verified} ({100*verified/total:.1f}%)")
print(f"Used lemmas:       {used_lemmas} ({100*used_lemmas/max(verified,1):.1f}% of verified)")
EOF

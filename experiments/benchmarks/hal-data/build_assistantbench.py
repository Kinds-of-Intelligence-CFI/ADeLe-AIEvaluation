"""Goal-visible judge input for AssistantBench validation (HAL's AssistantBench set; HF AssistantBench/AssistantBench,
Apache-2.0, file assistant_bench_v1.0_dev.jsonl, fetched 2026-12-03).

Same rule as the other agentic sets (docs/judge-input.md): part 1 is the question the agent gets, verbatim; part 2 is a
goal statement in our words from the AssistantBench paper and HAL's scorer (browsergym question_scorer). The gold
answer, gold URLs and explanation are never shown.

Reads  data/raw/assistantbench/assistant_bench_v1.0_dev.jsonl
Writes data/instances-goal/instances_assistantbench.parquet and registers it in that folder's INSTANCES.tsv

Run: python experiments/benchmarks/hal-data/build_assistantbench.py
"""

import hashlib
import importlib.util
import json
from pathlib import Path

import pandas as pd

from adele.instances import register

BENCH = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("goal_visible", BENCH / "goal-visible/build.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)

SLUG = "assistantbench"
RAW = gv.ROOT / "data/raw/assistantbench/assistant_bench_v1.0_dev.jsonl"
SHA256 = "c1abd710b99d6f810e2ce95cb6c43f31828dacd778c9e4d9dd4ddad2eaee6ac4"

SETTING = ("The agent is a web agent: it browses the open, live web (search, open pages, read them) and then gives a "
           "final answer. It gets the question in part 1 and nothing else, and works alone until it answers.")
GOAL = ("Give the correct final answer. Questions are realistic and time-consuming: the answer is usually not on any "
        "single page and must be found and combined from several websites. The answer is compared automatically with "
        "a gold answer: numbers score by how close they are, text by word overlap, lists item by item. A task counts as "
        "solved only if the answer matches the gold answer.")


def main() -> None:
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == SHA256, "raw file changed"
    rows = []
    for line in RAW.read_text().splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        text = gv.goal_task(SLUG, r["task"], GOAL, SETTING)
        assert r["task"] in text and r["answer"] not in text.replace(r["task"], ""), r["id"]
        rows.append({"benchmark": SLUG, "instance_id": r["id"], "prompt": text})
    assert len(rows) == 33, len(rows)
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

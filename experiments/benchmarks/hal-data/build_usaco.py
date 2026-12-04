"""Goal-visible judge input for USACO (HAL's usaco set: usaco_subset307_dict.json, 307 problems from the USACO benchmark of
Shi et al. 2024, princeton-nlp/USACO data.zip from the README's Google Drive link, fetched 2026-12-04).

Same rule as the other agentic sets (docs/judge-input.md): part 1 is the problem statement the agent gets, verbatim
(`description`, which includes the sample input and output); the setting names the time and memory limits; part 2 is a
goal statement in our words from the USACO paper and HAL's judge. Never shown: the solutions (`solution`,
`solution_python3`, `solution_english`, HAL's ground-truth keys), test data and contest level.

Reads  data/raw/usaco/usaco_subset307_dict.json (extracted from data/raw/usaco/data.zip)
Writes data/instances-goal/instances_usaco.parquet and registers it in that folder's INSTANCES.tsv
Run: python experiments/benchmarks/hal-data/build_usaco.py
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

SLUG = "usaco"
RAW = gv.ROOT / "data/raw/usaco/usaco_subset307_dict.json"
SHA256 = "8e3c82d7b82fa0ebd8ff3f735c35412e44a74287e55af4afb863cd823d0a7a4e"

SETTING = ("The agent solves a competitive-programming problem (USA Computing Olympiad): it writes one Python 3 program "
           "that reads the input and prints the output, using no outside libraries. It gets the problem statement in "
           "part 1 and may reason, plan and test before submitting. Limits: {time} s of run time and {memory} MB of "
           "memory per test.")
GOAL = ("Submit one Python 3 program that solves the problem. It is run on the problem's hidden test cases (typically "
        "10 to 20, including large inputs near the limits); every test's output must match exactly, within the time and "
        "memory limits. The problem counts as solved only if all tests pass.")


def main() -> None:
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == SHA256, "raw file changed"
    problems = json.loads(RAW.read_text())
    assert len(problems) == 307, len(problems)
    rows = []
    for pid, p in problems.items():
        original = p["description"].strip()
        text = gv.goal_task(SLUG, original, GOAL, SETTING.format(time=p["runtime_limit"], memory=p["memory_limit"]))
        for key in ("solution", "solution_python3", "solution_english"):  # no solution text leaks
            lines = [ln.strip() for ln in (p.get(key) or "").split("\n") if len(ln.strip()) > 40]
            assert not any(ln in text for ln in lines), (pid, key)
        assert max(map(len, text.split("\n"))) <= 2000, pid
        rows.append({"benchmark": SLUG, "instance_id": pid, "prompt": text})
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

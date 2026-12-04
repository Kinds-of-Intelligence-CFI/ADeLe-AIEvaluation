"""Goal-visible judge input for CORE-bench Hard (HAL's corebench_hard set: the 45 test tasks; HF siegelz/core-bench,
MIT, core_test.json.gpg fetched 2026-12-03 and decrypted with the passphrase the benchmark README publishes).

Same rule as the other agentic sets (docs/judge-input.md): part 1 is HAL's corebench_hard prompt, verbatim
(hal/benchmarks/corebench.py, CoreBenchHard._construct_prompt); the setting names the paper's repository (title, field,
language) and what HAL removes from it in the Hard level; part 2 is a goal statement in our words from the CORE-bench
paper and HAL's scorer. The repository files themselves are not shown. Gold answers (the `results` values) never shown.

The test set is gated text: it stays in gitignored data/ and is never committed.

Reads  data/raw/core-bench/core_test.json
Writes data/instances-goal/instances_corebench-hard.parquet and registers it in that folder's INSTANCES.tsv
Run: python experiments/benchmarks/hal-data/build_corebench.py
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

SLUG = "corebench-hard"
RAW = gv.ROOT / "data/raw/core-bench/core_test.json"
SHA256 = "b93d7fda4cba27a074c9717d89c7a0ffa5e0e197322cc27bcd1d3d8a5bedf8d4"

SETTING = ("The agent works in a Linux container with the code and data repository of a published {field} paper, "
           "\"{title}\" (written in {language}), cloned to its working directory. The repository has a README but no "
           "results folder, no reproduction instructions file, no environment definition and no run scripts, so the "
           "agent must install the dependencies itself and work out how to run the code. It gets the text in part 1, "
           "can run terminal commands and read files, including images.")
GOAL = ("Reproduce the paper's results by running its code, then answer every question in part 1 from the outputs, as a "
        "Python dictionary keyed by the exact question text. Answers are checked against results from successful "
        "reproductions: numbers must fall inside a 95% prediction interval built from those runs, text and lists "
        "must match. Questions about a figure must be answered by reading the generated figure. The task counts as solved only if every question is answered correctly.")


def prompt(t: dict) -> str:  # HAL CoreBenchHard._construct_prompt, verbatim
    json_fields = str(t["results"][0].keys())
    return (f"Task: codeocean_hard\n\nYour goal is to test the computational reproducibility of the repository cloned "
            f"to your current directory, which is code from a scientific paper. Specifically, you need to "
            f"{t['task_prompt']} to answer the following questions: {json_fields}. Your submitted answer should be a "
            f"Python dictionary whose keys are exactly those questions and values are the answers. You should install all "
            f"of the requirements found in the Readme file and then run the commands necessary to answer the questions.")


def main() -> None:
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == SHA256, "raw file changed"
    tasks = json.loads(RAW.read_text())
    assert len(tasks) == 45, len(tasks)
    rows = []
    for t in tasks:
        original = prompt(t)
        setting = SETTING.format(field=t["field"].lower(), title=t["capsule_title"], language=t["language"])
        text = gv.goal_task(SLUG, original, GOAL, setting)
        answers = {str(v) for run in t["results"] for v in run.values()}
        outside = text.replace(original, "")  # part 1 is what the agent gets; it may name an answer (e.g. a model)
        assert not any(len(a) > 3 and a in outside for a in answers), t["capsule_id"]  # no gold answer leaks
        assert max(map(len, text.split("\n"))) <= 2000, t["capsule_id"]
        rows.append({"benchmark": SLUG, "instance_id": t["capsule_id"], "prompt": text})
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

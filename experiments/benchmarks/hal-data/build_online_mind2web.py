"""Goal-visible judge input for Online Mind2Web (HAL's online_mind2web set: 300 tasks on 136 live websites; HF
osunlp/Online-Mind2Web, CC-BY-4.0, gated "auto"; fetched 2026-12-04 after Pablo accepted the terms).

Version: revision 44d0dce62fd3 (2025-04-16), the file in force from April to 3 November 2025, which covers HAL's runs
(models up to GPT-5, August 2025). Later revisions replace 60 of the 300 tasks, so the current file would not join with
HAL's per-task results.

Same rule as the other agentic sets (docs/judge-input.md): part 1 is the task the agent gets, verbatim
(`confirmed_task`); the setting names the start website; part 2 is a goal statement in our words from the Online-Mind2Web
paper (Xue et al. 2025). HAL ran two browser scaffolds (SeeAct, Browser-Use) outside its harness; the setting describes
what both share. Not shown: the difficulty level and the human reference length (number of steps).

Reads  data/raw/online-mind2web/rev-44d0dce/Online_Mind2Web.json
Writes data/instances-goal/instances_online-mind2web.parquet and registers it in that folder's INSTANCES.tsv
Run: python experiments/benchmarks/hal-data/build_online_mind2web.py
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

SLUG = "online-mind2web"
RAW = gv.ROOT / "data/raw/online-mind2web/rev-44d0dce/Online_Mind2Web.json"
SHA256 = "e4bb090a72d8d57d300f358df906ffc0f6838750bc9e8112354e7a81a3c29c07"

SETTING = ("The agent is a web agent that operates a real browser on the live website {website}, where it starts. It "
           "sees the page (screenshots and page content) and acts step by step: click, type, select, scroll, go back. "
           "It gets the task in part 1 and nothing else, and works alone until it decides the task is done.")
GOAL = ("Carry out the task on the live website: reach the page or state the task asks for, or find the information it "
        "asks for. Success is judged from the agent's actions and screenshots: every requirement in the task (for "
        "example item, location, dates, quantities, filters and sort order) must be met, and none may be skipped or "
        "wrongly assumed. The task counts as solved only if all requirements are met.")


def main() -> None:
    assert hashlib.sha256(RAW.read_bytes()).hexdigest() == SHA256, "raw file changed"
    tasks = json.loads(RAW.read_text())
    assert len(tasks) == 300, len(tasks)
    rows = []
    for t in tasks:
        text = gv.goal_task(SLUG, t["confirmed_task"].strip(), GOAL, SETTING.format(website=t["website"]))
        assert max(map(len, text.split("\n"))) <= 2000, t["task_id"]
        rows.append({"benchmark": SLUG, "instance_id": t["task_id"], "prompt": text})
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

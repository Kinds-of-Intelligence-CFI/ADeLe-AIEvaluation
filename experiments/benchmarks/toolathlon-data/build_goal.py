"""Goal-visible judge input for Toolathlon-Verified (108 tasks; hkust-nlp/Toolathlon, MIT).

Same rule as the coding and terminal sets (docs/judge-input.md, experiments/benchmarks/goal-visible/build.py): part 1 is
what the agent is given, verbatim (the task's agent system prompt, then docs/task.md as the user message); part 2 is a
goal statement in our words from the public README. No evaluation scripts, no ground truth, no initial workspace files.
The workspace placeholder in the system prompt becomes `/workspace`. docs/user_system_prompt.md is unused: Toolathlon
runs single-turn (those files say the LLM-simulated user is not supported).

Reads  data/raw/toolathlon-texts/repo (sparse checkout of docs/*.md and task_config.json, commit COMMIT)
Writes data/instances-goal/instances_toolathlon-verified.parquet and registers it in that folder's INSTANCES.tsv

Run: python experiments/benchmarks/toolathlon-data/build_goal.py
"""

import importlib.util
import json
import subprocess
from pathlib import Path

import pandas as pd

from adele.instances import register

BENCH = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("goal_visible", BENCH / "goal-visible/build.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)

SLUG = "toolathlon-verified"
REPO = gv.ROOT / "data/raw/toolathlon-texts/repo"
COMMIT = "0a14f4ef43e77f9611ad95bcd88dc5df6fc15c34"  # main, 2026-12-03
PLACEHOLDER = "!!<<<<||||workspace_dir||||>>>>!!"

SETTING = ("The agent works with real software through tools, in one session of at most 90 minutes. Its tools for this "
           "task: {tools}. The workspace folder and the connected services already hold data prepared for this task; "
           "you do not see that data. The agent gets part 1 as its only input and works alone until it stops.")
GOAL = ("Do what the user's request asks. When the agent stops, a script written for this task checks the final state "
        "of the workspace files and the connected services (for example files written, records created or changed, "
        "messages sent) against the expected result. The task is solved only if every check passes; there is no "
        "partial credit.")


def given(system: str, task: str) -> str:
    return f"[System prompt]\n{system.replace(PLACEHOLDER, '/workspace').strip()}\n\n[User message]\n{task.strip()}"


def main() -> None:
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert head == COMMIT, f"checkout at {head}, expected {COMMIT}"
    rows = []
    for d in sorted((REPO / "tasks/finalpool").iterdir()):
        cfg = json.loads((d / "task_config.json").read_text())
        tools = ", ".join(f"`{t}`" for t in cfg["needed_mcp_servers"] + cfg["needed_local_tools"])
        original = given((d / "docs/agent_system_prompt.md").read_text(), (d / "docs/task.md").read_text())
        text = gv.goal_task(SLUG, original, GOAL, SETTING.format(tools=tools))
        assert original in text and GOAL in text, d.name
        assert max(map(len, text.split("\n"))) <= 2000, f"{d.name}: a line over 2,000 chars"
        rows.append({"benchmark": SLUG, "instance_id": d.name, "prompt": text})
    assert len(rows) == 108, len(rows)
    gv.OUT.mkdir(exist_ok=True)
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

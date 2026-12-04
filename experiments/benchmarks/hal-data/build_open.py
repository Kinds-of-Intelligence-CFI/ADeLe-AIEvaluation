"""Goal-visible judge input for two open HAL sets: SciCode (test, 65 problems) and ScienceAgentBench (102 tasks).

Same rule as the other agentic sets (docs/judge-input.md): part 1 is what the agent is given, part 2 a goal statement in
our words from each benchmark's paper and HAL's scorer. Never shown: SciCode test cases and general tests;
ScienceAgentBench gold program and evaluation script names.

- SciCode (HF SciCode1/SciCode, problems_test.jsonl, Apache-2.0): main description, I/O spec, dependencies, then every
  step's description, function header and return line. Background text left out (the standard setting; HAL's
  `scicode_easy` variant adds it).
- ScienceAgentBench (HF osunlp/ScienceAgentBench, ScienceAgentBench.csv, CC-BY-4.0): instruction, domain knowledge,
  dataset folder tree and preview, output file. Preview lines over 2,000 chars are cut (the Read tool cuts them anyway).

Writes data/instances-goal/instances_{scicode,scienceagentbench}.parquet and registers them in INSTANCES.tsv.
Run: python experiments/benchmarks/hal-data/build_open.py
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

RAW = gv.ROOT / "data/raw"
SHA = {"scicode/problems_test.jsonl": "38797fef78f434720be6d053b4f3a86839d6f8ea5fb9115450677cd3a6edf81d",
       "scienceagentbench/ScienceAgentBench.csv": "7f490f17f721a9c7e9415d3608a1a37d1a5315a26862cf556e3096ac4062face"}
MAX_LINE = 2000

SETTING = {
    "scicode": "The agent writes Python code for a scientific computing problem split into steps. It gets the text in "
               "part 1 and may run code; it does not see the test cases.",
    "scienceagentbench": "The agent works in a container with the task's dataset files and Python. It gets the text in "
                         "part 1, writes one program and may run it; it does not see the evaluation script.",
}
GOAL = {
    "scicode": "Write a correct Python function for every step, in order (later steps may call earlier ones). Hidden "
               "numerical test cases check each step's function. The problem counts as solved only if every step "
               "passes its tests.",
    "scienceagentbench": "Write one self-contained Python program that does what the instruction asks and saves its "
                         "result to the named output file. The program is run; the task counts as solved only if it "
                         "runs without error and its output passes the task's own evaluation (for example a metric "
                         "threshold or a comparison with the reference output).",
}


def cut(text: str) -> str:
    return "\n".join(line if len(line) <= MAX_LINE else line[:MAX_LINE - 20] + " [line cut]" for line in text.split("\n"))


def scicode(r: dict) -> str:
    parts = [r["problem_description_main"].strip(), "", "Input/output:", r["problem_io"].strip(), "",
             "Dependencies (use only these):", r["required_dependencies"].strip()]
    for s in r["sub_steps"]:
        parts += ["", f"### Step {s['step_number']}", s["step_description_prompt"].strip(), "",
                  "Function header:", s["function_header"].rstrip(), "", "Return line:", (s["return_line"] or "(none given)").rstrip()]
    return "\n".join(parts)


def sab(r: pd.Series) -> str:
    return "\n".join([r.task_inst.strip(), "", "Domain knowledge:", r.domain_knowledge.strip(), "",
                      "Dataset folder:", r.dataset_folder_tree.strip(), "", "Dataset preview:",
                      cut(r.dataset_preview.strip()), "", f"Output file: {r.output_fname}"])


def write(slug: str, items: list) -> None:
    rows = []
    for iid, original in items:
        text = gv.goal_task(slug, original, GOAL[slug], SETTING[slug])
        assert max(map(len, text.split("\n"))) <= MAX_LINE, f"{slug}/{iid}: a line over 2,000 chars"
        rows.append({"benchmark": slug, "instance_id": str(iid), "prompt": text})
    path = gv.OUT / f"instances_{slug}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, slug)
    print(f"{slug}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


def main() -> None:
    for rel, sha in SHA.items():
        assert hashlib.sha256((RAW / rel).read_bytes()).hexdigest() == sha, f"{rel} changed"
    sc = [json.loads(line) for line in (RAW / "scicode/problems_test.jsonl").read_text().splitlines() if line.strip()]
    assert len(sc) == 65
    for r in sc:  # no test text may leak into the input
        assert all(t not in scicode(r) for s in r["sub_steps"] for t in s["test_cases"] if len(t) > 40), r["problem_id"]
    write("scicode", [(r["problem_id"], scicode(r)) for r in sc])
    sa = pd.read_csv(RAW / "scienceagentbench/ScienceAgentBench.csv", dtype=str).fillna("(none)")
    assert len(sa) == 102
    write("scienceagentbench", [(r.instance_id, sab(r)) for r in sa.itertuples()])


if __name__ == "__main__":
    main()

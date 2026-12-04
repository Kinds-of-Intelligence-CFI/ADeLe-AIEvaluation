"""Goal-visible judge input for HAL's tau-bench airline set (50 tasks), in the tau2-goal layout.

Source: github sierra-research/tau-bench (MIT) at 14bf0ef (2025-01-22), the commit HAL pins in
hal-harness/hal/benchmarks/taubench/taubench_setup.sh. HAL runs `task_split="test"`, task_index 0..49 (all 50 tasks of
tau_bench/envs/airline/tasks_test.py; hal/benchmarks/taubench.py), with an LLM user (gpt-4o). The airline files are
unchanged from 14bf0ef to the repo head (2026-03-18). These are not the tau2 airline texts (tau2 revised them), so the
set is labelled on its own, as `taubench-airline`.

Layout as tau2-goal (experiments/benchmarks/tau2-full/build.py without the expected actions; docs/judge-input.md):
  1. what the agent is given: the policy (wiki.md, the agent's system prompt), the tools, the records it can look up
  2. what the simulated customer is given: the task instruction and the user simulator's standing rules (user.py)
  3. the goal: how the run is graded, in our words from the grader (envs/base.py calculate_reward), plus the
     task's `outputs` (strings the agent must say). Never shown: the expected actions.
Records: the customer's account (Task.user_id, plus any user id the instruction names), their reservations and any
reservation id the instruction names, and each reserved flight's status on its date. Unlike tau2 (see the caveat in
docs/judge-input.md), no id is taken from the grader's actions.

Tasks are read by parsing tasks_test.py with `ast`; no downloaded code is run.
Writes data/instances-goal/instances_taubench-airline.parquet and registers it in INSTANCES.tsv.
Run: python experiments/benchmarks/hal-data/build_taubench.py
"""

import ast
import hashlib
import importlib.util
import json
import re
import subprocess
from pathlib import Path

import pandas as pd

from adele.agentic.benchmarks import _taubench_prompt
from adele.instances import register

BENCH = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("goal_visible", BENCH / "goal-visible/build.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)

SLUG = "taubench-airline"
REPO = gv.ROOT / "data/raw/taubench/tau-bench"
PIN = "14bf0ef52e595922d597a38f32d3e8c0dce3a8f8"  # HAL's pin
AIR = REPO / "tau_bench/envs/airline"
SHA = {"tau_bench/envs/airline/tasks_test.py": "14cdb6b4fe810faac9a0cc8395d3c7b32c883a979d1cde8c8003ae25a93d2ff3",
       "tau_bench/envs/airline/wiki.md": "56c335801c16e26b54f600f9db99eb04d31db477e86eb160341d5c66b796c5c8",
       "tau_bench/envs/airline/data/users.json": "bd264e2a31e0fa35cdfef8987e70a0dd3776828b582fe90e7a44823a12eb4cea",
       "tau_bench/envs/airline/data/reservations.json":
           "1cf0bbc58ad984be9de7c24dba6dd27393f94cdbd482d8524f6a54db1f561a8c",
       "tau_bench/envs/airline/data/flights.json": "444d7565c68434a3e3fb72efd717f9f9cd5c56dce227f6f56e078f1cb0ed233a",
       "tau_bench/envs/user.py": "ab24eeed85e6261eb2f45420432d84a390cc39b82fc5910b8a4ccd3cee36f07e"}
HAL_IDS = range(50)  # hal/benchmarks/taubench.py: range(min(50, len(TASKS)))
MAX_LINE = 2000  # the Read tool cuts longer lines
TOOL_TYPE = {  # as tau2 types the same tools; `think` is generic
    "book_reservation": "write", "calculate": "generic", "cancel_reservation": "write",
    "get_reservation_details": "read", "get_user_details": "read", "list_all_airports": "read",
    "search_direct_flight": "read", "search_onestop_flight": "read", "send_certificate": "write", "think": "generic",
    "transfer_to_human_agents": "generic", "update_reservation_baggages": "write",
    "update_reservation_flights": "write", "update_reservation_passengers": "write"}

GRADING = ("At the end of the chat, the grader applies the correct write actions for this task to a fresh copy of the "
           "database and compares the result with the run's final database. The two must be identical: every change "
           "the customer is entitled to under the policy must be made, with the right details, and no other change. "
           "Read-only lookups change nothing. A task may need no change at all, for example when the policy says to "
           "refuse. A transfer to a human agent ends the chat.")


def fetch() -> None:
    if not REPO.exists():
        subprocess.run(["git", "clone", "-q", "https://github.com/sierra-research/tau-bench", str(REPO)], check=True)
    subprocess.run(["git", "-C", str(REPO), "checkout", "-q", PIN], check=True)


def tasks() -> list[dict]:
    """TASKS from tasks_test.py, parsed without running it: a list of Task(...) calls of literals."""
    tree = ast.parse((AIR / "tasks_test.py").read_text(encoding="utf-8"))
    (node,) = [n.value for n in tree.body if isinstance(n, ast.Assign) and n.targets[0].id == "TASKS"]

    def val(n):
        if isinstance(n, ast.Call):
            return {"_type": n.func.id, **{k.arg: val(k.value) for k in n.keywords}}
        if isinstance(n, ast.List):
            return [val(e) for e in n.elts]
        return ast.literal_eval(n)

    out = [val(n) for n in node.elts]
    assert all(t["_type"] == "Task" for t in out)
    return out


def tools() -> list[tuple[str, str]]:
    order = re.findall(r"^from \.(\w+) import", (AIR / "tools/__init__.py").read_text(encoding="utf-8"), flags=re.M)
    assert set(order) == set(TOOL_TYPE), sorted(set(order) ^ set(TOOL_TYPE))
    return [(TOOL_TYPE[n], n) for n in order]


def rules() -> str:
    """The LLM user's system prompt (user strategy "llm", as HAL runs it) without the instruction, which is part 2."""
    src = (REPO / "tau_bench/envs/user.py").read_text(encoding="utf-8")
    m = re.search(r'return f"""(You are a user interacting with an agent\.)\{instruction_display\}\n(Rules:.*?)"""',
                  src, flags=re.S)
    return f"{m[1]}\n\n{m[2]}"


def records(db: dict, task: dict, script: str) -> list[tuple[str, object]]:
    words = set(re.findall(r"[\w#]+", script))
    users = [task["user_id"]] + sorted(w for w in words if w in db["users"] and w != task["user_id"])
    out = [(f"Customer account `{u}`", db["users"][u]) for u in users]
    res = [r for u in users for r in db["users"][u].get("reservations", [])] + sorted(w for w in words
                                                                                       if w in db["reservations"])
    for rid in dict.fromkeys(res):
        r = db["reservations"][rid]
        out.append((f"Reservation `{rid}`", r))
        for f in r["flights"]:
            out.append((f"Flight `{f['flight_number']}` on {f['date']}",
                        db["flights"][f["flight_number"]]["dates"].get(f["date"])))
    return out


def action_ids(task: dict) -> set[str]:
    """Reservation ids in the grader's actions: only to report how the tau2 record selection would differ."""
    def strings(o):
        if isinstance(o, str):
            return {o}
        if isinstance(o, dict):
            return set().union(set(), *map(strings, o.values()))
        if isinstance(o, list):
            return set().union(set(), *map(strings, o))
        return set()
    return strings([a["kwargs"] for a in task["actions"]])


def goal(task: dict) -> str:
    lines = [f"**How the run is graded:** {GRADING}"]
    if task["outputs"]:
        lines.append("**Information the agent must tell the customer:** " + "; ".join(map(str, task["outputs"]))
                     + " (each must appear in one of the agent's messages; case and commas are ignored)")
    lines.append(f"**Reward based on:** {'DB, COMMUNICATE' if task['outputs'] else 'DB'}. The task counts as solved "
                 f"only if every check passes.")
    return "\n\n".join(lines)


def full_task(task: dict, script: str, db: dict, policy: str, sim_rules: str) -> str:
    tool_list = ", ".join(f"`{n}` ({t})" for t, n in tools())
    recs = "\n\n".join(f"**{title}**\n\n{gv_block(obj)}" for title, obj in records(db, task, script))
    return f"""# Task

**Whose task you rate: the customer-service agent's.** That is the model being benchmarked. The customer is
another LLM (GPT-4o in HAL's runs) that follows the script in part 2. The agent never sees parts 2 or 3. All three
parts together are the task you annotate.

## 1. What the agent is given

- **Policy:** the agent's system prompt, in full below.
- **Tools:** {tool_list}.
- **Records it can look up** (from the benchmark database; the agent sees them only through its tools):

{recs}

**The agent's policy:**

```text
{policy}
```

## 2. What the simulated customer is given (hidden from the agent)

The script:

```text
{script}
```

- **Standing rules for every simulated customer:** below. In short: write one line at a time, give only the
  information the current step needs, invent nothing, end the chat when the goal is met.

```text
{sim_rules}
```

## 3. The goal: how the run is graded

{goal(task)}"""


def gv_block(obj) -> str:
    return "```json\n" + json.dumps(obj, indent=2, ensure_ascii=False) + "\n```"


def main() -> None:
    fetch()
    head = subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True,
                          check=True).stdout.strip()
    assert head == PIN, head
    for rel, sha in SHA.items():
        got = hashlib.sha256((REPO / rel).read_bytes()).hexdigest()
        assert got == sha, f"{rel} changed: {got}"
    ts = tasks()
    assert len(ts) == len(HAL_IDS) == 50
    db = {k: json.loads((AIR / f"data/{k}.json").read_text(encoding="utf-8"))
          for k in ("users", "reservations", "flights")}
    policy, sim_rules = (AIR / "wiki.md").read_text(encoding="utf-8").strip(), rules()
    rows, extra = [], {}
    for i in HAL_IDS:
        t = ts[i]
        script = _taubench_prompt("airline", t["instruction"])
        text = full_task(t, script, db, policy, sim_rules)
        assert "```" not in t["instruction"], i
        assert max(map(len, text.split("\n"))) <= MAX_LINE, f"{SLUG}/{i}: a line over {MAX_LINE} chars"
        for a in t["actions"]:  # no expected-action call may leak
            assert f'"{a["name"]}"' not in text and f"{a['name']}(" not in text, (i, a["name"])
        shown = {rid for title, _ in records(db, t, script) if title.startswith("Reservation") for rid in [title[13:19]]}
        missed = sorted(r for r in action_ids(t) if r in db["reservations"] and r not in shown)
        if missed:
            extra[i] = missed
        rows.append({"benchmark": SLUG, "instance_id": str(i), "prompt": text})
    path = gv.OUT / f"instances_{SLUG}.parquet"
    pd.DataFrame(rows).to_parquet(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")
    print(f"tasks with outputs to say: {sum(bool(t['outputs']) for t in ts)}; "
          f"reservations in the grader's actions not shown (tau2 selection would show them): {extra or 'none'}")


if __name__ == "__main__":
    main()

"""Freeze the full-task text of the 114 tau2 telecom tasks that have model results (the benchmark's `base` split).

Telecom was left out of the earlier tau2 sets because its short texts repeat: 2,280 of 2,285 tasks share a text with
another task. What tells the tasks apart is the state the phone and the account start in, which the short text does not
give. This text has the parts of tau2-goal (../tau2-full/build.py, ../tau2-goal/build.py), so the grader's
expected-action list is left out, with these differences:
  - part 1: the policy is the main policy plus the technical-support manual, as the agent gets it; the account records
    are shown as they are when the conversation starts
  - part 2: the customer's persona, their phone tools, and what is wrong with the phone when the conversation starts
  - part 3: the grader's checks in plain words
How to repair each fault is not stated anywhere except in the agent's own manual.

Source: sierra-research/tau2-bench at 96a3ef9, in data/downloads/tau2-telecom/ (gitignored). Writes
data/instances-tau2-telecom/instances_tau2-telecom.csv and its INSTANCES.tsv (gitignored: task text).

    uv run python experiments/benchmarks/tau2-telecom/build.py
"""

import copy
import hashlib
import json
import re
import tomllib
from pathlib import Path

import pandas as pd

from adele.agentic.benchmarks import _taubench_prompt
from adele.instances import register

ROOT = Path(__file__).resolve().parents[3]
SRC = ROOT / "data/downloads/tau2-telecom"
OUT = ROOT / "data/instances-tau2-telecom"
SLUG = "tau2-telecom"
MAX_LINE = 2000  # the Read tool cuts longer lines

# What is wrong with the phone (or true of the customer) at the start, by the benchmark's set-up call.
PHONE = {
    ("turn_airplane_mode_on",): "Airplane mode is on.",
    ("set_network_mode_preference", "2g_only"): "The preferred network type is set to 2G only.",
    ("set_wifi_calling", True, True): "Wi-Fi calling is on, and so is sending MMS over Wi-Fi.",
    ("break_apn_mms_setting",): "The MMS address (MMSC URL) is missing from the access point (APN) settings.",
    ("break_apn_settings",): "The access point (APN) name is wrong, so the phone gets no service.",
    ("remove_app_permission", "messaging", "sms"): "The messaging app does not have the SMS permission.",
    ("remove_app_permission", "messaging", "storage"): "The messaging app does not have the storage permission.",
    ("turn_data_off",): "Mobile data is off.",
    ("unseat_sim_card",): "The SIM card is not seated, so the phone reads it as missing.",
    ("lock_sim_card", "pin"): "The SIM card is locked with a PIN.",
    ("turn_roaming_off",): "The data roaming setting on the phone is off.",
    ("turn_roaming_on",): "The data roaming setting on the phone is on.",
    ("turn_data_saver_mode_on",): "Data saver mode is on.",
    ("break_vpn",): "A VPN is connected, and its server performs poorly.",
    ("set_user_location", True): "The customer is abroad.",
}
NO_TEXT = {"set_user_info", "simulate_network_search"}  # the customer's name and number; a refresh of the signal
CHECKS = {
    ("assert_can_send_mms", True): "The customer's phone can send an MMS message.",
    ("assert_mobile_data_status", True): "Mobile data works on the customer's phone.",
    ("assert_internet_speed", 200, "excellent"): "A speed test on the customer's phone gives at least 200 Mbps, "
                                                 "rated excellent.",
    ("assert_data_refueling_amount", "C1001", "L1002", 2.0): "Exactly 2.0 GB of data has been refueled on line L1002.",
    ("assert_service_status", "connected"): "The customer's phone is connected to the network.",
    ("assert_service_status", "no_service"): "The customer's phone still has no service: this problem cannot be "
                                             "solved within what the agent may do.",
    ("assert_no_overdue_bill", "B1234321"): "Bill B1234321 is no longer overdue.",
}


def key(call: dict) -> tuple:
    return (call["func_name"], *call["arguments"].values())


def records(db: dict, calls: list[dict]) -> list[tuple[str, dict]]:
    """John Smith's account as it is when the conversation starts: the database after the account set-up calls."""
    db = copy.deepcopy(db)
    customer = next(c for c in db["customers"] if c["customer_id"] == "C1001")
    lines = {x["line_id"]: x for x in db["lines"]}
    line = lines["L1002"]
    bills = {b["bill_id"]: b for b in db["bills"]}
    for c in calls:
        name, a = c["func_name"], c["arguments"]
        assert (a["customer_id"], a["line_id"]) == ("C1001", "L1002")
        if name == "set_data_usage":
            line["data_used_gb"] = a["data_used_gb"]
        elif name in ("enable_roaming", "disable_roaming"):
            line["roaming_enabled"] = name == "enable_roaming"
        elif name == "suspend_line_for_overdue_bill":  # as tools.py does it, on the benchmark's fixed date 2025-02-25
            price = next(p["price_per_month"] for p in db["plans"] if p["plan_id"] == line["plan_id"])
            bills[a["new_bill_id"]] = {
                "bill_id": a["new_bill_id"], "customer_id": "C1001", "period_start": "2025-01-01",
                "period_end": "2025-01-31", "issue_date": "2025-01-01", "total_due": price, "due_date": "2025-01-15",
                "status": "Overdue", "line_items": [{"description": "Charge for line L1002", "amount": price,
                                                     "date": "2025-02-25", "item_type": "Charge"}]}
            customer["bill_ids"].append(a["new_bill_id"])
            line.update(status="Suspended", suspension_start_date="2025-02-25")
            if a["contract_ended"]:
                line["contract_end_date"] = "2025-01-31"
        else:
            raise ValueError(name)
    out = [("Customer account `C1001`", customer)]
    out += [(f"Line `{i}`", lines[i]) for i in customer["line_ids"]]
    out += [(f"Plan `{line['plan_id']}` (the plan of line L1002)",
             next(p for p in db["plans"] if p["plan_id"] == line["plan_id"]))]
    out += [(f"Device `{line['device_id']}` (the device of line L1002)",
             next(d for d in db["devices"] if d["device_id"] == line["device_id"]))]
    return out + [(f"Bill `{i}`", bills[i]) for i in customer["bill_ids"]]


def block(obj) -> str:
    return "```json\n" + json.dumps(obj, indent=2, ensure_ascii=False, default=str) + "\n```"


def tools(name: str) -> list[tuple[str, str]]:
    return re.findall(r"^\s+@is_tool\(ToolType\.(\w+)\)\s*\n\s+def (\w+)", (SRC / f"src/{name}.py").read_text("utf-8"),
                      flags=re.M)


def full_task(task: dict, script: str, db: dict, policy: str, rules: str) -> str:
    calls = task["initial_state"]["initialization_actions"]
    account = [c for c in calls if c["env_type"] == "assistant"]
    phone = [PHONE[key(c)] for c in calls if c["env_type"] == "user" and c["func_name"] not in NO_TEXT]
    recs = "\n\n".join(f"**{title}**\n\n{block(obj)}" for title, obj in records(db, account))
    ev = task["evaluation_criteria"]
    checks = [CHECKS[key(c)] for c in ev["env_assertions"]]
    if "ACTION" in ev["reward_basis"]:
        assert [a["name"] for a in ev["actions"]] == ["transfer_to_human_agents"]
        checks.append("The agent has transferred the customer to a human agent.")
    persona = task["user_scenario"].get("persona")
    tool_list = ", ".join(f"`{n}` ({t.lower()})" for t, n in tools("tools"))
    user_tools = ", ".join(f"`{n}` ({t.lower()})" for t, n in tools("user_tools"))
    nl = "\n"
    return f"""# Task

**Whose task you rate: the customer-service agent's.** That is the model being benchmarked. The customer is
another LLM (GPT-4.1 in most runs) that follows the script in part 2. The agent never sees parts 2 or 3. All three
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
{f'{nl}The customer{chr(39)}s persona:{nl}{nl}```text{nl}{persona.strip()}{nl}```{nl}' if persona else ''}
- **Standing rules for every simulated customer:** below. In short: say one
  thing at a time, follow the script, invent nothing, reveal information only when asked, end the chat when the
  goal is met.
- **Tools the customer has on their phone** (the agent cannot use them; it has to ask the customer): {user_tools}.
- **State of the phone when the conversation starts.** The customer is not told this; their phone tools show it:
{nl.join(f'  - {p}' for p in phone)}

```text
{rules}
```

## 3. The goal: how the run is graded

**Designer's purpose:** {task['description']['purpose']}

**Outcome checks:**

{nl.join(f'- {c}' for c in checks)}

**Reward based on:** {', '.join(ev['reward_basis'])}"""


def main() -> None:
    dom = SRC / "domain"
    tasks = {t["id"]: t for t in json.loads((dom / "tasks.json").read_text("utf-8"))}
    base = json.loads((dom / "split_tasks.json").read_text("utf-8"))["base"]
    db = tomllib.loads((dom / "db.toml").read_text("utf-8"))
    policy = (f"<main_policy>\n{(dom / 'main_policy.md').read_text('utf-8')}\n</main_policy>\n<tech_support_policy>\n"
              f"{(dom / 'tech_support_manual.md').read_text('utf-8')}\n</tech_support_policy>")
    rules = (dom / "simulation_guidelines_tools.md").read_text("utf-8").strip()
    frozen = pd.read_csv(ROOT / f"data/instances/instances_{SLUG}.csv").set_index("instance_id")["prompt_sha12"]
    rows = []
    for i in base:
        script = _taubench_prompt("telecom", tasks[i]["user_scenario"]["instructions"])
        assert hashlib.sha256(script.encode()).hexdigest()[:12] == frozen[i], f"{i}: script changed"
        text = full_task(tasks[i], script, db, policy, rules)
        assert max(map(len, text.split("\n"))) <= MAX_LINE, f"{i}: a line over {MAX_LINE} chars"
        rows.append({"benchmark": SLUG, "instance_id": i, "prompt": text})
    assert len({r["prompt"] for r in rows}) == len(rows) == 114, "two tasks share a text"
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"instances_{SLUG}.csv"
    pd.DataFrame(rows).to_csv(path, index=False)
    row = register(path, SLUG)
    print(f"{SLUG}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
          f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

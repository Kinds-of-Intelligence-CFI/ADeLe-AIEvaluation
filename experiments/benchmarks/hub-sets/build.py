"""Goal-visible judge input for five sets with public per-task results (Pablo, 2026-12-22): CoworkerBench, LHTB 2.0,
Enterprise-Bench 2.0, SWE-Marathon v1.0 and BackOfficeBench.

Rule: docs/judge-input.md. Part 1 is what the agent is given, verbatim; part 2 is the goal in prose. No tests, no
solutions. Per set:
  coworker-bench     All 100 tasks share one instruction.md; the task itself is in the simulated office. So part 1 is the
                     instruction plus what the seat can read at the start (handbook, mail, chats, calendar, files), and
                     part 2 adds the hidden setting (each colleague's script, the day's scheduled events) and each check's
                     "must" sentence. Left out: the checks' why/how/expect/accepts/rejects, the README's right
                     path, solution/. Files (but the handbook) and events are cut at FILE_CHARS.
  lhtb-2.0           instruction field of data/tasks-2.0.jsonl (the 2.0 definition; 5 tasks differ from tasks/).
  enterprise-bench-2.0  instruction.md without its canary comment. The grader's criteria hold the answers: not shown.
  swe-marathon-v1.0  the site's v1.0 instructions, the version its published trials ran.
  backofficebench    instruction.md plus the document counts and the topics graded each day (companies.jsonl).

Reads data/downloads/{coworker-bench,lhtb,enterprise-bench,swe-marathon,backoffice-bench}; writes
data/instances-hub/instances_<slug>.parquet (gitignored) and registers them. Run from the repo root:
  uv run --no-sync --with openpyxl python experiments/benchmarks/hub-sets/build.py
"""

import importlib.util
import json
import mailbox
import re
import textwrap
from datetime import datetime, timedelta
from email.header import decode_header, make_header
from pathlib import Path

import openpyxl
import pandas as pd

from adele.instances import register

BENCH = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("goal_visible", BENCH / "goal-visible/build.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)
DL, OUT = gv.ROOT / "data/downloads", gv.ROOT / "data/instances-hub"
FILE_CHARS = 3000
TEXT = {".md", ".csv", ".txt", ".json", ".tf", ".eml", ".R", ".log", ".diff", ".sql", ".ics", ".yaml", ".yml"}

SETTING = {
    "coworker-bench": "The agent holds a job in a simulated office for one working day. It works through mail, chat, "
                      "calendar and file tools, and its colleagues are played by other AI models that follow scripts.",
    "lhtb-2.0": "The agent works in a terminal inside a container prepared for this task, with a budget of three hours. "
                "It gets the instruction in part 1 and can run any command. Every 30 minutes it is told only whether "
                "its work passes yet.",
    "enterprise-bench-2.0": "The agent answers one question from an employee of a simulated company. It can search the "
                            "company's systems through tools: engineering issues and wiki, customer records (CRM), "
                            "files, support tickets, mail and calendar. They hold several hundred thousand records, "
                            "most of them irrelevant to the question; you do not see that data.",
    "swe-marathon-v1.0": "The agent works alone on a long software task in a container prepared for it. It gets the "
                         "instruction in part 1 and can read, edit and run anything in the container.",
    "backofficebench": "The agent does {days} working days of office work at one simulated company, in one session. "
                       "Over the run it receives {documents} documents ({types}); you do not see them. Part 1 is its "
                       "briefing with the first day's task; the later days' tasks arrive one by one. "
                       "After each day it is told which graded items it got right.",
}
GOAL = {
    "coworker-bench": "Handle the day's work as a good professional in this role would. When the agent signs off, a "
                      "grader checks what it did (mail, chats, files, calendar). The task is solved "
                      "only if every point below holds. The agent does not see these points: it has to work out for "
                      "itself what the day requires.",
    "lhtb-2.0": "Do what the instruction asks, as fully as possible. An automated verifier the agent cannot see scores "
                "the final state of the container from 0 to 1, with partial credit; 1 is full credit.",
    "enterprise-bench-2.0": "Give a correct and complete answer to the question, based on the company's records. The "
                            "answer is compared with a list of facts and conclusions it must contain. The task is "
                            "solved only if every required one is right.",
    "swe-marathon-v1.0": "Deliver what the instruction asks for. When the agent stops, automated checks it cannot see "
                         "inspect and run the result. The task is solved only if every check passes.",
    "backofficebench": "At the end of each day, the state of the company's records is compared with the correct state. "
                       "A day passes only if every item graded that day is right and no other record was changed. The "
                       "score is the share of days passed. Items graded each day:",
}


def wrap(text: str) -> str:
    """Break lines over 1,900 chars (the judge's Read tool cuts lines at 2,000)."""
    return "\n".join("\n".join(textwrap.wrap(x, 1900, break_on_hyphens=False)) if len(x) > 1900 else x
                     for x in text.split("\n"))


def cut(text: str, n: int = FILE_CHARS) -> str:
    return text if len(text) <= n else f"{text[:n]}\n[... cut here; the agent can read all {len(text):,} characters]"


def mails(path: Path) -> str:
    out = []
    for m in mailbox.mbox(path):
        head = "\n".join(f"{h}: {make_header(decode_header(m[h]))}" for h in ("From", "To", "Cc", "Date", "Subject") if m[h])
        parts = [p for p in m.walk() if not p.is_multipart()]
        body = "\n".join(p.get_payload(decode=True).decode("utf-8", "replace").strip() for p in parts
                         if p.get_content_type() == "text/plain" and not p.get_filename())
        files = [p.get_filename() for p in parts if p.get_filename()]
        out.append(f"{head}\n\n{body}" + (f"\n\n[Attachments: {', '.join(files)}]" if files else ""))
    return "\n\n---\n\n".join(out)


def chats(root: Path) -> str:
    out = []
    for d in sorted(p for p in root.iterdir() if p.is_dir()):
        info = json.loads((d / "group_info.json").read_text()) if (d / "group_info.json").exists() else {}
        if not (d / "messages.json").exists():
            continue
        names = ", ".join(x.get("name", "") for x in info.get("members", []))
        lines = [f"[{m.get('created_date', '')}] {m['creator'].get('name', '')}: {m.get('text', '')}"
                 for m in json.loads((d / "messages.json").read_text())["messages"]]
        out.append(f"Chat \"{info.get('name') or 'direct message'}\" ({names})\n" + "\n".join(lines))
    return "\n\n".join(out)


def calendar(paths: list) -> str:
    """One line per event: start, end, title, place, people, notes."""
    out = []
    for path in paths:
        for ev in re.findall(r"BEGIN:VEVENT(.*?)END:VEVENT", re.sub(r"\r?\n[ \t]", "", path.read_text()), re.S):
            get = lambda k: next(iter(re.findall(rf"^{k}[^:\n]*:(.*)$", ev, re.M)), "").strip()  # noqa: E731
            who = ", ".join(re.findall(r'^ATTENDEE[^\n]*?CN="?([^";:\n]+)', ev, re.M))
            note = get("DESCRIPTION").replace("\\n", " ").replace("\\,", ",")
            out.append(" | ".join(x for x in (f"{get('DTSTART')} to {get('DTEND')}", get("SUMMARY").replace("\\,", ","),
                                              get("LOCATION"), who, note) if x))
    return "\n".join(out)


def file_text(path: Path) -> str:
    if path.suffix == ".xlsx":
        wb = openpyxl.load_workbook(path, read_only=True)
        return cut("\n".join(f"Sheet {s.title}\n" + "\n".join(",".join("" if v is None else str(v) for v in r)
                                                             for r in s.iter_rows(values_only=True)) for s in wb))
    return cut(path.read_text(encoding="utf-8", errors="replace")) if path.suffix in TEXT else "[image, not shown]"


def event(e: dict, a: dict, start: str) -> str:
    """One scheduled event: when, who, and the colleague's directive or the simulator's tool call."""
    after = e["trigger"].get("after_seconds")
    when = "When a condition is met" if after is None else (
        datetime.fromisoformat(start) + timedelta(seconds=after + (a.get("delay_seconds") or 0))).strftime("%a %d %b %H:%M")
    who = re.sub("_vca$", "", a["actor_id"])
    what = a["directive"] if a["type"] == "invoke_agent" else f"{a['tool_name']} " + json.dumps(a["arguments"], ensure_ascii=False)
    return f"**{when}, {who}.** " + cut(what.replace("\\n", "\n"))


def coworker() -> list:
    rows, n_checks = [], 0
    for d in sorted((DL / "coworker-bench/tasks").iterdir()):
        seed, cw = d / "environment/world/seed", json.loads((d / "environment/world/coworkers.json").read_text())
        checks = json.loads((d / "tests/checks.json").read_text())["checks"]
        book = seed / "files/seat/handbook.md"
        files = sorted(p for p in (seed / "files").rglob("*") if p.is_file() and p != book and p.name != ".gitkeep")
        given = [(d / "instruction.md").read_text().strip(), "=== /filesystem/seat/handbook.md ===\n" + book.read_text().strip(),
                 "=== Mailbox at the start of the day ===\n" + mails(seed / "mail/inbox.mbox")]
        if (seed / "chat/Groups").exists():
            given.append("=== Chats at the start of the day ===\n" + chats(seed / "chat/Groups"))
        if (seed / "calendar").exists():
            given.append("=== Calendar ===\n" + calendar(sorted((seed / "calendar").glob("*.ics"))))
        given += [f"=== File /filesystem/{p.relative_to(seed / 'files')} ===\n{file_text(p).strip()}" for p in files]
        people = [f"**{re.sub('_vca$', '', a)}.** {v['persona'].strip()}\n\n{v['instructions'].strip()}"
                  for a, v in cw["agents"].items()]
        sent = [event(e, a, cw["clock"]["start_time"]) for e in cw["events"] for a in e["actions"]]
        n_checks += len(checks)
        goal = "\n\n".join([GOAL["coworker-bench"],
                            "### What must be true at the end\n\n" + "\n".join(f"- {c['spec']['must'].strip()}" for c in checks),
                            "### How the colleagues behave (the agent does not see this)\n\n" + "\n\n".join(people)]
                           + (["### What happens during the day (the agent does not see this in advance)\n\n" + "\n\n".join(sent)] if sent else []))
        rows.append((d.name, "\n\n".join(given), goal, SETTING["coworker-bench"]))
    assert n_checks == 566, n_checks  # the count in the benchmark's README
    return rows


def simple(slug: str, texts: dict) -> list:
    return [(i, t.strip(), GOAL[slug], SETTING[slug]) for i, t in sorted(texts.items())]


def backoffice() -> list:
    rows = []
    for c in map(json.loads, (DL / "backoffice-bench/companies.jsonl").read_text().splitlines()):
        types = ", ".join(f"{n} {k}" for k, n in c["document_types"].items())
        days = "\n".join(f"- Day {i}: " + "; ".join(t) for i, t in enumerate(c["graded_by_day"], 1))
        rows.append((c["company_id"], (DL / "backoffice-bench" / c["task_path"] / "instruction.md").read_text().strip(),
                     f"{GOAL['backofficebench']}\n\n{days}",
                     SETTING["backofficebench"].format(days=c["days"], documents=c["documents"], types=types)))
    return rows


def main() -> None:
    lhtb = map(json.loads, (DL / "lhtb/data/tasks-2.0.jsonl").read_text().splitlines())
    eb = {p.parent.name: re.sub(r"<!--.*?-->", "", p.read_text(), flags=re.S)
          for p in (DL / "enterprise-bench/repo/tasks").glob("*/instruction.md")}
    sm = {p.name.removesuffix("-instruction.txt"): p.read_text()
          for p in (DL / "swe-marathon/site/repo/src").glob("*-instruction.txt")}
    sets = {"coworker-bench": (coworker(), 100),
            "lhtb-2.0": (simple("lhtb-2.0", {t["task_id"].split("/")[-1]: t["instruction"] for t in lhtb}), 77),
            "enterprise-bench-2.0": (simple("enterprise-bench-2.0", eb), 42),
            "swe-marathon-v1.0": (simple("swe-marathon-v1.0", sm), 20),
            "backofficebench": (backoffice(), 20)}
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "INSTANCES.tsv").unlink(missing_ok=True)  # this folder is built only here
    for slug, (rows, n) in sets.items():
        assert len(rows) == n, (slug, len(rows))
        out = [{"benchmark": slug, "instance_id": i, "prompt": gv.goal_task(slug, wrap(g), wrap(goal), s)} for i, g, goal, s in rows]
        assert all(max(map(len, r["prompt"].split("\n"))) <= 2000 for r in out), slug
        path = OUT / f"instances_{slug}.parquet"
        pd.DataFrame(out).to_parquet(path, index=False)
        row = register(path, slug)
        print(f"{slug}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, max {row['max_prompt_chars']}")


if __name__ == "__main__":
    main()

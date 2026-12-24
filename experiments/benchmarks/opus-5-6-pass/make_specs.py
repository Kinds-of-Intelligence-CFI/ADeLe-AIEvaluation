"""Specs for the Opus 5.6 low pass over tasks that Opus 5.5 low already labelled (Pablo, 2026-12-22).

Agentic sets with per-task results come first. Each batch keeps the 5.5 runs' instance folder and judge agent, all 25
rubrics, and leaves out the 280 tasks that o56-a and o56-b (opus-5-6-bridge) already labelled with 5.6. verify() then
checks that every pinned prompt is byte-identical (sha256) to the prompt Opus 5.5 answered.

Run from the repo root: .venv/bin/python experiments/benchmarks/opus-5-6-pass/make_specs.py [verify]"""

import sys
import tomllib
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
MASS = HERE.parent / "mass-annotation"
CHUNKED = "adele-judge-v2-low-chunked"
BATCHES = {  # name: (instances dir, judge agent, benchmarks)
    "o56p-code": ("data/instances-goal", "adele-judge-v2-low", ["terminal-bench-4.0.0", "terminal-bench-science-0.1",
                  "terminal-bench-2.1", "deepswe-v1.1", "frontierswe-v2"]),
    "o56p-tau2": ("data/instances-tau2-goal", "adele-judge-v2-low", ["tau2-airline", "tau2-retail", "tau2-banking_knowledge"]),
    "o56p-swe": ("data/instances-goal", "adele-judge-v2-low", ["swe-bench-verified"]),
    "o56p-program": ("data/instances-goal", "adele-judge-v2-low", ["programbench"]),
    # Next: the other sets with per-task results. "-long" batches hold the tasks 5.5 read with the chunked judge.
    "o56p-tau2-long": ("data/instances-tau2-goal", CHUNKED, ["tau2-airline", "tau2-retail", "tau2-banking_knowledge"]),
    "o56p-program-long": ("data/instances-goal", CHUNKED, ["programbench"]),
    "o56p-science": ("data/instances-goal", "adele-judge-v2-low", ["scienceagentbench", "taubench-airline"]),
    "o56p-ptb": ("data/instances-posttrainbench", "adele-judge-v2-low", ["posttrainbench"]),
    "o56p-gdpx": ("data/instances-gdpx", "adele-judge-v2-low", ["gdpx-public"]),
    "o56p-social": ("data/instances", "adele-judge-v2-low", ["gamearena", "eqbench4", "cooperbench"]),
    "o56p-arc": ("data/instances-arc-wrapped", "adele-judge-v2-low", ["arc-agi-2"]),
    "o56p-static": ("data/instances", "adele-judge-v2-low", ["gpqa-diamond", "arxivmath", "brokenarxiv"]),
    # Last: sets without usable per-task results (gaia-image-3 needs the image judge and is not here).
    "o56p-rest": ("data/instances-goal", "adele-judge-v2-low", ["gaia", "gaia2", "toolathlon-verified", "scicode",
                  "corebench-hard", "assistantbench"]),
    "o56p-river": ("data/instances", "adele-judge-v2-low", ["rivercross-search"]),
    "o56p-usaco": ("data/instances-goal", "adele-judge-v2-low", ["usaco"]),
    "o56p-mind2web": ("data/instances-goal", "adele-judge-v2-low", ["online-mind2web"]),
    "o56p-omni": ("data/instances-aa-omniscience", "adele-judge-v2-low", ["aa-omniscience-v1.1"]),
    "o56p-colbench": ("data/instances-goal", "adele-judge-v2-low", ["colbench-backend"]),
}


def cells55() -> pd.DataFrame:
    rows = []
    for path in sorted(MASS.glob("runs/*/cells.csv")):
        spec = MASS / f"specs/{path.parent.name}.toml"
        if not spec.exists():
            continue
        t = tomllib.loads(spec.read_text())
        j = t["judge"]
        if (t["prompt"].get("builder"), j["model"], j.get("effort")) != ("v1-layout-noreason", "claude-opus-5-5", "low"):
            continue
        c = pd.read_csv(path, dtype=str)
        c["dir"], c["agent"] = t["tasks"].get("instances_dir", "data/instances"), j.get("relay", {}).get("judge_agent", "api")
        rows.append(c)
    return pd.concat(rows)


def main() -> None:
    cells = cells55()
    chunked = set(map(tuple, cells[cells["agent"].str.endswith("chunked")][["benchmark", "instance_id"]].values))
    done = set(map(tuple, pd.concat([pd.read_csv(HERE.parent / f"opus-5-6-bridge/subset_{h}.csv", dtype=str)
                                     for h in "ab"])[["benchmark", "instance_id"]].values))
    base = (MASS / "specs/hub-np.toml").read_text()
    base = base[base.index("[rubrics]"):].replace('"claude-opus-5-5"', '"claude-opus-5-6"')
    for name, (folder, agent, benches) in BATCHES.items():
        if (MASS / f"runs/{name}").exists():
            continue  # already pinned: leave its spec and task list alone
        c = cells[cells["benchmark"].isin(benches) & (cells["dir"] == folder)]
        n = c.groupby(["benchmark", "instance_id"])["rubric_ref"].nunique()
        tasks = [k for k in n[n == 25].index if k not in done and (k in chunked) == (agent == CHUNKED)]
        tasks.sort(key=lambda k: benches.index(k[0]))
        pd.DataFrame(tasks, columns=["benchmark", "instance_id"]).to_csv(HERE / f"{name}.csv", index=False)
        judge = base
        if agent == CHUNKED:
            judge = (base.replace('"judge-dispatcher-v2-low"', '"judge-dispatcher-v2-low-chunked"')
                     .replace('"adele-judge-v2-low"', f'"{CHUNKED}"').rstrip() + "\nchunk_lines = 200\n")
        (MASS / f"specs/{name}.toml").write_text(
            f'# {name}: Opus 5.6 low on tasks Opus 5.5 low already labelled, same prompts and judge agent (opus-5-6-pass).\n'
            f'name = "{name}"\n\n[tasks]\nbenchmarks = {str(benches).replace(chr(39), chr(34))}\n'
            f'subset = "experiments/benchmarks/opus-5-6-pass/{name}.csv"\ninstances_dir = "{folder}"\n\n{judge}')
        print(name, len(tasks), "tasks,", 25 * len(tasks), "labels; fewer than 25 rubrics:", int((n < 25).sum()),
              "| chunked tasks in these sets:", sum(k in chunked for k in n.index))


def verify() -> None:
    old = cells55().groupby(["benchmark", "instance_id", "rubric_ref"])["prompt_sha256"].agg(set)
    for name in BATCHES:
        path = MASS / f"runs/{name}/cells.csv"
        if path.exists():
            c = pd.read_csv(path, dtype=str)
            same = sum(r.prompt_sha256 in old[(r.benchmark, r.instance_id, r.rubric_ref)] for r in c.itertuples())
            print(name, f"{same} of {len(c)} prompts identical to the ones Opus 5.5 answered")


if __name__ == "__main__":
    verify() if sys.argv[1:] == ["verify"] else main()

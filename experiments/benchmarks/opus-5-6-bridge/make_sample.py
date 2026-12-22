"""opus-5-6-bridge (README.md): draw the sample, merge its frozen inputs into one folder, write the two specs."""

import json
import shutil
import tomllib
from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[2]
MASS = HERE.parent / "mass-annotation"
OUT = REPO / "data/instances-o56"
SEED = 20261222
KEYS = ["benchmark", "instance_id"]


def production() -> pd.DataFrame:
    """Valid Opus 5.5 subagent labels with the production prompt, with each run's input folder."""
    frames = []
    for d in sorted((MASS / "runs").iterdir()):
        if not (d / "labels.csv").exists():
            continue
        judge = json.loads((d / "manifest.json").read_text())["frozen"]["judge"]
        if judge["backend"] != "subagent" or judge["model"] != "claude-opus-5-5" or judge["effort"] != "low":
            continue
        if judge["relay"]["judge_agent"] != "adele-judge-v2-low":
            continue
        lab = pd.read_csv(d / "labels.csv", dtype={"instance_id": str}, low_memory=False)
        lab = lab[(lab["prompt_builder"] == "v1-layout-noreason") & lab["valid"].astype(bool) & lab["level"].notna()]
        spec = tomllib.loads((MASS / "specs" / f"{d.name}.toml").read_text()) if len(lab) else {}
        frames.append(lab.assign(dir=spec.get("tasks", {}).get("instances_dir", "data/instances")))
    return pd.concat(frames).drop_duplicates(KEYS + ["rubric_ref"])


def main() -> None:
    lab = production()
    refs = sorted(lab["rubric_ref"].unique())
    full = lab.groupby(KEYS).agg(n=("rubric_ref", "nunique")).reset_index()
    full = full[full["n"] == len(refs)]
    sample = []
    for k, (b, g) in enumerate(sorted(full.groupby("benchmark"))):
        ids = g["instance_id"].sort_values().sample(n=10, random_state=SEED + k).tolist()
        sample += [(b, i, "a" if j < 5 else "b") for j, i in enumerate(ids)]
    sample = pd.DataFrame(sample, columns=KEYS + ["half"])
    sample.to_csv(HERE / "sample.csv", index=False)
    ref = lab.merge(sample, on=KEYS)
    ref[KEYS + ["half", "rubric_ref", "cell_id", "run", "prompt_sha256", "level"]].to_csv(
        HERE / "reference_opus55.csv", index=False)
    OUT.mkdir(exist_ok=True)
    rows = []
    for b in sorted(sample["benchmark"].unique()):
        # The folder most of the labels came from; the prompt hashes are checked after pinning.
        src = REPO / ref.loc[ref["benchmark"] == b, "dir"].mode()[0]
        row = pd.read_csv(src / "INSTANCES.tsv", sep="\t").query("benchmark == @b")
        shutil.copy2(src / row["file"].iloc[0], OUT)
        rows.append(row)
    pd.concat(rows).to_csv(OUT / "INSTANCES.tsv", sep="\t", index=False)
    benches = ", ".join(f'"{b}"' for b in sorted(sample["benchmark"].unique()))
    for half, g in sample.groupby("half"):
        sub = HERE / f"subset_{half}.csv"
        g[KEYS].to_csv(sub, index=False)
        (MASS / "specs" / f"o56-{half}.toml").write_text(
            f"# opus-5-6-bridge (experiments/benchmarks/opus-5-6-bridge), half {half}: Opus 5.6 low on cells Opus 5.5 low\n"
            f"# already labelled, same prompts and agents (Pablo, 2026-12-22).\n"
            f'name = "o56-{half}"\n\n[tasks]\nbenchmarks = [{benches}]\nsubset = "{sub.relative_to(REPO)}"\n'
            f'instances_dir = "data/instances-o56"\n\n[rubrics]\nrefs = [{", ".join(json.dumps(r) for r in refs)}]\n\n'
            f'[prompt]\nbuilder = "v1-layout-noreason"\n\n[judge]\nbackend = "subagent"\nmodel = "claude-opus-5-6"\n'
            f'effort = "low"\nrepeats = 1\nretry = {{ fallback_writer = 1, unparsed = 1 }}\n\n[judge.relay]\n'
            f'dispatcher = "judge-dispatcher-v2-low"\njudge_agent = "adele-judge-v2-low"\nmodel_alias = "opus"\n'
            f"batch_size = 100\n")
    print(len(refs), "rubrics;", sample["benchmark"].nunique(), "sets;", len(sample), "tasks;", len(ref), "reference cells")


if __name__ == "__main__":
    main()

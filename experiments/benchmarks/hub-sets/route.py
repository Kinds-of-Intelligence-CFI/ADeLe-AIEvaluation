"""Split the hub-sets tasks between the single-read and chunked-read runs: a task is long when any of its judge prompts
exceeds 50,000 chars or 1,500 lines (docs/judge-input.md). Writes subset.csv, subset_long.csv and prompt_sizes.csv.

Run from the repo root after build.py: .venv/bin/python experiments/benchmarks/hub-sets/route.py"""

import tempfile
from pathlib import Path

import pandas as pd

from adele.mass.pin import plan_cells
from adele.mass.spec import load_spec

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SPEC = HERE.parent / "mass-annotation/specs/hub-np.toml"

tasks = pd.concat([pd.read_parquet(p, columns=["benchmark", "instance_id"])
                   for p in sorted((ROOT / "data/instances-hub").glob("instances_*.parquet"))])
with tempfile.TemporaryDirectory() as tmp:
    sub = Path(tmp) / "all.csv"
    tasks.to_csv(sub, index=False)
    spec = Path(tmp) / "spec.toml"
    spec.write_text(SPEC.read_text().replace("experiments/benchmarks/hub-sets/subset.csv", str(sub)))
    cells, prompts, _ = plan_cells(load_spec(spec))
size = pd.DataFrame([{"benchmark": c["benchmark"], "instance_id": c["instance_id"], "chars": len(prompts[c["cell_id"]]),
                      "lines": len(prompts[c["cell_id"]].split("\n"))} for c in cells])
size = size.groupby(["benchmark", "instance_id"]).max().reset_index()
assert len(size) == len(tasks), (len(size), len(tasks))
size["long"] = (size["chars"] > 50_000) | (size["lines"] > 1_500)
size.to_csv(HERE / "prompt_sizes.csv", index=False)
for name, part in (("subset", size[~size["long"]]), ("subset_long", size[size["long"]])):
    part[["benchmark", "instance_id"]].to_csv(HERE / f"{name}.csv", index=False)
print(size.groupby("benchmark")["long"].agg(["size", "sum"]).to_string())

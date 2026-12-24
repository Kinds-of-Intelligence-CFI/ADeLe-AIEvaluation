"""opus-5-6-bridge (README.md): Opus 5.6 low against the Opus 5.5 low production labels, with the pre-registered rules.

    python experiments/benchmarks/opus-5-6-bridge/analyse.py [a|b]     # default: every half with labels
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
RUNS = HERE.parent / "mass-annotation/runs"
KEYS = ["benchmark", "instance_id", "rubric_ref"]
BARS = {"PL": 0.85, "MS": 0.85, "v1": 0.80, "memory": 0.80}


def family(ref: str) -> str:
    return "v1" if ref.startswith("v1/") else {"PL": "PL", "MS": "MS", "MM": "memory"}[ref[3:5]]


def stats(d: pd.Series) -> pd.Series:
    return pd.Series({"n": len(d), "exact": (d == 0).mean(), "within1": (d.abs() <= 1).mean(), "shift": d.mean()})


def ci(g: pd.DataFrame, reps: int = 2000) -> dict:
    """95% intervals of exact agreement and shift, resampling tasks within each set."""
    rng = np.random.default_rng(20261222)
    t = g.groupby(["benchmark", "instance_id"])["d"].agg(n="size", same=lambda d: (d == 0).sum(), total="sum")
    sets = [s.to_numpy(float) for _, s in t.groupby("benchmark")]
    out = []
    for _ in range(reps):
        n, same, total = sum(s[rng.integers(len(s), size=len(s))].sum(axis=0) for s in sets)
        out.append((same / n, total / n))
    lo, hi = np.percentile(out, [2.5, 97.5], axis=0)
    return {"exact_ci": f"{lo[0]:.3f}-{hi[0]:.3f}", "shift_ci": f"{lo[1]:+.3f} to {hi[1]:+.3f}"}


def main() -> None:
    halves = [h for h in (sys.argv[1:] or ["a", "b"]) if (RUNS / f"o56-{h}/labels.csv").exists()]
    ref = pd.read_csv(HERE / "reference_opus55.csv", dtype={"instance_id": str})
    ref = ref[ref["half"].isin(halves)]
    new = pd.concat([pd.read_csv(RUNS / f"o56-{h}/labels.csv", dtype={"instance_id": str}) for h in halves])
    new = new[new["valid"].astype(bool) & new["level"].notna()]
    assert set(new["writer_model"]) == {"claude-opus-5-6"}, set(new["writer_model"])
    m = ref.merge(new[KEYS + ["prompt_sha256", "level"]], on=KEYS + ["prompt_sha256"], suffixes=("_55", "_56"))
    assert len(m) == len(new), "a label has no 5.5 reference with the same prompt"
    m["d"] = m["level_56"] - m["level_55"]
    m["family"], ref["family"] = m["rubric_ref"].map(family), ref["rubric_ref"].map(family)
    print(f"halves {halves}: {len(m)} of {len(ref)} cells labelled\n")
    rows = []
    for f, bar in BARS.items():
        g = m[m["family"] == f]
        s = stats(g["d"])
        cover = len(g) / (ref["family"] == f).sum()
        ok = s["exact"] >= bar and s["within1"] >= 0.97 and abs(s["shift"]) <= 0.15 and cover >= 0.98
        rows.append({"family": f, **s, **ci(g), "coverage": cover, "bar": bar, "pools": ok})
    print(pd.DataFrame(rows).round(3).to_string(index=False), "\n")
    r = m.groupby("rubric_ref")["d"].apply(stats).unstack()
    r["flag"] = r["shift"].abs() > 0.15
    print(r.round(3).to_string(), "\n")
    print(m.groupby("benchmark")["d"].apply(stats).unstack().round(3).to_string(), "\n")
    print(m.groupby("level_55")["d"].apply(stats).unstack().round(3).to_string(), "\n")
    print("all:", stats(m["d"]).round(3).to_dict(), ci(m))


if __name__ == "__main__":
    main()

"""Goal-visible judge input for GAIA validation (HAL's GAIA set: 165 tasks; HF gaia-benchmark/GAIA, 2023_all validation,
gated; fetched 2026-12-03). Step 2 of 2; run extract_gaia_files.py first.

Same rule as the other agentic sets (docs/judge-input.md): part 1 is the question, verbatim, plus the attached file if
there is one; part 2 is a goal statement in our words from the GAIA paper and HAL's scorer (question_scorer, quasi-exact
match). The final answer and the annotator metadata (steps, tools) are never shown.

Attachments (PLAN.md choice 2): text-like files inline as extracted text, cut at 20,000 characters and 2,000 characters a
line; images named by absolute path so the image judge opens them; audio named only.
Tasks with an image go to a separate benchmark slug, `gaia-image-3`, judged by `adele-judge-v2-low-image`. The images are
copied to ~/Developer/ADELE/judge-io/gaia-images/: under ADELE_v2/ a judge's Read would attach ADELE_v2/CLAUDE.md.
(`gaia-image`, the first build, named the images under data/raw/ and is not used: run hal-gaia-img-np is invalid.
`gaia-image-2` named the image only inside part 1, and 75 of 100 judges did not open it (run hal-gaia-img-np2,
superseded); `gaia-image-3` also asks for it in bold above part 1.)

The text is gated: it stays in gitignored data/ and is never committed.

Reads  data/raw/gaia/2023/validation/metadata.parquet, data/raw/gaia/extracted/
Writes data/instances-goal/instances_{gaia,gaia-image-3}.parquet and registers them in INSTANCES.tsv
Run: python experiments/benchmarks/hal-data/build_gaia.py
"""

import hashlib
import importlib.util
import shutil
from pathlib import Path

import pandas as pd

from adele.instances import register

BENCH = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("goal_visible", BENCH / "goal-visible/build.py")
gv = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gv)

RAW = gv.ROOT / "data/raw/gaia/2023/validation"
EXTRACTED = gv.ROOT / "data/raw/gaia/extracted"
IMAGES = Path.home() / "Developer/ADELE/judge-io/gaia-images"  # outside ADELE_v2/ (no CLAUDE.md on the path)
SHA256 = "d9141bad0081af438d1ee36d188c5197035dc22a01f64e3f2ee17e45469518e9"  # metadata.parquet
MAX_CHARS, MAX_LINE = 20_000, 2_000
IMAGE, AUDIO = {"png", "jpg", "jpeg"}, {"mp3", "wav", "m4a"}

SETTING = ("The agent is a general AI assistant with web search and browsing, a Python interpreter and tools to open "
           "files, including any attached file. It gets the question in part 1 (with the attached file, if any) and "
           "works alone until it gives a final answer.")
OPEN_IMAGE = ("\n\n**Before you rate, open the image at {path} with the Read tool.** Part 1 refers to it, and the "
              "task cannot be rated without seeing it.")
GOAL = ("Give the correct final answer: a number, a few words, or a comma-separated list, in the format the question "
        "asks for. Questions are realistic and usually need several steps: finding and combining facts from the web or "
        "the attached file, reasoning, and sometimes computation or reading images or audio. The answer is compared "
        "with a single gold answer by quasi-exact match after normalisation (numbers ignore units and thousands "
        "separators; text ignores case, spaces and punctuation; lists are compared item by item). A task counts as "
        "solved only if the answer matches.")


def cut(text: str) -> str:
    lines = [ln if len(ln) <= MAX_LINE else ln[:MAX_LINE - 20] + " [line cut]" for ln in text.split("\n")]
    out = "\n".join(lines)
    if len(out) > MAX_CHARS:
        out = out[:MAX_CHARS].rsplit("\n", 1)[0] + f"\n[... cut here: the file has {len(text):,} characters in all]"
    return out


def attachment(name: str) -> str:
    ext = name.rsplit(".", 1)[-1].lower()
    if ext in IMAGE:
        IMAGES.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(RAW / name, IMAGES / name)
        return f"[Attached file: {name}, an image. Open it at {IMAGES / name} to see what the agent sees.]"
    if ext in AUDIO:
        return f"[Attached file: {name}, an audio recording. Its content is not shown here.]"
    text = (EXTRACTED / f"{name}.txt").read_text()
    return f"[Attached file: {name}. Its content, converted to text:]\n{cut(text)}"


def main() -> None:
    meta = pd.read_parquet(RAW / "metadata.parquet")
    assert hashlib.sha256((RAW / "metadata.parquet").read_bytes()).hexdigest() == SHA256, "metadata changed"
    assert len(meta) == 165, len(meta)
    rows = {"gaia": [], "gaia-image-3": []}
    for r in meta.itertuples():
        original = r.Question.strip()
        if r.file_name:
            original += "\n\n" + attachment(r.file_name)
        image = r.file_name and r.file_name.rsplit(".", 1)[-1].lower() in IMAGE
        slug = "gaia-image-3" if image else "gaia"
        setting = SETTING + (OPEN_IMAGE.format(path=IMAGES / r.file_name) if image else "")
        text = gv.goal_task(slug, original, GOAL, setting)
        answer = str(r._4).strip()  # "Final answer"
        assert len(answer) <= 3 or answer not in text.replace(original, ""), r.task_id  # no gold answer leaks
        assert max(map(len, text.split("\n"))) <= MAX_LINE, r.task_id
        assert len(text) < 50_000 and text.count("\n") < 1_500, r.task_id  # no chunked judge needed
        rows[slug].append({"benchmark": slug, "instance_id": r.task_id, "prompt": text})
    for slug, items in rows.items():
        path = gv.OUT / f"instances_{slug}.parquet"
        pd.DataFrame(items).to_parquet(path, index=False)
        row = register(path, slug)
        print(f"{slug}: {row['n_instances']} tasks, median {row['median_prompt_chars']} chars, "
              f"max {row['max_prompt_chars']}, sha {row['sha256'][:12]}")


if __name__ == "__main__":
    main()

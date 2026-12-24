"""Turn GAIA validation attachments into plain text for the judge input (step 1 of 2; step 2 is build_gaia.py).

Needs a Python with openpyxl, xlrd, pypdf, python-docx and python-pptx (not in the adele venv); run it with -I.
Text-like files (xlsx/xls with non-white cell fills marked, pdf text, docx paragraphs and tables, pptx slide text, csv,
txt, py, pdb, jsonld, xml, and the members of zip files) become text. Images and audio are not converted: build_gaia.py
shows images to the image judge by path and names audio files only.

Reads  data/raw/gaia/2023/validation/  (HF gaia-benchmark/GAIA, gated; never commit)
Writes data/raw/gaia/extracted/<file name>.txt
Run: python -I experiments/benchmarks/hal-data/extract_gaia_files.py <repo root>
"""

import io
import sys
import zipfile
from pathlib import Path

RAW_EXT = {"csv", "txt", "py", "pdb", "jsonld", "xml", "json", "md"}


def xlsx(data: bytes) -> str:
    import openpyxl
    wb = openpyxl.load_workbook(io.BytesIO(data), data_only=True)
    out = []
    for ws in wb.worksheets:
        out.append(f"--- sheet: {ws.title} ---")
        for row in ws.iter_rows():
            cells = []
            for c in row:
                v = "" if c.value is None else str(c.value)
                rgb = c.fill.fgColor.rgb if c.fill is not None and c.fill.fill_type == "solid" else None
                if isinstance(rgb, str) and rgb not in ("00000000", "FFFFFFFF"):
                    v += f" [fill {rgb[-6:]}]"
                cells.append(v)
            while cells and cells[-1] == "":
                cells.pop()
            if cells:
                out.append(f"row {row[0].row}: " + " | ".join(cells))
    return "\n".join(out)


def xls(data: bytes) -> str:
    import xlrd
    wb = xlrd.open_workbook(file_contents=data)
    out = []
    for sh in wb.sheets():
        out.append(f"--- sheet: {sh.name} ---")
        for r in range(sh.nrows):
            out.append(f"row {r + 1}: " + " | ".join(str(v) for v in sh.row_values(r)))
    return "\n".join(out)


def pdf(data: bytes) -> str:
    import pypdf
    return "\n".join(f"--- page {i + 1} ---\n{p.extract_text() or ''}" for i, p in enumerate(pypdf.PdfReader(io.BytesIO(data)).pages))


def docx_(data: bytes) -> str:
    import docx
    d = docx.Document(io.BytesIO(data))
    out = [p.text for p in d.paragraphs]
    for t in d.tables:
        out += [" | ".join(c.text for c in r.cells) for r in t.rows]
    return "\n".join(out)


def pptx_(data: bytes) -> str:
    import pptx
    out = []
    for i, s in enumerate(pptx.Presentation(io.BytesIO(data)).slides):
        out.append(f"--- slide {i + 1} ---")
        out += [sh.text_frame.text for sh in s.shapes if sh.has_text_frame and sh.text_frame.text.strip()]
    return "\n".join(out)


def convert(name: str, data: bytes) -> str | None:
    ext = name.rsplit(".", 1)[-1].lower()
    if ext in RAW_EXT:
        return data.decode("utf-8", errors="replace")
    if ext == "zip":
        out = []
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            for m in z.infolist():
                if m.is_dir():
                    continue
                text = convert(m.filename, z.read(m))
                out.append(f"=== {m.filename} ===\n" + (text if text is not None else "(not text; not shown)"))
        return "\n".join(out)
    return {"xlsx": xlsx, "xls": xls, "pdf": pdf, "docx": docx_, "pptx": pptx_}.get(ext, lambda _: None)(data)


def main(root: Path) -> None:
    src, dst = root / "data/raw/gaia/2023/validation", root / "data/raw/gaia/extracted"
    dst.mkdir(exist_ok=True)
    for f in sorted(src.iterdir()):
        if f.name.startswith("metadata"):
            continue
        text = convert(f.name, f.read_bytes())
        if text is not None:
            (dst / f"{f.name}.txt").write_text(text)
        print(f.name, "skipped" if text is None else f"{len(text)} chars")


if __name__ == "__main__":
    main(Path(sys.argv[1]))

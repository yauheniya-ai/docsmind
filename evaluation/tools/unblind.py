#!/usr/bin/env python3
"""Replace blinded codes by real names in result tables (run on the HOST, after the run).

Usage:
  uv run python tools/unblind.py KEY_CSV [--tables output/tables] [--out unblinded]

Reads .csv/.tex/.md/.txt/.json (text replace) and .xlsx (cell by cell) from the tables
folder and writes unblinded copies to --out. The blinded originals are not modified.
Architecture codes (a_xxxx) and model codes (m_xxxx) become the real names; run ids
(r_xxxxxx) become <architecture>/<model>/runNN. In .tex files underscores are escaped.
"""
import argparse
import csv
import re
import sys
from pathlib import Path

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
CODE = re.compile(r"(?<![0-9A-Za-z])((?:a|m)_[0-9a-f]{4}|r_[0-9a-f]{6})(?![0-9A-Za-z])")
TEXT_SUFFIXES = {".csv", ".tex", ".md", ".txt", ".json"}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("key_csv")
    ap.add_argument("--tables", default=str(ROOT / "output" / "tables"))
    ap.add_argument("--out", default=str(ROOT / "unblinded"))
    a = ap.parse_args()

    mapping = {}
    with open(a.key_csv, newline="") as f:
        for r in csv.DictReader(f):
            mapping[r["arch_code"]] = r["architecture"]
            mapping[r["model_code"]] = r["model"]
            mapping[r["run_id"]] = f'{r["architecture"]}/{r["model"]}/run{int(r["run_index"]):02d}'

    def sub(text: str, latex: bool = False) -> str:
        def repl(m):
            val = mapping.get(m.group(1), m.group(1))
            return val.replace("_", r"\_") if latex else val
        return CODE.sub(repl, text)

    src, dst = Path(a.tables), Path(a.out)
    if not src.is_dir():
        sys.exit(f"Tables folder not found: {src}")
    n = 0
    for f in sorted(src.rglob("*")):
        if not f.is_file():
            continue
        target = dst / f.relative_to(src)
        target.parent.mkdir(parents=True, exist_ok=True)
        if f.suffix in TEXT_SUFFIXES:
            target.write_text(sub(f.read_text(encoding="utf-8"), f.suffix == ".tex"), encoding="utf-8")
        elif f.suffix == ".xlsx":
            wb = load_workbook(f)
            for ws in wb.worksheets:
                for row in ws.iter_rows():
                    for c in row:
                        if isinstance(c.value, str):
                            c.value = sub(c.value)
            wb.save(target)
        else:
            continue
        n += 1
    print(f"Unblinded {n} file(s) into {dst}")


if __name__ == "__main__":
    main()

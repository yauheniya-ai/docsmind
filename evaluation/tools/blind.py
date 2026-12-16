#!/usr/bin/env python3
"""Blind raw outputs by architecture AND model (run on the HOST, not in Docker).

Usage:
  uv run python tools/blind.py RAW_DIR KEY_CSV [--columns a,b,c] [--out data/results]

  RAW_DIR/<architecture>/<model>/*.xlsx   raw exports; folder names are the real names
  KEY_CSV                                 private mapping; must live OUTSIDE this folder

For every new Excel file it assigns a random architecture code (a_xxxx), a random model
code (m_xxxx, the same for a model across all architectures) and a random run id
(r_xxxxxx), rewrites the workbook with normalized column order and no original metadata,
and saves it as data/results/<arch_code>/<model_code>/<run_id>.xlsx.
Already-blinded files are skipped (same architecture, model, file name and SHA-256), so you
can re-run the command after adding runs, a new model or a new architecture.
"""
import argparse
import csv
import hashlib
import secrets
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
FIELDS = ["architecture", "model", "arch_code", "model_code", "run_id", "run_index",
          "source_file", "source_sha256"]


def inside(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def new_code(prefix: str, nbytes: int, used: set) -> str:
    while True:
        code = f"{prefix}_{secrets.token_hex(nbytes)}"
        if code not in used:
            used.add(code)
            return code


def write_key(key: Path, rows: list) -> None:
    key.parent.mkdir(parents=True, exist_ok=True)
    with open(key, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("raw_dir")
    ap.add_argument("key_csv")
    ap.add_argument("--out", default=str(ROOT / "data" / "results"))
    ap.add_argument("--columns", help="comma-separated columns to keep, in this order")
    ap.add_argument("--sheet", default="0", help="sheet name or index (default: first sheet)")
    a = ap.parse_args()

    raw, key, out = Path(a.raw_dir), Path(a.key_csv), Path(a.out)
    if inside(raw, ROOT):
        sys.exit("RAW_DIR must be outside the evaluation folder (it contains real names).")
    if inside(key, ROOT):
        sys.exit("KEY_CSV must be outside the evaluation folder, otherwise the judge can read it.")
    if not raw.is_dir():
        sys.exit(f"RAW_DIR not found: {raw}")
    sheet = int(a.sheet) if a.sheet.isdigit() else a.sheet
    cols = [c.strip() for c in a.columns.split(",")] if a.columns else None

    rows = []
    if key.exists():
        with key.open(newline="") as f:
            rows = list(csv.DictReader(f))
    arch_codes = {r["architecture"]: r["arch_code"] for r in rows}
    model_codes = {r["model"]: r["model_code"] for r in rows}
    seen = {(r["architecture"], r["model"], r["source_file"], r["source_sha256"]) for r in rows}
    used = {r[k] for r in rows for k in ("arch_code", "model_code", "run_id")}
    added = 0

    for arch_dir in sorted(p for p in raw.iterdir() if p.is_dir()):
        arch = arch_dir.name
        if any(arch_dir.glob("*.xlsx")):
            sys.exit(f"{arch_dir}: Excel files found directly in the architecture folder. "
                     "Expected RAW_DIR/<architecture>/<model>/*.xlsx")
        for model_dir in sorted(p for p in arch_dir.iterdir() if p.is_dir()):
            model = model_dir.name
            for f in sorted(model_dir.glob("*.xlsx")):
                if f.name.startswith("~$"):
                    continue
                digest = sha256(f)
                if (arch, model, f.name, digest) in seen:
                    continue
                df = pd.read_excel(f, sheet_name=sheet)
                if cols:
                    missing = [c for c in cols if c not in df.columns]
                    if missing:
                        sys.exit(f"{f}: missing columns {missing}")
                    df = df[cols]
                else:
                    df = df[sorted(df.columns)]  # same column order for every architecture and model
                df = df.apply(lambda s: s.str.strip() if s.dtype == object else s)

                if arch not in arch_codes:
                    arch_codes[arch] = new_code("a", 2, used)
                if model not in model_codes:
                    model_codes[model] = new_code("m", 2, used)
                run_id = new_code("r", 3, used)
                run_index = 1 + sum(1 for r in rows if r["architecture"] == arch and r["model"] == model)
                dest = out / arch_codes[arch] / model_codes[model] / f"{run_id}.xlsx"
                dest.parent.mkdir(parents=True, exist_ok=True)
                df.to_excel(dest, index=False)

                rows.append({"architecture": arch, "model": model, "arch_code": arch_codes[arch],
                             "model_code": model_codes[model], "run_id": run_id,
                             "run_index": run_index, "source_file": f.name, "source_sha256": digest})
                seen.add((arch, model, f.name, digest))
                write_key(key, rows)
                added += 1

    print(f"Blinded {added} new file(s). Key has {len(rows)} runs, "
          f"{len(arch_codes)} architecture(s), {len(model_codes)} model(s).")
    print(f"Key file (keep private until release): {key}")


if __name__ == "__main__":
    main()

"""Build the verified SP 800-171 Rev 2 -> Rev 3 gold from NIST's flags plus the human decisions.

Inputs (git-ignored data/): NIST_SP800-171_r2_to_r3_NIST-flags_preliminary.xlsx (NIST transition flags and
summaries), nist171_segments.json (PDF text). Decisions: nist171_decisions.py (no NIST text).
Output: data/NIST_SP800-171_r2_to_r3_GoldStandard.xlsx. No language model takes part.
Run from the repo root: .venv/bin/python -I evaluation/tools/build_nist171_gold.py
"""

import re
import sys
from collections import Counter
from pathlib import Path

import openpyxl
from openpyxl.styles import Alignment, Font, PatternFill

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import nist171_decisions as dec

DATA = HERE.parent / "data"
LABELS = ["Unchanged", "Modified", "Editorial", "New", "Removed"]
NATURE = {"M": "Modified", "E": "Editorial", "U": "Unchanged", "N": "New", "R": "Removed"}
COLUMNS = [
    "Clause (Current)", "Clause (Previous)", "Nature of Change", "Description of Change",
    "Compliance Requirement Delta", "Binding Delta", "Source", "Notes",
]
STUB = [  # NIST's one-line reason in the Rev 3 stub -> our wording
    (r"incorporated into (.+?)\.?$", "Requirement withdrawn; its content is incorporated into {0}."),
    (r"addressed by (.+?)\.?$", "Requirement withdrawn; the topic is addressed by {0}."),
    (r"recategorized as nco", "Requirement withdrawn; now expected to be met without being stated (NCO)."),
    (r"consistency with sp 800-53", "Requirement withdrawn for consistency with SP 800-53."),
    (r"technology-specific", "Requirement withdrawn as technology-specific."),
]


def nist_label(r) -> str:
    x = [i for i, v in enumerate(r[3:8]) if str(v or "").strip().upper() == "X"]
    return LABELS[x[0]] if len(x) == 1 else "?"


def removed_delta(stub: str) -> str:
    for pat, out in STUB:
        m = re.search(pat, stub.strip(), re.IGNORECASE)
        if m:
            return out.format(*m.groups())
    return "Requirement withdrawn."


def main() -> None:
    import json

    seg = json.loads((DATA / "nist171_segments.json").read_text())
    src = list(openpyxl.load_workbook(DATA / "NIST_SP800-171_r2_to_r3_NIST-flags_preliminary.xlsx").active.iter_rows(values_only=True))[1:]
    out = openpyxl.Workbook()
    ws = out.active
    ws.title = "GoldStandard"
    ws.append(COLUMNS)
    for r in src:
        cur, prev = (r[0] or "").strip(), (r[1] or "").strip()
        prev = dec.PREVIOUS.get(cur, prev)
        nist = nist_label(r)
        code, delta = dec.D.get(cur, ("R", "") if nist == "Removed" else (None, None))
        nature = NATURE[code]
        note = ""
        compliance, binding = "No change", "Unchanged"
        if nature == "Modified" or nature == "New":
            compliance, binding = delta, "Normative"
        elif nature == "Removed":
            compliance, binding = removed_delta(seg["r3"][cur]["statement"]), "—"
        elif nature == "Unchanged":
            compliance = binding = ""
        if nature == "New":
            prev = "-"
        if nist != nature:
            note = ("NIST set two flags; " if nist == "?" else f"NIST flag: {nist}; ") + "decided from the text."
        if cur in dec.PREVIOUS:
            note = (note + " " if note else "") + f"Previous id corrected from NIST's {r[1].strip()}."
        ws.append([cur, prev, nature, r[8] or "", compliance, binding, "changelog" if nist == nature else "text_analysis", note])
    for c in ws[1]:
        c.font, c.fill = Font(bold=True), PatternFill("solid", fgColor="D9D9D9")
    for col, w in zip("ABCDEFGH", (14, 14, 14, 70, 70, 14, 14, 36)):
        ws.column_dimensions[col].width = w
    for row in ws.iter_rows(min_row=2):
        for c in row:
            c.alignment = Alignment(wrap_text=True, vertical="top")
    out.save(DATA / "NIST_SP800-171_r2_to_r3_GoldStandard.xlsx")
    print(ws.max_row - 1, "rows;", Counter(c.value for c in ws["C"][1:]), Counter(c.value for c in ws["G"][1:]))


if __name__ == "__main__":
    main()

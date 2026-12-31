"""Segment NIST SP 800-53 Rev 4 and Rev 5 into controls and diff them.

Each control or control enhancement becomes ``{id, title, statement, discussion}``.
The statement is the normative control text, the discussion is the Rev 5
``Discussion`` / Rev 4 ``Supplemental Guidance`` (informative).  Wording that
Rev 5 changed mechanically (dropping "The organization", "information system" ->
"system") is normalised away before comparing.

    python nist_control_diff.py R4.pdf R5.pdf out.json
"""

from __future__ import annotations

import json
import re
import sys

import pymupdf

NOISE = re.compile(
    r"^(NIST SP 800-53, REV\. 5|Special Publication 800-53 Revision 4|and Organizations|"
    r"_{5,}|CHAPTER |APPENDIX [A-Z](-[A-Z]{2})?\s*$|PAGE [A-Z]?-?\d+|"
    r"This publication is available free of charge|@@PAGE|FAMILY:|"
    r"SECURITY AND PRIVACY CONTROLS)"
)
BASE = re.compile(r"^([A-Z]{2}-\d{1,2})$")
BASE_INLINE = re.compile(r"^([A-Z]{2}-\d{1,2})\s+([A-Z][A-Z0-9 ,/&()'-]+)$")
ENH = re.compile(r"^\((\d{1,2})\)\s*(.*)$")
LABELS = [
    ("statement", re.compile(r"^Control:\s*(.*)$")),
    ("discussion", re.compile(r"^(?:Discussion|Supplemental Guidance):\s*(.*)$")),
    ("related", re.compile(r"^Related [Cc]ontrols?:\s*(.*)$")),
    ("references", re.compile(r"^References:\s*(.*)$")),
    ("baseline", re.compile(r"^Priority and Baseline Allocation:\s*(.*)$")),
    ("enhancements", re.compile(r"^Control Enhancements:\s*(.*)$")),
]


def _lines(pdf: str, first: int, last: int) -> list[str]:
    doc = pymupdf.open(pdf)
    out = []
    for i in range(first, min(last, len(doc))):
        out.append(f"@@PAGE {i}")
        out.extend(doc[i].get_text().split("\n"))
    return [ln.rstrip() for ln in out if ln.strip() and not NOISE.match(ln.strip())]


def segment(pdf: str, first: int, last: int) -> dict[str, dict]:
    lines = _lines(pdf, first, last)
    items: dict[str, dict] = {}
    cur = None
    base = None
    in_enh = False
    field = None
    i = 0
    while i < len(lines):
        ln = lines[i].strip()
        mi = BASE_INLINE.match(ln)
        if mi and i + 1 < len(lines) and lines[i + 1].strip().startswith(("Control:", "Withdrawn", "[Withdrawn")):
            base = mi.group(1)
            cur = items.setdefault(base, {"id": base, "title": mi.group(2), "statement": "", "discussion": ""})
            in_enh, field = False, None
            i += 1
            continue
        m = BASE.match(ln)
        # base control: an ID line, a title line, then "Control:" (or Withdrawn)
        if m and i + 2 < len(lines) and any(
            lines[j].strip().startswith(("Control:", "Withdrawn", "[Withdrawn"))
            for j in (i + 1, i + 2, i + 3) if j < len(lines)
        ):
            base = m.group(1)
            j = i + 1
            title = lines[j].strip()
            if not lines[j + 1].strip().startswith(("Control:", "Withdrawn", "[Withdrawn")):
                title += " " + lines[j + 1].strip()
                j += 1
            cur = items.setdefault(base, {"id": base, "title": title, "statement": "", "discussion": ""})
            in_enh, field = False, None
            i = j + 1
            continue
        if cur is not None:
            e = ENH.match(ln)
            if in_enh and e and base:
                eid = f"{base}({e.group(1)})"
                title = e.group(2).strip()
                if not title:  # r4: title on the next line
                    i += 1
                    title = lines[i].strip()
                cur = items.setdefault(eid, {"id": eid, "title": title, "statement": "", "discussion": ""})
                field = "statement"
                i += 1
                continue
            for name, rx in LABELS:
                lm = rx.match(ln)
                if lm:
                    if name == "enhancements":
                        in_enh, field = True, None
                        cur = items[base]
                    elif name in ("related", "references", "baseline"):
                        field = None
                    else:
                        field = name
                    ln = lm.group(1)
                    break
            if field and ln:
                cur[field] += (" " if cur[field] else "") + ln
        i += 1
    return items


def norm(text: str) -> str:
    t = text.lower()
    t = re.sub(r"\[(?:withdrawn)[^\]]*\]", " withdrawn ", t)
    t = re.sub(r"^the (organization|information system|system)\s+", "", t)
    t = re.sub(r"\b(the )?organization(s)? ", "", t) if False else t
    t = t.replace("information systems", "systems").replace("information system", "system")
    t = re.sub(r"\brelated controls?:.*", "", t)
    t = re.sub(r"[^a-z0-9\[\]:()/ -]+", " ", t)
    return re.sub(r"\s+", " ", t).strip()


def main(r4: str, r5: str, out: str) -> None:
    a = segment(r4, 160, 463)
    b = segment(r5, 40, 460)
    with open(out, "w") as f:
        json.dump({"r4": a, "r5": b}, f, indent=1)
    print(len(a), "rev4 items;", len(b), "rev5 items")


def similarity(a: str, b: str) -> float:
    """Word-level similarity of two normalised texts (0..1); autojunk off so long texts compare correctly."""
    import difflib
    return difflib.SequenceMatcher(None, norm(a).split(), norm(b).split(), autojunk=False).ratio()


if __name__ == "__main__":
    main(*sys.argv[1:4])

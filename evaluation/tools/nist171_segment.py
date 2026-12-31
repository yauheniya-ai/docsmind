"""Split NIST SP 800-171 Rev 2 and Rev 3 PDFs into requirements.

Output: data/nist171_segments.json  {"r2": {"3.1.1": {...}}, "r3": {"03.01.01": {...}}}
Each entry: title, statement, discussion. Contains NIST text, so it stays in the git-ignored data/.
Run from the repo root: .venv/bin/python -I evaluation/tools/nist171_segment.py
"""

import json
import re
from pathlib import Path

import pymupdf

DATA = Path(__file__).resolve().parents[1] / "data"
NOISE = re.compile(
    r"^(SP 800-171, REVISION 2|PROTECTING CONTROLLED UNCLASSIFIED INFORMATION|_{5,}|CHAPTER \w+|PAGE \d+|"
    r"This publication is available free of charge.*|NIST SP 800-171r3|Protecting Controlled Unclassified Information|"
    r"May 2024|\d{1,3}|APPENDIX [A-Z].*)\s*$"
)
R2_ID = re.compile(r"^(3\.\d{1,2}\.\d{1,2})\s*$")
R3_ID = re.compile(r"^(03\.\d{2}\.\d{2})\s{2,}(.+?)\s*$")


def _lines(pdf: Path, first: int, last: int) -> list[str]:
    doc = pymupdf.open(pdf)
    out: list[str] = []
    for p in range(first, last):
        for ln in doc[p].get_text().splitlines():
            ln = ln.rstrip()
            if ln.strip() and not NOISE.match(ln.strip()):
                out.append(ln.strip())
    return out


def _find_page(pdf: Path, needle: str, start: int = 0) -> int:
    doc = pymupdf.open(pdf)
    for p in range(start, len(doc)):
        if needle in doc[p].get_text():
            return p
    raise SystemExit(f"{needle!r} not found in {pdf}")


def _split(lines: list[str], is_header, stop) -> dict:
    items: dict = {}
    cur = None
    mode = "statement"
    for ln in lines:
        h = is_header(ln)
        if h:
            cur = {"title": h[1], "statement": [], "discussion": []}
            items[h[0]] = cur
            mode = "statement"
            continue
        if cur is None:
            continue
        if stop(ln):
            mode, cur = "stop", None
            continue
        if ln == "DISCUSSION":
            mode = "discussion"
        elif ln == "REFERENCES" or ln.startswith(("Source Controls", "Supporting Publications")):
            mode = "refs"
        elif mode in ("statement", "discussion"):
            cur[mode].append(ln)
    return {
        k: {
            "title": v["title"],
            "statement": " ".join(v["statement"]),
            "discussion": " ".join(v["discussion"]),
        }
        for k, v in items.items()
    }


def r2() -> dict:
    pdf = DATA / "NIST.SP.800-171r2.pdf"
    first = _find_page(pdf, "Basic Security Requirements")
    last = _find_page(pdf, "APPENDIX A", first + 5)
    lines = _lines(pdf, first, last)

    def hdr(ln):
        m = R2_ID.match(ln)
        return (m.group(1), "") if m else None

    # A new family heading ("3.2 AWARENESS AND TRAINING") or a sub-heading ends the discussion.
    def stop(ln):
        return bool(re.match(r"^3\.\d{1,2}\s{2,}[A-Z ]+$", ln)) or ln in ("Basic Security Requirements", "Derived Security Requirements") or ln.startswith(("THE MEANING OF", "CUI SECURITY REQUIREMENTS"))

    return _split(lines, hdr, stop)


def r3() -> dict:
    pdf = DATA / "NIST.SP.800-171r3.pdf"
    first = _find_page(pdf, "03.01.01")
    last = _find_page(pdf, "Appendix A.  Acronyms", first + 5)
    lines = _lines(pdf, first, last)

    def hdr(ln):
        m = R3_ID.match(ln)
        return (m.group(1), m.group(2)) if m else None

    return _split(lines, hdr, lambda ln: bool(re.match(r"^3\.\d{1,2}\.?\s+[A-Z][A-Za-z ,&]+$", ln)))


if __name__ == "__main__":
    out = {"r2": r2(), "r3": r3()}
    (DATA / "nist171_segments.json").write_text(json.dumps(out, indent=1))
    print({k: len(v) for k, v in out.items()})

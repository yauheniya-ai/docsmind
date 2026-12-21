"""Clause-level diff of two PCI DSS PDFs (v4.0 vs v4.0.1), used to complete the gold standard.

Pages are landscape with three columns: requirement (left), testing procedures (middle),
guidance (right). Each table row starts at a clause id in the left column; guidance cells sit
at the same height. Text before the first clause on a page belongs to the last clause of the
previous page. Output: one row per clause key with per-column similarity, for human review.

Usage: python -I pci_clause_diff.py OLD.pdf NEW.pdf OUT.json
"""

from __future__ import annotations

import difflib
import json
import re
import sys
from collections import OrderedDict

import pymupdf

CLAUSE = re.compile(r"^(\d{1,2}(?:\.\d{1,2}){1,5})\s+\S")
NOISE = re.compile(
    r"^(Payment Card Industry Data Security Standard.*|June 2024|March 2022|©.*|Page \d+|"
    r"Requirements and Testing Procedures|Guidance|Defined Approach Requirements|"
    r"Defined Approach Testing Procedures|PCI DSS Requirements?|Testing Procedures|•|"
    r"\(continued( on next page)?\)|\d[\d.]* \(continued\))\s*$"
)
REQ_HEAD = re.compile(r"^Requirement (\d{1,2}):")
APPENDIX_START = "Appendix A1: Additional PCI DSS Requirements for Multi-Tenant"
X_TEST, X_GUIDE = 292, 508  # column starts (points); requirement < X_TEST <= testing < X_GUIDE <= guidance
TOL = 16  # guidance may start slightly above its clause line


def norm(s: str) -> str:
    """Casefold and keep only words: drops bullets, punctuation, hyphenation and spacing noise."""
    s = s.replace("\u00ad", "").replace("\u2022", " ")
    s = re.sub(r"(?<=\w)-\s+(?=\w)", "", s)  # "anti- malware" / "anti-malware" -> "antimalware"
    s = re.sub(r"(?<=\w)-(?=\w)", "", s)
    s = re.sub(r"[^\w\s/]", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def column(x0: float) -> str:
    return "req" if x0 < X_TEST else "test" if x0 < X_GUIDE else "guid"


def segment(path: str) -> OrderedDict[str, dict[str, list[str]]]:
    doc = pymupdf.open(path)
    out: OrderedDict[str, dict[str, list[str]]] = OrderedDict()
    current: str | None = None
    for page in doc:
        if out and "12.10.7" in out and re.search(r"^Appendix A\s*$", page.get_text(), re.MULTILINE):
            break  # main requirements end here; appendices are compared separately
        if page.rect.width < page.rect.height:  # portrait pages: front matter
            continue
        lines = []  # (y0, x0, text) for every text line; blocks may merge columns, lines do not
        overview = []  # (y0, key) of "Requirement N: ..." section headings (size 12, left margin)
        for blk in page.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                text = "".join(sp["text"] for sp in ln["spans"]).strip()
                x0, y0, _, y1 = ln["bbox"]
                head = REQ_HEAD.match(text)
                if head and x0 < 80 and ln["spans"][0]["size"] >= 11.5:
                    overview.append((y0, "requirement " + head.group(1)))
                    continue
                if text and y0 > 100 and y1 < 535:
                    lines.append((y0, x0, text))
        lines.sort()
        headers = [y for y, x, t in lines if column(x) == "req" and t == "Defined Approach Requirements"]
        starts = []  # (row top, key); the grey row header sits above the clause line and tops the guidance cell
        for y, x, t in lines:
            if column(x) == "req" and CLAUSE.match(t):
                above = [h for h in headers if y - 70 <= h <= y]
                starts.append((max(above) if above else y, CLAUSE.match(t).group(1)))
        starts += overview
        starts.sort()
        for y0, x0, text in lines:
            if NOISE.match(text):
                continue
            col = column(x0)
            key = current
            for y, k in starts:
                if y0 + (2) >= y:
                    key = k
            if key is None:
                continue
            out.setdefault(key, {"req": [], "test": [], "guid": []})[col].append(text)
        if starts:
            current = starts[-1][1]
    return out


def _order(k: str) -> list[tuple[int, object]]:
    """Natural sort key: numbers numerically, letters (A1, appendix) after numbers."""
    if k.startswith("requirement "):
        return [(0, int(k.split()[1])), (0, -1)]  # a section overview sorts before its own clauses
    if k.startswith("appendix "):
        return [(1, k.split()[1]), (0, -1)]
    return [(0, int(t)) if t.isdigit() else (1, t) for t in re.split(r"[.\s]", k) if t]


def _texts(seg, key, col):
    return norm(" ".join(seg[key][col])) if key in seg else ""


def compare(old: dict, new: dict) -> list[dict]:
    keys = sorted(set(old) | set(new), key=_order)
    # Boundary shifts: text moved between neighbouring clauses at page breaks is not a change.
    shift: set[tuple[str, str]] = set()
    for col in ("req", "test", "guid"):
        for size in (2, 3, 4):
            for i in range(len(keys) - size + 1):
                win = keys[i : i + size]
                a = " ".join(_texts(old, k, col) for k in win)
                b = " ".join(_texts(new, k, col) for k in win)
                if a.replace(" ", "") == b.replace(" ", "") and any(
                    _texts(old, k, col).replace(" ", "") != _texts(new, k, col).replace(" ", "") for k in win
                ):
                    shift.update((k, col) for k in win)
    rows = []
    for key in keys:
        o, n = old.get(key), new.get(key)
        row = {"clause": key, "status": "both"}
        if o is None or n is None:
            row["status"] = "only_new" if o is None else "only_old"
        cols = {}
        for col in ("req", "test", "guid"):
            a = _texts(old, key, col)
            b = _texts(new, key, col)
            if a.replace(" ", "") == b.replace(" ", "") or (key, col) in shift:  # spacing only, or page-break shift
                a = b
            ratio = difflib.SequenceMatcher(None, a, b, autojunk=False).ratio() if (a or b) else 1.0
            sm = difflib.SequenceMatcher(None, a.split(), b.split(), autojunk=False)
            ops = [
                {"op": t, "old": " ".join(a.split()[i1:i2])[:300], "new": " ".join(b.split()[j1:j2])[:300]}
                for t, i1, i2, j1, j2 in sm.get_opcodes()
                if t != "equal"
            ]
            cols[col] = {"ratio": round(ratio, 4), "changes": ops[:12], "n_changes": len(ops)}
        row["cols"] = cols
        row["min_ratio"] = min(c["ratio"] for c in cols.values())
        rows.append(row)
    return rows


if __name__ == "__main__":
    old_pdf, new_pdf, dest = sys.argv[1:4]
    result = compare(segment(old_pdf), segment(new_pdf))
    with open(dest, "w") as fh:
        json.dump(result, fh, indent=1)
    changed = [r for r in result if r["status"] != "both" or r["min_ratio"] < 1.0]
    print(f"{len(result)} clauses, {len(changed)} differ")


# ---------------------------------------------------------------- appendices
APP_CLAUSE = re.compile(r"^(A\d(?:\.\d{1,2}){1,4})\s+\S")
APP_HEAD = re.compile(r"^Appendix (A\d):")
APP_DIVIDER = re.compile(r"^Appendix ([A-G])\b")


def appendix_ranges(path: str) -> dict[str, tuple[int, int]]:
    """Page ranges (0-based, end exclusive) of Appendix A to G, from the big divider headings."""
    doc = pymupdf.open(path)
    starts: dict[str, int] = {}
    for page in doc:
        if page.number < 250:
            continue
        for blk in page.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                text = "".join(sp["text"] for sp in ln["spans"]).strip()
                m = APP_DIVIDER.match(text)
                if m and ln["spans"][0]["size"] >= 15.5 and ln["bbox"][0] < 100 and m.group(1) not in starts:
                    starts[m.group(1)] = page.number
    order = sorted(starts.items(), key=lambda kv: kv[1])
    out = {}
    for i, (name, p0) in enumerate(order):
        out[name] = (p0, order[i + 1][1] if i + 1 < len(order) else len(doc))
    return out


def segment_appendix_a(path: str, p0: int, p1: int) -> OrderedDict[str, dict[str, list[str]]]:
    """Same three-column segmentation as the main requirements, for A1/A2/A3 (column x differs by page)."""
    doc = pymupdf.open(path)
    out: OrderedDict[str, dict[str, list[str]]] = OrderedDict()
    current = None
    for pn in range(p0, p1):
        page = doc[pn]
        lines, overview, xt = [], [], None
        for blk in page.get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                text = "".join(sp["text"] for sp in ln["spans"]).strip()
                x0, y0, _, y1 = ln["bbox"]
                if text == "Defined Approach Testing Procedures":
                    xt = x0
                head = APP_HEAD.match(text)
                if head and x0 < 80 and ln["spans"][0]["size"] >= 11.5:
                    overview.append((y0, "appendix " + head.group(1).lower()))
                    continue
                if text and y0 > 75 and y1 < 535:
                    lines.append((y0, x0, text))
        lines.sort()
        xt = xt if xt is not None else 298
        tcut, gcut = xt - 6, xt + 205
        col = lambda x, t=tcut, g=gcut: "req" if x < t else "test" if x < g else "guid"
        headers = [y for y, x, t in lines if col(x) == "req" and t == "Defined Approach Requirements"]
        starts = []
        for y, x, t in lines:
            if col(x) == "req" and APP_CLAUSE.match(t):
                above = [h for h in headers if y - 70 <= h <= y]
                starts.append((max(above) if above else y, APP_CLAUSE.match(t).group(1).lower()))
        starts += overview
        starts.sort()
        for y0, x0, text in lines:
            if NOISE.match(text):
                continue
            key = current
            for y, k in starts:
                if y0 + 2 >= y:
                    key = k
            if key is None:
                continue
            out.setdefault(key, {"req": [], "test": [], "guid": []})[col(x0)].append(text)
        if starts:
            current = starts[-1][1]
    return out


def prose(path: str, p0: int, p1: int) -> str:
    """Whole-appendix text for the prose appendices (B to F)."""
    doc = pymupdf.open(path)
    parts = []
    for pn in range(p0, p1):
        for blk in doc[pn].get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                text = "".join(sp["text"] for sp in ln["spans"]).strip()
                y0, y1 = ln["bbox"][1], ln["bbox"][3]
                if text and 50 < y0 and y1 < 540 and not NOISE.match(text):
                    parts.append(text)
    return norm(" ".join(parts))


def glossary(path: str, p0: int, p1: int) -> dict[str, str]:
    """Appendix G: term (bold, left) to definition (right column)."""
    doc = pymupdf.open(path)
    terms: OrderedDict[str, list[str]] = OrderedDict()
    cur_term, pending = None, []
    for pn in range(p0, p1):
        items = []
        for blk in doc[pn].get_text("dict")["blocks"]:
            for ln in blk.get("lines", []):
                sp = ln["spans"][0]
                text = "".join(s["text"] for s in ln["spans"]).strip()
                x0, y0 = ln["bbox"][0], ln["bbox"][1]
                if text and 95 < y0 < 540:
                    items.append((y0, x0, text, "Bold" in sp["font"]))
        items.sort()
        for y0, x0, text, bold in items:
            if x0 < 150 and bold and text not in ("Term", "Definition"):
                if pending and y0 - pending[-1][0] < 14 and cur_term and not terms[cur_term]:
                    pending.append((y0, text))  # multi-line term name (e.g. "Authentication" / "Credential")
                else:
                    pending = [(y0, text)]
                cur_term = " ".join(t for _, t in pending)
                terms[cur_term] = []
                # rename earlier single-line key when the name continues
                for k in list(terms):
                    if k != cur_term and cur_term.startswith(k + " ") and not terms[k]:
                        del terms[k]
            elif x0 >= 150 and cur_term:
                terms[cur_term].append(text)
    return {t: norm(" ".join(v)) for t, v in terms.items()}

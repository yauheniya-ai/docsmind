"""Check every word-level change of the PCI clause diff against the whole document text.

A change is CONFIRMED when the old wording (with 5 words of context on each side) occurs in v4.0 and not in v4.0.1,
and the new wording occurs in v4.0.1 and not in v4.0 (an insertion has no old wording, a deletion no new wording). It is an ARTIFACT when the old wording still occurs in v4.0.1 or
the new wording already occurs in v4.0: the text is the same, the clause segmentation moved it (page break, neighbour clause).

Usage: python -I verify_text_changes.py OLD.pdf NEW.pdf
"""
from __future__ import annotations

import difflib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import pci_clause_diff as P  # noqa: E402

CTX = 5


def streams(seg) -> dict[str, str]:
    """All clauses of one version, per column, concatenated in document order, spaces removed."""
    return {col: "".join(P._texts(seg, k, col).replace(" ", "") for k in seg) for col in ("req", "test", "guid")}


def main(old_pdf: str, new_pdf: str) -> list[dict]:
    so, sn = P.segment(old_pdf), P.segment(new_pdf)
    wo, wn = streams(so), streams(sn)
    out = []
    for row in P.compare(so, sn):
        for col in ("req", "test", "guid"):
            a, b = P._texts(so, row["clause"], col), P._texts(sn, row["clause"], col)
            if a.replace(" ", "") == b.replace(" ", ""):
                continue
            aw, bw = a.split(), b.split()
            for t, i1, i2, j1, j2 in difflib.SequenceMatcher(None, aw, bw, autojunk=False).get_opcodes():
                if t == "equal":
                    continue
                old_p = "".join(aw[max(0, i1 - CTX) : i2 + CTX])
                new_p = "".join(bw[max(0, j1 - CTX) : j2 + CTX])
                in_old_old, in_old_new = old_p in wo[col], old_p in wn[col]
                in_new_new, in_new_old = new_p in wn[col], new_p in wo[col]
                # An insertion has no old wording and a deletion no new wording: judge only the side that exists.
                ok_old = t == "insert" or (in_old_old and not in_old_new)
                ok_new = t == "delete" or (in_new_new and not in_new_old)
                verdict = "CONFIRMED" if ok_old and ok_new else "ARTIFACT"
                out.append(
                    {
                        "clause": row["clause"], "col": col, "verdict": verdict,
                        "old": " ".join(aw[i1:i2])[:160], "new": " ".join(bw[j1:j2])[:160],
                        "ctx": " ".join(aw[max(0, i1 - CTX) : i1])[-60:],
                    }
                )
    return out


if __name__ == "__main__":
    for r in main(sys.argv[1], sys.argv[2]):
        print(f'{r["verdict"]:9} {r["clause"]:10} {r["col"]:4} [{r["ctx"]}] "{r["old"]}" -> "{r["new"]}"')

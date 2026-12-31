"""Score change tables against the verified SP 800-171 gold with diffra's deterministic scorer.

usage (repo root):
  ../diffra/eval-harness/.venv/bin/python -I evaluation/tools/score_runs.py pilot            # 35 pilot workbooks, 5 architectures x 7 runs
  ../diffra/eval-harness/.venv/bin/python -I evaluation/tools/score_runs.py docsmind run1.xlsx run2.xlsx ...

Run with diffra's venv (it has the harness dependencies); DIFFRA_HARNESS overrides ../diffra/eval-harness. Prints mean and range per
architecture and writes evaluation/output/scores_<mode>.json. Removed rows carry no binding ("—"), as the client prompt defines it.
Rows that name no requirement id (front matter, appendices, chapter text) are real changes outside the gold's scope: they are not
scored, neither right nor wrong. Their number is reported as "outside".
"""

import glob
import json
import os
import re
import statistics as st
import sys
import warnings
from collections import defaultdict
from pathlib import Path

import openpyxl

warnings.filterwarnings("ignore")
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, os.environ.get("DIFFRA_HARNESS", str(ROOT.parent / "diffra" / "eval-harness")))
from harness.cli import _load_gold_standard
from harness.scoring import score_rows

GOLD = ROOT / "evaluation" / "data" / "NIST_SP800-171_r2_to_r3_GoldStandard.xlsx"
KEYS = ["precision", "recall", "f1", "nature_accuracy", "compliance_accuracy", "binding_accuracy",
        "normative_recall", "normative_precision", "normative_false", "duplicate", "unmatched", "fn", "consistency_violations", "outside_scope"]
BACKENDS = [("parallel_agents_httpx", "parallel_agents"), ("coa_single", "chain_of_agents_single"),
            ("column_pipeline", "column_pipeline"), ("single_pass", "single_pass")]


def gold_rows() -> list[dict]:
    return [{**r, "gt_row_id": f"g{i}"} for i, r in enumerate(_load_gold_standard(str(GOLD)))]


def read(path: str) -> list[dict]:
    wb = openpyxl.load_workbook(path, data_only=True)
    ws = wb["Changes"] if "Changes" in wb.sheetnames else wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    head = [str(x or "").lower() for x in rows[0]]

    def col(*names):
        for n in names:
            for i, h in enumerate(head):
                if h.startswith(n):
                    return i
        raise SystemExit(f"none of {names} in {head}")

    c, p, n = col("current clause", "clause (current)"), col("previous clause", "clause (previous)"), col("nature")
    k, b = col("compliance"), col("binding")
    return [{"row_id": str(i), "clause_current": r[c], "clause_previous": r[p], "nature_of_change": r[n],
             "compliance_requirement": r[k], "binding_status": r[b]} for i, r in enumerate(rows[1:])]


REQUIREMENT_ID = re.compile(r"\b0?3\.\d{1,2}\.\d{1,2}\b")


def score(path: str, gold: list[dict], docsmind: bool = False) -> dict:
    """The scorer's metrics on the rows that name a requirement."""
    rows = read(path)
    if docsmind:  # runs exported before docsmind wrote "—" on removed rows: the rule it now applies in code
        for r in rows:
            if str(r["nature_of_change"]).lower() == "removed":
                r["binding_status"] = "—"
    scored = [r for r in rows if REQUIREMENT_ID.search(f"{r['clause_current']} {r['clause_previous']}")]
    result = score_rows(scored, gold)
    metrics = result.metrics()
    # what a reader gets who filters the table to Normative: every such row, repeats included
    shown = sum(1 for r in result.rows if r.pred_binding == "normative")
    return {**metrics, "normative_precision": metrics["normative_found"] / shown if shown else None,
            "normative_false": shown - metrics["normative_found"], "outside_scope": len(rows) - len(scored)}


def backend(path: str) -> str:
    for key, name in BACKENDS:
        if key in path:
            return name
    return "chain_of_agents"


def main() -> None:
    mode, files = sys.argv[1], sys.argv[2:]
    gold = gold_rows()
    if mode == "pilot":
        files = sorted(glob.glob(str(ROOT / "evaluation/data/pilot_diffra/results/run_0*/*.xlsx")))
    groups: dict[str, list[dict]] = defaultdict(list)
    for f in files:
        groups["docsmind" if mode == "docsmind" else backend(f)].append(score(f, gold, docsmind=mode == "docsmind"))
    print(f"{'architecture':24s}{'runs':>5s}" + "".join(f"{k.replace('norm_recall_', 'nr_')[:11]:>13s}" for k in KEYS))
    for name, ms in sorted(groups.items(), key=lambda kv: -st.mean(m["precision"] for m in kv[1])):
        print(f"{name:24s}{len(ms):5d}" + "".join(f"{st.mean(m[k] for m in ms):13.3f}" for k in KEYS))
        print(f"{'  range':29s}" + "".join(f"{min(m[k] for m in ms):6.2f}-{max(m[k] for m in ms):.2f}" for k in KEYS))
    out = ROOT / "evaluation" / "output"
    out.mkdir(exist_ok=True)
    (out / f"scores_{mode}.json").write_text(json.dumps(groups, indent=1, default=str))


if __name__ == "__main__":
    main()

# Evaluation: working rules

This folder holds the evaluation of change-analysis architectures on **PCI DSS v4.0 → v4.0.1**. Read
[README.md](README.md) first: it defines the gold standard, the metrics and the tools.

## What the gold records
- **Deltas only.** `Compliance Requirement Delta` and `Binding Delta` describe what changed between v4.0 and v4.0.1, never the clause as a whole. This mirrors the prompts in `src/docsmind/agent/prompts.py` (`CHANGE_TABLE`, `DECIDER`).
- **Nature is judged from the text**, separately from the deltas. Wording only (terminology, grammar, cross-reference, alignment such as "retained" → "stored") is `Editorial`, also in requirement text. An Applicability Note sentence that sets what is acceptable or excluded is a requirement, so removing or changing it is `Modified` and `Normative`.
- **Editorial and Relocated rows are never normative**: Compliance `No change`, Binding `Unchanged`. The build asserts this.
- **Layout is not a change.** A note that only moved on the page, a different line break or a page-break shift is no change at all.
- **Source:** `changelog` rows come from the PCI SSC Summary of Changes; `text_analysis` rows were found by comparing the documents. Both are true changes.

## Editing the gold
1. Never edit `evaluation/data/PCI_DSS_v4.0_to_v4.0.1_GoldStandard.xlsx` by hand. Edit `tools/build_pci_gold.py` (`DELTA`, `DESC`, the artifact set) and rebuild: `.venv/bin/python -I evaluation/tools/build_pci_gold.py` from the repo root.
2. A decided row has `verify = False` in `DELTA`. `[VERIFY]` rows are highlighted orange.
3. Before recording a change, **look at the PDF text of both versions**. The clause diff can attribute text to the wrong clause at page breaks (12.6.3.1 showed a 5.4.1 paragraph as its own guidance change). Run `tools/verify_text_changes.py` and treat ARTIFACT results as unchanged.
4. Quote the old and new wording in the description. Say what stays unchanged when that matters.
5. When the user decides a row, apply exactly that decision and clean stale notes (a note must never contradict the row).

## Scoring
- Use `eval-harness score` (Code/diffra/eval-harness). It is deterministic; there is no LLM judge, no blinding, no Docker.
- Report Nature accuracy and the Binding metrics separately. Do not merge them into one score.
- One document pair: report mean and range over runs, no significance claims.

## Tooling
- Use `.venv/bin/python -I` (pymupdf, openpyxl). Import `pymupdf`, not the deprecated `fitz`.
- Keep scratch files out of the repo. Commits: one line, with a category (feat, fix, chore, docs), no co-author trailer.

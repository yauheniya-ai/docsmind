# Evaluation: working rules

This folder holds the evaluation of change-analysis architectures on **NIST SP 800-53 Rev 4 → Rev 5**. Read
[README.md](README.md) first: it defines the gold standard, the metrics and the tools.

## What the gold records
- **Deltas only.** `Compliance Requirement Delta` and `Binding Delta` describe what changed between Rev 4 and Rev 5, never the control as a whole. This mirrors the prompts in `src/docsmind/agent/prompts.py` (`CHANGE_TABLE`, `DECIDER`).
- **Nature is judged from the text**, separately from the deltas. Wording only (imperative mood, "information system" → "system", terminology, list structure) is `Editorial`, also in control text. A change of obligation (a new, dropped or changed parameter, selection, condition, qualifier or scope, or "privacy" added next to "security") is `Modified` and `Normative`.
- **Editorial and Relocated rows are never normative**: Compliance `No change`, Binding `Unchanged`.
- **Unchanged means identical text** (word similarity ≥ 0.97 after normalising Rev 5's mechanical rewording). The workbook's "no change" is not enough: reworded controls are `Editorial`, Source `text_analysis`.
- **Source:** `changelog` rows come from NIST's comparison workbook; `text_analysis` rows were found by comparing the two PDFs.

## Editing the gold
1. Never edit `evaluation/data/NIST_SP800-53_r4_to_r5_GoldStandard.xlsx` by hand. Edit `tools/build_nist_gold.py` (`MODIFIED`, `EDITORIAL`) and rebuild: `.venv/bin/python -I evaluation/tools/build_nist_gold.py` from the repo root.
2. **Read the Rev 4 and Rev 5 text of both controls before deciding.** The segmenter garbles long nested lists and page breaks (IA-5(2), AC-3(3)); the PDF text is the authority, not the similarity score.
3. **No language model creates or filters gold rows.** The models under evaluation must not shape the gold. Candidates come from the deterministic text diff; a human decides.
4. A `[VERIFY]` row (orange) is undecided. Put the decision in `MODIFIED` (one sentence in your own words, no copied NIST text) or `EDITORIAL`.
5. When the user decides a row, apply exactly that decision and keep similar rows consistent (for example every "adds privacy" row).

## Licence
NIST PDFs and the comparison workbook are public, but the workbook text was written by MITRE and the gold quotes it. For SP 800-171, `evaluation/data/` (NIST publications, gold, pilot results) may be committed; see `data/SOURCES.md`. Before committing, check new files for e-mail addresses and local paths (Excel stores them). The SP 800-53 material in the repo-root `data/` stays local.

## Scoring
- Use `eval-harness score` (Code/diffra/eval-harness). It is deterministic; there is no LLM judge, no blinding, no Docker.
- Report Nature accuracy and the Binding metrics separately. Do not merge them into one score.
- One document pair: report mean and range over runs, no significance claims.

## Tooling
- Use `.venv/bin/python -I` (pymupdf, openpyxl). Import `pymupdf`, not the deprecated `fitz`.
- Keep scratch files out of the repo. Commits: one line, with a category (feat, fix, chore, docs), no co-author trailer.

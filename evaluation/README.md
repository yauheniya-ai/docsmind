# Evaluation

Evaluation of agentic architectures for change analysis between versioned compliance documents.
One document pair, **NIST SP 800-53 Rev 4 → Rev 5** (control catalogues of about 460 and 490 pages), one gold
standard, and a deterministic scorer. There is no LLM judge: the gold lists every control, so every metric is
computed by code and costs nothing beyond the runs themselves.

## Pipeline

```
NIST.SP.800-53r4.pdf + NIST.SP.800-53r5.pdf (nist.gov, public) + sp800-53r4-to-r5-comparison-workbook.xlsx (csrc.nist.gov)
        │
        ├─ architectures (Code/diffra backends, Code/docsmind)  →  change table per run
        │       chunk_align · single_pass · parallel_agents · column_pipeline · chain_of_agents · docsmind
        │
        ▼
eval-harness (Code/diffra/eval-harness)   DuckDB store: runs, table_rows, cost, tokens, time
        │
        ▼
eval-harness score … --gold-standard evaluation/data/NIST_SP800-53_r4_to_r5_GoldStandard.xlsx
```

`eval-harness run` stores each run's rows; `eval-harness score` compares them with the gold (see
[`Code/diffra/eval-harness/harness/scoring.py`](../../diffra/eval-harness/harness/scoring.py)).

## Inputs (`data/`, git-ignored)

| File | What |
|---|---|
| `NIST.SP.800-53r4.pdf` | Rev 4, April 2013 with the 15 January 2014 updates (the withdrawn copy, 2021) |
| `NIST.SP.800-53r5.pdf` | Rev 5, September 2020. Later releases (5.1.1, 5.2.0) are **out of scope**: the comparison workbook and the gold refer to the 2020 text. |
| `sp800-53r4-to-r5-comparison-workbook.xlsx` | NIST's Rev 4 → Rev 5 comparison (prepared by MITRE for NIST): one row per Rev 5 control or enhancement, with change elements, details and a "more than editorial" flag |

The PDFs and the workbook are public NIST material; NIST publications are generally not protected by US
copyright, but check NIST's usage notice before redistributing, and note that the workbook's text was written by
MITRE. The gold quotes that workbook text in `Description of Change`, so the **gold stays local** (the `data/`
folder is git-ignored) until the reuse terms are confirmed. The tools contain no NIST text.

## Gold standard

File: `data/NIST_SP800-53_r4_to_r5_GoldStandard.xlsx` (sheet `GoldStandard`, 1,153 rows). It lists **every
control and control enhancement of Rev 5 plus the Rev 4 ones that were withdrawn or moved**, so unchanged
controls are rows too and false positives are measurable. Rev 4 controls that were already withdrawn in Rev 4
are left out (nothing to compare).

| Column | Meaning |
|---|---|
| Clause (Current) / (Previous) | Control id in Rev 5 / Rev 4, e.g. `AC-2(1)`. `-` where the control does not exist in that version: `New` rows have no Previous, `Removed` rows no Current. They differ for `Relocated` and for moved-and-rewritten rows (`SA-12(1)` → `SR-5`). |
| Nature of Change | `New`, `Removed`, `Modified`, `Editorial`, `Relocated`, `Unchanged`. Judged from the text, separately from the deltas: a change in wording only (imperative mood, "information system" → "system", terminology, list structure) is `Editorial`, also in control text. |
| Description of Change | What changed (the workbook's wording for changelog rows; a short own-words description for rows found by text analysis). |
| Compliance Requirement Delta | The **delta** only: what an implementer must now do differently. `No change` when no obligation changed. Empty for `Unchanged` rows. |
| Binding Delta | `Normative` (control statement, parameters, selections, baseline allocation), `Informative` (discussion, title), `Unchanged`. Rev 5 has no Recommended class. |
| Source | `changelog` (listed in the comparison workbook) or `text_analysis` (found by comparing the two PDFs: the workbook lists no change, or only wording, although the text differs in substance). |
| Notes | Provenance and open points. `[VERIFY]` marks a row awaiting review (highlighted orange). None remain. |

Rules the build applies (`tools/build_nist_gold.py`):

| Workbook | Nature | Compliance delta | Binding |
|---|---|---|---|
| new base control / enhancement | `New` | the new requirement | Normative |
| withdrawn, "Incorporated into …" | `Removed` | requirement withdrawn / merged | Normative |
| withdrawn, "Moved to X" | `Relocated` if the statement is ≥ 0.90 similar, else `Modified` (moved and rewritten). The withdrawn row and the new row X are merged into one. | `No change` / the rewrite | Unchanged / Normative |
| "more than editorial" = Y, text, parameter or baseline change | `Modified` | the change | Normative |
| Y, title or discussion only | `Modified` | `No change` | Informative |
| N with listed changes | `Editorial` | `No change` | Unchanged |
| N, no change listed, but the text differs (word similarity < 0.97) | `Editorial`, Source `text_analysis` | `No change` | Unchanged |
| N, identical text | `Unchanged` | empty | empty |

- **Editorial and Relocated rows never carry a delta** (editorial changes cannot be normative).
- **Adding "privacy" to a statement, adding or dropping a qualifier, condition, selection or named object is a change of obligation** (`Modified`); restating the same obligation is not.
- The workbook is trusted for `New`, `Removed` and `Modified` rows. The independent text check covers the rows where the workbook says "wording only" or lists nothing; 129 of those rows were read against both PDFs and decided by hand, 29 turned out to be real changes (for example IR-3, CA-8(2), AC-9, AC-23). The workbook's `Modified` rows with near-identical statements (15) were checked too: each has a documented text change.

Counts: New 233, Modified 398, Editorial 376, Removed 54, Relocated 6, Unchanged 86; 989 rows from the changelog,
164 from text analysis.

### How the gold is built and checked

| Tool (`tools/`) | Purpose |
|---|---|
| `nist_control_diff.py` | Segments both PDFs into controls (`id`, `title`, `statement`, `discussion`), normalises the mechanical Rev 5 rewording and measures word-level similarity. Known limit: long nested lists and page breaks can garble a statement (seen on IA-5(2), AC-3(3)); read the PDF text when a similarity looks wrong. |
| `build_nist_gold.py` | Maps the workbook to the gold by the rules above, merges moved controls, applies the hand-checked decisions (`MODIFIED`, `EDITORIAL`) and writes the xlsx. |

Run `.venv/bin/python -I evaluation/tools/build_nist_gold.py` from the repo root to rebuild. **Do not edit the xlsx by hand**: the next rebuild overwrites
it. Change the script and rebuild. A row decided by hand goes into `MODIFIED` (with the change in own words) or `EDITORIAL`; the text check is
deterministic and uses **no language model**, so the gold does not depend on the models under evaluation.

Known limits: the thresholds (0.97 unchanged, 0.90 relocated) are our choice; the `Modified` rows from the workbook were not all re-read against the PDFs.

## Metrics

Per run, from `eval-harness score`. A predicted row is matched to a gold row by clause key (clause_current,
then clause_previous; `AC-2(1) Account Management | …` → `ac-2(1)`).

| Predicted row | Status |
|---|---|
| matched to a changed gold row (first time) | **TP** |
| matched to a gold row listed `Unchanged` | **overcall** (false positive) |
| no gold row with that key | **unmatched** (false positive: invented or wrongly keyed) |
| matched again to an already found gold row | duplicate (reported, not a false positive) |
| changed gold row without a TP | **FN** |

- **Detection:** precision, recall, F1 over TP, FP (overcall + unmatched), FN.
- **Nature accuracy:** predicted Nature equals gold Nature, on TP.
- **Compliance delta accuracy:** a compliance requirement delta is present exactly when the gold has one, on TP.
- **Binding accuracy:** predicted Binding equals the gold Binding Delta, on TP.
- **Normative-change recall (headline binding metric):** of the gold rows whose Binding Delta is `Normative`, the share that was found **and** labelled `normative`.
- **Consistency:** number of predicted editorial or relocated rows that carry a `normative` binding (must be 0).

Also reported per run, from the harness store: cost, tokens, elapsed time.

## Statistics

One document pair means no significance claims across documents. Report, per architecture, the mean and the
range over the repeated runs (seven per architecture in the current design), with each run listed. Do not
report p-values or confidence intervals for differences between architectures from this pair; say so.

## Where things run

- **Architectures:** the diffra backends run in Docker (`docker compose up -d` in `Code/diffra`); `eval-harness run` calls them over HTTP. docsmind runs as in production.
- **Scoring and gold tools:** plain Python on the host (`uv run eval-harness score …`, `tools/*.py`). They need no container, no network and no API key.

## Open items

- Load docsmind exports (columns Current clause (A) … Binding) into the harness store so they are scored like the other architectures.
- Update the study chapters (dataset, gold, metrics) to NIST SP 800-53. The clause normalisation in `05_experimental_setup.tex` (exactly three numeric parts) does not fit control ids such as `AC-2(1)`.
- Confirm the reuse terms of the comparison workbook before publishing any part of the gold.

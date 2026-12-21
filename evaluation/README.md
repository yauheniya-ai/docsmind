# Evaluation

Evaluation of agentic architectures for change analysis between versioned compliance documents.
One document pair, **PCI DSS v4.0 → v4.0.1** (three-column PDFs of about 350 pages each), one gold
standard, and a deterministic scorer. There is no LLM judge: the gold lists every clause, so every
metric is computed by code and costs nothing beyond the runs themselves.

## Pipeline

```
PCI-DSS-v4_0.pdf + PCI-DSS-v4_0_1.pdf (downloaded from PCI SSC, not in the repo)
        │
        ├─ architectures (Code/diffra backends, Code/docsmind)  →  change table per run
        │       chunk_align · single_pass · parallel_agents · column_pipeline · chain_of_agents · docsmind
        │
        ▼
eval-harness (Code/diffra/eval-harness)   DuckDB store: runs, table_rows, cost, tokens, time
        │
        ▼
eval-harness score … --gold-standard evaluation/data/PCI_DSS_v4.0_to_v4.0.1_GoldStandard.xlsx
```

`eval-harness run` stores each run's rows; `eval-harness score` compares them with the gold (see
[`Code/diffra/eval-harness/harness/scoring.py`](../../diffra/eval-harness/harness/scoring.py)).

## Gold standard

File: `data/PCI_DSS_v4.0_to_v4.0.1_GoldStandard.xlsx` (sheet `GoldStandard`, 386 rows). **Local only, not in the repository**: the descriptions quote PCI SSC text, so the file and `tools/build_pci_gold.py` (which holds the same text) stay untracked until PCI SSC has answered our permission request. It was derived from PCI DSS v4.0 and v4.0.1 and the PCI SSC Summary of Changes; those PDFs are PCI SSC documents and are **not** redistributed here (download them from pcisecuritystandards.org). It lists
**every clause** of the document pair, so unchanged clauses are rows too and false positives are measurable.

| Column | Meaning |
|---|---|
| Clause (Current) / (Previous) | Clause key in v4.0.1 / v4.0. They differ only for the relocated row (A3.3.1.2 → A3.3.1.1). Introductory sections are `Section N – Title` (Sections 1 to 14; Section 15 is the requirements and appendices below), overviews `Requirement N – General`, appendices `Appendix A1`, `Appendix B`, … |
| Nature of Change | One of `Modified`, `Editorial`, `Relocated`, `Unchanged` (the pair has no `New` or `Removed` clauses). Judged from the text: a change in wording only (terminology, grammar, cross-reference, alignment) is `Editorial`, also in requirement text. |
| Description of Change | What changed, with the old and new wording quoted. |
| Compliance Requirement Delta | The **delta** only: what an assessed entity must now do differently, or what is now only recommended. `No change` when no obligation or recommendation changed. Empty for `Unchanged` rows. |
| Binding Delta | The binding class of the content that carries that delta: `Normative` (requirement, testing procedure, Applicability Note, Customized Approach Objective), `Recommended` (Good Practice), `Informative` (Purpose, Definitions, Examples, Further Information, Overview, explanatory appendices), `Unchanged`. If the class itself shifted, the strongest side is used and the shift is spelled out in the delta text. |
| Source | `changelog` (listed in the PCI SSC Summary of Changes) or `text_analysis` (found by comparing the two documents; the Summary says it does not detail all revisions). |
| Notes | Provenance and open points. `[VERIFY]` marks a row still awaiting review (highlighted orange). |

Rules that the build enforces:
- **Editorial and Relocated rows never carry a delta**: Compliance `No change`, Binding `Unchanged`. An editorial change cannot be normative (client requirement).
- Nature, Compliance Requirement Delta and Binding Delta are judged separately. A `Modified` row can be `Informative` with `No change` (new explanatory content only).

Counts: Modified 57, Editorial 47, Relocated 1, Unchanged 281; 54 rows from the changelog, 332 from text analysis.

### How the gold is built and checked

| Tool (`tools/`) | Purpose |
|---|---|
| `pci_clause_diff.py` | Segments both PDFs into clauses (three columns, overviews, Appendix A–G) and diffs them word by word. |
| `verify_text_changes.py` | Checks every word-level change against the whole document text. A change is an ARTIFACT when the old wording still occurs in v4.0.1 (or the new wording already in v4.0): the text is unchanged and the segmentation moved it across a page break or into a neighbouring clause. |
| `build_pci_gold.py` | Assembles the gold from the original changelog gold, the reviewed text-analysis candidates (internal working file `data/PCI_text_analysis_candidates_v2.xlsx` in the repo root) and the diff. All hand judgements (`DELTA`, `DESC`, the artifact set) are in this file. |

Run `python -I tools/build_pci_gold.py` to rebuild (inputs: the two PDFs and the internal working files in the repo's `data/`; output: `evaluation/data/`). **Do not edit the xlsx by hand**: the next
rebuild overwrites it. Change the script, rebuild, and mark decided rows by removing `[VERIFY]`.

Known limits: Unchanged rows rest on the clause segmentation (spot-checked, not exhaustively verified
against page images); Appendix G glossary
changes beyond the four listed in the changelog are only recorded in the sheet `Glossary review`.

## Metrics

Per run, from `eval-harness score`. A predicted row is matched to a gold row by clause key (clause_current,
then clause_previous; `4.2.1. Title` → `4.2.1`).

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

The earlier plan (LLM judge in a Docker sandbox, blinded architecture and model codes, a second NIST gold, a
judge-validation sample) is dropped, and its files are deleted: the scorer is deterministic and the gold is
complete. A container for the scoring step can be added if you want an isolated, pinned environment.

## Open items

- Load docsmind exports (columns Current clause (A) … Binding) into the harness store so they are scored like the other architectures.
- Update the study chapters (dataset, gold, metrics) to PCI DSS and the new metrics. The clause normalisation in `05_experimental_setup.tex` (exactly three numeric parts) does not fit PCI keys such as `A3.3.1.1` or `Requirement 3 – General`.

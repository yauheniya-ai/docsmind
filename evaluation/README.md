# Evaluation package

Evaluation of agentic architectures for extracting changes between versioned
documents. Every architecture is run with several language models, two runs per combination.
The evaluation treats everything as a **black box**: it sees only the Excel outputs, the gold
standard, and the two original document versions. Architectures and models are **blinded**
and appear only as random codes. An LLM judge (Claude Code, in a Docker sandbox) matches
predictions to the gold standard; all statistics are computed by scripts from the saved
judgments.

## Design
Architectures x models x 2 runs. Currently <N> architectures and <M> models (a further
open-weights model and a further architecture are planned). Marginal results per architecture
and per model use complete cells only; incomplete cells are listed in `output/INVENTORY.md`.

## Repository layout
```
README.md              this file
CLAUDE.md              evaluation protocol and rules given to the judge
settings.json          tool permissions for the judge
PROGRESS_template.md   resumable checklist for unattended runs
run_evaluation.sh      unattended runner with automatic resume
Dockerfile             sandbox image (Python + Claude Code)
run_docker.sh          sandbox launcher (Docker Desktop, macOS)
pyproject.toml         Python dependencies (managed with uv)
uv.lock                exact dependency versions (create with `uv lock`, commit it)
scripts/               reviewed analysis code (metrics, plots)
tools/                 host-side helpers: blind.py (blinding), unblind.py (after the run)
data/
  source_docs/         both versions of every document (public)
  gold/                gold standard
  results/<arch>/<model>/<run>.xlsx   blinded runs (random codes)
output/                judgments, tables, figures, results summary (the published results)
```
Architecture code is not part of this package. Only the architecture released with the
paper is published separately: <link>.

## Quick start
```bash
uv lock                   # once, on the host (brew install uv): pins dependencies
./run_docker.sh build     # once
./run_docker.sh login     # once: /login, finish SSO in the browser, paste the code, /exit
./run_docker.sh start     # unattended run in the background
./run_docker.sh logs      # follow progress
```

## Blinding
Raw exports contain real architecture and model names, so they and the key stay **outside**
this folder (for example `~/docsmind-private/`). The Docker container mounts only this folder.
Raw layout: one folder per architecture, one subfolder per model, the Excel runs inside.
```
~/docsmind-private/raw/<architecture>/<model>/run1.xlsx, run2.xlsx
```
```bash
uv run python tools/blind.py ~/docsmind-private/raw ~/docsmind-private/blinding_key.csv \
    --columns doc_pair,clause_ref,change_type,old_text,new_text,summary
```
This writes `data/results/<arch_code>/<model_code>/<run_id>.xlsx` with random codes
(`a_xxxx`, `m_xxxx`, `r_xxxxxx`), normalized column order and no original file metadata, and
records the mapping in the private key. A model keeps the same code in every architecture.
Re-running only processes new files. The judge is told never to infer identities, but output
style can still hint at an architecture or model, so describe the design as "blinded to
architecture and model labels", not as fully blind.

After the run, `uv run python tools/unblind.py ~/docsmind-private/blinding_key.csv` writes
tables with real names to `unblinded/`. Publish the key with the final release, together with
the exact model identifiers, versions, dates and decoding settings.

## Extending the study
- **New architecture:** put its raw exports in `raw/<new_architecture>/<model>/` for every
  model, then run `blind.py` and `./run_docker.sh start`.
- **New model:** put its raw exports in `raw/<architecture>/<new_model>/` for every
  architecture, then run `blind.py` and `./run_docker.sh start`.

Judging is cached per (prediction, gold change) pair, so only new content is judged and
identical predictions always get identical verdicts. All tables, figures and significance
tests are recomputed over everything, and a small anchor set is re-judged to check for judge
drift. If a gold entry is corrected, only the affected pairs are re-judged. Commit the
updated `output/`.

## Outputs
- `output/cache/pair_verdicts.jsonl`: every LLM verdict with rationale (the audit trail)
- `output/judgments/`: per-run assignments derived from the cache
- `output/tables/`: results as `.xlsx`, `.csv`, `.tex` (architecture effect, model effect,
  robustness across models, interaction, per-cell results)
- `output/figures/`: figures as PDF and PNG
- `output/RESULTS_SUMMARY.md`: what the authors use to write the paper
- `output/judge_environment.txt`: Claude Code and library versions of each run

## Reproducibility
- The LLM judging step is not fully deterministic, so all judgments are published.
- Given the saved judgments, every number is recomputed deterministically by the scripts in
  `scripts/`, without any LLM.
- Judge validity: a human-labeled sample (`output/validation/`) is reported in the paper.

## Sandbox and security
The judge runs in a container with the project mounted read-only. Only `output/` and `logs/`
are writable. The container drops all Linux capabilities, runs as a non-root user, and has
no Docker socket or host credentials. Review generated files before executing them on the
host.


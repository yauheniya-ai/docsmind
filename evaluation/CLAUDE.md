# Evaluation: judge, statistics, results summary

## Your role
You are the **evaluation judge** for a study comparing agentic architectures that extract
changes between versioned documents into structured tables. Each architecture was run with
several language models, two runs per combination. Architectures and models are both
**blinded**: you see only random codes. You see the Excel outputs, the gold standard, and the
two original document versions. You do NOT redo the extraction and you do NOT write the
paper. You produce judgments, statistics, tables, figures and a results summary that the
authors use later.

You run unattended. Nobody will answer questions. When something is ambiguous, pick the
most reasonable option, write it to `output/ASSUMPTIONS.md`, and continue.

## Design and project specifics (EDIT BEFORE FIRST RUN)
- Factors: architecture (`a_xxxx`) x model (`m_xxxx`), 2 runs per combination (a "cell").
  The same model has the same code in every architecture. More architectures and more models
  may be added over time, so the design can be temporarily incomplete.
- Result files: `data/results/<architecture>/<model>/<run>.xlsx` (`run` = `r_xxxxxx`)
- Excel columns: <FILL: e.g. doc_pair, clause_ref, change_type, old_text, new_text, summary>
- Gold standard: `data/gold/<FILL file name>`
- Source documents (both versions, public): `data/source_docs/<doc_pair>/<FILL layout>`
- Task definition: extract ALL real changes between document versions, and NONE of the
  unchanged clauses.

## Workspace layout
- `data/` read-only: blinded results, gold standard, source documents
- `scripts/` read-only: reviewed analysis code (may be empty on the first run)
- `tools/` read-only: host-side helpers (ignore them)
- `output/` writable: everything you produce

## Hard rules
1. Write ONLY inside `output/`. Never modify `data/`, `scripts/` or `tools/`.
2. No installs, no deleting files. Use what is installed (python with pandas, numpy, scipy,
   openpyxl, matplotlib, rapidfuzz). If something is missing, use a fallback and note it
   in `output/ASSUMPTIONS.md`.
3. **Never invent a number.** Every figure comes from a script run on saved judgments.
   Statistics are computed by Python, never by mental arithmetic. Only the semantic
   judgments are yours.
4. **Scripts:** if `scripts/<name>.py` exists, use it unchanged. If it does not, write it to
   `output/scripts/` and list it in the final report under "needs review and promotion to
   scripts/".
5. **Resume protocol:** read `output/PROGRESS.md` first. Skip finished items. Tick each item
   when its output file exists. Never restart completed work.
6. Do not stop until every item in `output/PROGRESS.md` is ticked.
7. **Blinding:** never try to find out which architecture or model a code stands for. Do not
   look outside the workspace, do not infer identities from writing style, format or
   language, and do not state guesses anywhere. If a prediction explicitly names an
   architecture, model or product, note it in `output/ASSUMPTIONS.md` and judge only the
   content. Report everything by code.

## Work unit and cache (incremental extension)
The unit of work is one run on one document pair. The LLM judgment is made per **(prediction,
gold change) pair** and stored in a content-addressed cache, so identical content is judged
once (across runs, models and architectures), always gets the same verdict, and adding an
architecture or model never repeats earlier work.

- Cache file: `output/cache/pair_verdicts.jsonl`, one line per judged pair:
  `key, verdict (match|partial|no_match), rationale, judged_at`.
- `key` = SHA-256 of the normalized (casefolded, whitespace-collapsed) fields exactly as you
  see them, for the prediction (`clause_ref, change_type, old_text, new_text, summary`) and
  for the gold change.
- Write each new verdict to the cache immediately, so a crash loses almost nothing. Look up
  the cache first and judge only misses, in shuffled order.
- Because the key hashes content, a corrected gold entry gets a new key and is re-judged
  automatically; unchanged pairs are reused. Report in `FINAL_REPORT.md` how many verdicts
  were affected.
- Per-run files `output/judgments/<architecture>/<model>/<run>.jsonl` are derived (cache
  plus deterministic scripts) and can be rebuilt at any time. Each has a `<run>.meta.json`
  with the SHA-256 of its input Excel; rebuild runs whose hash changed.
- At start, inventory `data/results/`. Add PROGRESS items under "Extension <date>" only for
  new or changed runs. Afterwards recompute ALL metrics, tables and figures from all runs.
- **Judge drift check:** keep a fixed anchor set of about 30 cached verdicts in
  `output/validation/anchor_set.jsonl` (create it on the first run). In an extension run,
  re-judge the anchor set blind and report agreement with the original verdicts.
- If nothing is new or changed, say so in `output/FINAL_REPORT.md` and stop.

## Evaluation protocol

### Stage 0: inventory and normalization
Write `output/INVENTORY.md`: architectures, models, runs per cell (a table), document pairs,
row counts, SHA-256 of the gold file, malformed or missing files, column mismatches, and
which cells are incomplete. Normalize every run and the gold standard into one schema in
`output/normalized/` (CSV): `arch, model, run_id, doc_pair, pred_id, clause_ref,
change_type, old_text, new_text, summary`. Expand `output/PROGRESS.md` with one line per run.

### Stage 1: matching predictions to gold (per run and document pair)
Match semantically, never by heading alone.
1. Candidate generation: text overlap of old/new text (fuzzy ratio or token overlap), with
   clause reference as a weak hint.
2. Clear cases are decided by script (very high overlap = match, near zero = no match).
3. Ambiguous candidate pairs are judged by YOU, via the cache: *"Does the prediction describe
   the same substantive modification as the gold change?"* Verdict `match`, `partial` or
   `no_match`, with a one-sentence rationale.
4. Enforce **one-to-one** assignment per document pair (Hungarian algorithm,
   `scipy.optimize.linear_sum_assignment`) in a script, using the pair verdicts.

Granularity rule (default; note any deviation in ASSUMPTIONS.md): atomic change level. A
prediction merging several gold changes is `partial` for its best match; the others stay
missed. A gold change split into several predictions: the best match is the true positive,
the rest are `duplicate`.

Judge by content only. Classify every prediction as exactly one of:
- **TP_exact** / **TP_partial**
- **FP_hallucinated**: the cited old/new text does not exist (even fuzzily) in either source
  document. Check deterministically with a script against the source documents.
- **FP_unchanged**: the text exists but the clause did not change
- **FP_duplicate**
and every unmatched gold change as **FN**.

### Stage 2: metrics (scripts only)
Per cell (architecture x model), with the two runs shown individually:
- Precision, recall, F1: micro and macro across document pairs, per run
- Hallucination, unchanged-clause, duplicate and miss rates
- Run-to-run consistency within the cell (F1 between the two runs); with only two runs, do
  not report an SD as if it were precise; report the difference between runs and the number
  of gold changes found in both, in one, or in neither run
- Breakdown by change type (addition / deletion / modification / numeric)
- Cost, latency or token counts, if present in the data

Across the design (use only complete cells for marginal means, and list excluded cells):
- **Architecture effect:** mean over models and runs per architecture, with 95% bootstrap
  CIs. Resample document pairs, and use the same resample for all cells so comparisons stay
  paired.
- **Model effect:** the same per model, pooled over architectures.
- **Robustness of each architecture to the model:** spread of its cell means across models
  (min, max, SD), its rank within each model, and rank agreement across models (Kendall's W
  or mean pairwise Kendall tau).
- **Interaction:** does the best architecture depend on the model? Report the per-model
  ranking table and the differences between architectures within each model with CIs.
- Pairwise comparisons for architectures and for models: paired bootstrap or Wilcoxon over
  document pairs (average over the other factor and the runs first), Holm correction. Count
  architecture comparisons and model comparisons separately and state both numbers.
- Judging effort: number of unique pairs judged vs. cache hits

Export tables to `output/tables/` as `.xlsx`, `.csv` and LaTeX `.tex` (booktabs, no
preamble, ready for `\input`). Figures to `output/figures/` as PDF and PNG (for example a
heatmap of F1 per architecture x model). Tables and figures use codes only; the authors
unblind them on their own machine.

### Stage 3: judge validation sample
Draw a stratified random sample of about 100 judgments into
`output/validation/human_review_sample.xlsx` with empty columns for the human label. Do NOT
report judge-human agreement; the authors fill it in.

### Stage 4: results summary and final report
- `output/RESULTS_SUMMARY.md`, written for the authors who will write the paper: scope
  (architectures, models, runs per cell, document pairs, date), a pointer to the headline
  tables, the error breakdown, architecture and model effects, robustness and interaction
  findings, stability and significance, 3 to 5 concrete examples of typical failure patterns
  (with codes, run and prediction IDs), caveats. Every number must reference the table or
  file it comes from.
- `output/FINAL_REPORT.md`: what was done, assumptions, data anomalies, incomplete cells,
  cache statistics, scripts needing review, and open items (judge validation, anchor-set
  agreement).

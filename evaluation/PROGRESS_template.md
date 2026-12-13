# Progress

Rules: tick an item only when its output file exists on disk. After Stage 0, expand
Stage 1 with one line per run (architecture / model / run). Never remove items. In later
extension runs, add a section "Extension <date>" with items for new or changed runs only.

## Stage 0: inventory and normalization
- [ ] Inventory all data (incl. cell table), write output/INVENTORY.md
- [ ] Normalize gold standard to output/normalized/
- [ ] Normalize all runs to output/normalized/
- [ ] Expand this checklist (one line per run in Stage 1)

## Stage 1: matching and judgments
- [ ] Build candidate pairs for all runs; auto-decide the clear ones
- [ ] Judge uncached ambiguous pairs (written to output/cache/pair_verdicts.jsonl)
- [ ] Assign and classify per run (expand: architecture / model / run, one line each)

## Stage 2: metrics
- [ ] Write or locate metrics script (scripts/ first, else output/scripts/)
- [ ] Per-run and per-cell tables exported (xlsx, csv, tex)
- [ ] Architecture effect, model effect, robustness and interaction tables done
- [ ] Consistency within cells, significance tests (Holm) done
- [ ] Figures created (incl. architecture x model heatmap)

## Stage 3: judge validation
- [ ] output/validation/human_review_sample.xlsx created
- [ ] output/validation/anchor_set.jsonl created (first run) or re-judged (extension run)

## Stage 4: summary
- [ ] output/RESULTS_SUMMARY.md written
- [ ] output/FINAL_REPORT.md written

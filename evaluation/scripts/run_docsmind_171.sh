#!/bin/zsh
# One fresh docsmind diff on SP 800-171 r2 -> r3 for the study.   usage (repo root): evaluation/scripts/run_docsmind_171.sh N
# Needs both PDFs ingested (collection NIST, labels r2 and r3), embedded, and the local Postgres running.
#  - web search is off: otherwise the changelog step could look up NIST's own change list online
#  - DOCSMIND_CHANGE_VERIFY_ALL=true: every row is verified, not only the compliance-relevant ones
#  - an earlier analysis of the pair (either direction) is marked superseded, so each run starts from scratch
#  - r2 is passed first; the version check swaps them. The run fails if the result is not r3 against r2 as two versions
#  - scan output limit 128K (default 32K): deepseek's reasoning tokens count against it and cut every call off
# The log lines are time-stamped (docsmind itself prints no times).
# Output: evaluation/data/docsmind_runs/runN.xlsx, runN.log, runN.time (git-ignored: it quotes NIST text).
cd "$(dirname "$0")/../.." || exit 1
export PATH=$PWD/.venv/bin:$PATH PGPASSWORD=${PGPASSWORD:-docsmind}
OUT=evaluation/data/docsmind_runs; mkdir -p $OUT
PSQL() { docker exec docsmind-postgres psql -U docsmind docsmind -qAt "$@"; }  # host psql has hung on this machine
id() { PSQL -c "select dv.id from document_versions dv join documents d on d.id=dv.document_id where dv.label='$1' and d.title like '%800-171%' order by dv.created_at desc limit 1"; }
R2=$(id r2); R3=$(id r3)
[ -n "$R2" ] && [ -n "$R3" ] || { echo "r2/r3 not ingested"; exit 1; }
PSQL -c "update change_analyses set status='superseded' where status<>'superseded' and current_version_id in ('$R2','$R3') and previous_version_id in ('$R2','$R3')"
S=$(date +%s)
DOCSMIND_WEB_SEARCH_API_KEY= DOCSMIND_CHANGE_VERIFY_ALL=true DOCSMIND_CHANGE_SCAN_MAX_OUTPUT_TOKENS=128000 caffeinate -dimsu docsmind diff $R2 $R3 --xlsx $OUT/run$1.xlsx 2>&1 \
  | perl -MPOSIX -ne 'BEGIN{$|=1} print strftime("%H:%M:%S ", localtime), $_' > $OUT/run$1.log
echo "exit=${pipestatus[1]} seconds=$(( $(date +%s)-S ))" > $OUT/run$1.time
CHECK=$(PSQL -c "select current_version_id='$R3' and mode<>'changelog' from change_analyses order by created_at desc limit 1")
[ "$CHECK" = t ] || { echo "wrong direction or mode"; sed -i '' 's/^exit=0 /exit=wrong-comparison /' $OUT/run$1.time; exit 1; }

#!/usr/bin/env bash
# Runs the evaluation unattended. Re-launches Claude until output/PROGRESS.md has no open items.
#   On the host:  nohup bash run_evaluation.sh > logs/run.log 2>&1 &
#   In Docker:    ./run_docker.sh start   (sets PERMISSION_ARGS and runs this script in the container)
set -uo pipefail
cd "$(dirname "$0")"

MAX_ATTEMPTS="${MAX_ATTEMPTS:-6}"      # restarts if a run ends early
MAX_TURNS="${MAX_TURNS:-400}"          # per attempt
MAX_BUDGET_USD="${MAX_BUDGET_USD:-30}" # per attempt
# Host default: only allowlisted tools. Docker sets --dangerously-skip-permissions (deny rules still apply).
PERMISSION_ARGS="${PERMISSION_ARGS:---permission-mode dontAsk}"

mkdir -p logs output
# Record the judge environment of every run (detects judge drift across extensions)
{ date '+%F %T'; claude --version; python --version; uv --version; echo; } >> output/judge_environment.txt 2>&1 || true

# Settings: user-level inside Docker (CLAUDE_CONFIG_DIR), project-level on the host
if [ -n "${CLAUDE_CONFIG_DIR:-}" ]; then
  mkdir -p "$CLAUDE_CONFIG_DIR"
  cp -f settings.json "$CLAUDE_CONFIG_DIR/settings.json"
else
  mkdir -p .claude
  [ -f .claude/settings.json ] || cp settings.json .claude/settings.json
fi

[ -f output/PROGRESS.md ] || cp PROGRESS_template.md output/PROGRESS.md

# Extra protection of inputs on the host (harmless no-op on a read-only mount)
chmod -R a-w data repos 2>/dev/null || true

PROMPT="Follow CLAUDE.md. Read output/PROGRESS.md first and continue from the first unticked item. Skip finished work. Tick items as you finish them. Stop only when every item is ticked. If result files are new or changed since the last run, add items for them to PROGRESS.md and process only those."

# Keep the machine awake on macOS (host runs only); ignored elsewhere
KEEP_AWAKE=""
command -v caffeinate >/dev/null 2>&1 && KEEP_AWAKE="caffeinate -i"

for i in $(seq 1 "$MAX_ATTEMPTS"); do
  echo "$(date '+%F %T') attempt $i of $MAX_ATTEMPTS"
  # shellcheck disable=SC2086
  $KEEP_AWAKE claude -p "$PROMPT" \
    $PERMISSION_ARGS \
    --max-turns "$MAX_TURNS" \
    --max-budget-usd "$MAX_BUDGET_USD" \
    --output-format json \
    > "logs/attempt_$i.json" 2> "logs/attempt_$i.err" || true

  if ! grep -q '^- \[ \]' output/PROGRESS.md; then
    echo "$(date '+%F %T') all items ticked, done."
    exit 0
  fi
done

echo "$(date '+%F %T') stopped after $MAX_ATTEMPTS attempts, open items remain in output/PROGRESS.md"
exit 1

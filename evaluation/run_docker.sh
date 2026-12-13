#!/usr/bin/env bash
# Sandbox launcher for Docker Desktop (macOS).
#   ./run_docker.sh build   build the image (once)
#   ./run_docker.sh login   one-time interactive login (SSO), stored in a Docker volume
#   ./run_docker.sh start   start the unattended evaluation in the background
#   ./run_docker.sh logs    follow the run log
#   ./run_docker.sh stop    stop and remove the run container
#   ./run_docker.sh shell   open a shell in the sandbox (for inspection)
set -euo pipefail
cd "$(dirname "$0")"

IMAGE="${IMAGE:-evaluation}"
NAME="${NAME:-evaluation-run}"
VOLUME="${VOLUME:-evaluation-claude-config}"

# The whole project is mounted READ-ONLY. Only output/ and logs/ are writable.
mounts=(
  -v "$PWD:/workspace:ro"
  -v "$PWD/output:/workspace/output"
  -v "$PWD/logs:/workspace/logs"
  -v "$VOLUME:/home/claude/.claude-data"
)
hardening=(--cap-drop ALL --security-opt no-new-privileges --pids-limit 512)

mkdir -p output logs

case "${1:-}" in
  build)
    docker build -t "$IMAGE" .
    ;;
  login)
    echo "Inside Claude, type /login, finish SSO in your browser, paste the code, then /exit."
    docker run --rm -it "${hardening[@]}" "${mounts[@]}" -w /workspace "$IMAGE" claude
    ;;
  start)
    # MAX_TURNS, MAX_BUDGET_USD, MAX_ATTEMPTS are passed on only if set on the host
    env_args=(-e "PERMISSION_ARGS=--dangerously-skip-permissions" -e MAX_TURNS -e MAX_BUDGET_USD -e MAX_ATTEMPTS)
    if [ -n "${CLAUDE_CODE_OAUTH_TOKEN:-}" ]; then
      env_args+=(-e CLAUDE_CODE_OAUTH_TOKEN)
    fi
    docker run -d --name "$NAME" "${hardening[@]}" "${mounts[@]}" "${env_args[@]}" \
      -w /workspace "$IMAGE" bash run_evaluation.sh
    echo "Started. Follow with: ./run_docker.sh logs"
    ;;
  logs)
    docker logs -f "$NAME"
    ;;
  stop)
    docker stop "$NAME" && docker rm "$NAME"
    ;;
  shell)
    docker run --rm -it "${hardening[@]}" "${mounts[@]}" -w /workspace "$IMAGE" bash
    ;;
  *)
    sed -n '2,9p' "$0"
    exit 1
    ;;
esac

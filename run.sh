#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export FACTORY_HOME="${FACTORY_HOME:-$PWD/out}" PYTHONDONTWRITEBYTECODE=1
mkdir -p "$FACTORY_HOME/work" "$FACTORY_HOME/logs" "$FACTORY_HOME/data"
export FACTORY_HOME="$(cd "$FACTORY_HOME" && pwd)"
export PHYS_REPO="${PHYS_REPO:-$PWD/upstream/physlib}"
case "${1:-run}" in
  status) exec python3 src/control.py status ;;
  pause) touch "$FACTORY_HOME/work/pause"; echo "Draining active modules, then checkpointing";exit ;;
  start|background)
    exec python3 src/control.py start ;;
  run|resume) exec python3 -u src/control.py run ;;
  verify) exec python3 src/review.py "$FACTORY_HOME" ;;
  *) echo 'bash run.sh [run|start|pause|resume|status|verify]' >&2; exit 2;;
esac

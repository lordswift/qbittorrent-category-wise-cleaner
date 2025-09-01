#!/usr/bin/env bash
set -Eeuo pipefail

BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
VENV="${BASE_DIR}/qbt-env"
PY="${VENV}/bin/python3"
SCRIPT="${BASE_DIR}/src/qbt_cleaner/qbt_category_cleaner.py"

# Optional log directory
LOG_DIR="${BASE_DIR}/logs"
mkdir -p "$LOG_DIR"

if [[ ! -x "$PY" ]]; then
  echo "Python not found in venv. Run: bash setup_venv.sh" >&2
  exit 1
fi

export PYTHONUNBUFFERED=1

# Load .env if present for local runs (cron passes environment via file as well)
if [[ -f "${BASE_DIR}/.env" ]]; then
  # Export each non-comment line
  set -a
  # shellcheck disable=SC1090
  source "${BASE_DIR}/.env"
  set +a
fi

exec "$PY" "$SCRIPT" "$@" >> "${LOG_DIR}/run.log" 2>&1

#!/usr/bin/env bash
set -Eeuo pipefail

# Create venv named 'qbt-env' next to this script and install deps.
BASE_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$BASE_DIR"

VENV="${BASE_DIR}/qbt-env"

if [[ ! -d "$VENV" ]]; then
  echo "Creating virtualenv at $VENV ..."
  python3 -m venv "$VENV"
fi

# shellcheck disable=SC1091
source "${VENV}/bin/activate"

python -m pip install --upgrade pip wheel
pip install -r requirements.txt

echo "Done. To use it: source '${VENV}/bin/activate'"

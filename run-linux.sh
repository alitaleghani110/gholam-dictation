#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
if [[ ! -x "$ROOT/.venv/bin/python" ]]; then echo "Run $ROOT/install-linux.sh first." >&2; exit 1; fi
if [[ -z "${GHOLAM_NODE:-}" && -f "$ROOT/node-path.txt" ]]; then
  IFS= read -r candidate < "$ROOT/node-path.txt" || true
  if [[ -x "$candidate" ]]; then export GHOLAM_NODE="$candidate"; fi
fi
exec "$ROOT/.venv/bin/python" "$ROOT/src/gholam_linux.py" "$@"

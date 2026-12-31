#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd -P)"
cd "$ROOT"
AUTOSTART=0; DESKTOP=1; LAN1=fa; LAN2=en
while (($#)); do
  case "$1" in
    --autostart) AUTOSTART=1; shift ;;
    --no-desktop) DESKTOP=0; shift ;;
    --languages) [[ $# -ge 3 ]] || { echo "Two language codes required" >&2; exit 2; }; LAN1="$2"; LAN2="$3"; shift 3 ;;
    *) echo "Usage: $0 [--languages fa en] [--autostart] [--no-desktop]" >&2; exit 2 ;;
  esac
done
PYTHON="${GHOLAM_PYTHON:-python3}"
"$PYTHON" -c 'import sys,tkinter; assert (3,11)<=sys.version_info[:2]<=(3,13), "Python 3.11–3.13 required"' || { echo "Install Python 3.11–3.13, venv and Tk (e.g. python3-tk)." >&2; exit 1; }
NODE="${GHOLAM_NODE:-node}"
"$NODE" -e 'if(process.versions.node.split(".")[0]!=="24") process.exit(1)' || { echo "Install Node.js 24 and put it on PATH." >&2; exit 1; }
resolved_node="$(readlink -f -- "$(command -v -- "$NODE")")"
printf '%s\n' "$resolved_node" > node-path.txt
"$PYTHON" -m venv .venv
.venv/bin/python -m pip install --only-binary=:all: -r requirements-linux.txt
.venv/bin/python -m pip check
.venv/bin/python -c 'import sounddevice; print(sounddevice.get_portaudio_version())' || { echo "Install your distribution PortAudio runtime (Debian/Ubuntu: libportaudio2)." >&2; exit 1; }
.venv/bin/python scripts/bootstrap_runtime.py --languages "$LAN1" "$LAN2"
.venv/bin/python - "$LAN1" "$LAN2" <<'PY'
import sys
sys.path.insert(0,"src")
import models_catalog as c
from linux_paths import CONFIG,private_dir
private_dir(CONFIG)
c.save_selection((sys.argv[1],sys.argv[2]),CONFIG/"languages.json")
PY
.venv/bin/python -m unittest discover -s tests -p test_linux.py -v
if ((DESKTOP)); then .venv/bin/python scripts/install_linux_desktop.py --root "$ROOT" $( ((AUTOSTART)) && echo --autostart || true ); fi
printf '\nReady: %s/run-linux.sh\n' "$ROOT"

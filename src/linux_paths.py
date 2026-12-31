"""Linux paths: only user-owned XDG locations, no shared public temp directory."""
import os
from pathlib import Path
def xdg(name, fallback):
    p=Path(os.environ.get(name,str(fallback))).expanduser()
    return p if p.is_absolute() else Path(fallback)
CONFIG=xdg("XDG_CONFIG_HOME",Path.home()/".config")/"gholam-suite"
STATE=xdg("XDG_STATE_HOME",Path.home()/".local/state")/"gholam-suite"
PROGRESS=STATE/"progress"
RUNTIME=xdg("XDG_RUNTIME_DIR",STATE)/"gholam-suite" if os.environ.get("XDG_RUNTIME_DIR") else STATE/"runtime"
def private_dir(path):
    path.mkdir(parents=True,mode=0o700,exist_ok=True)
    if path.is_symlink() or path.stat().st_uid!=os.getuid() or path.stat().st_mode & 0o077:
        raise PermissionError(f"Directory is not private or user-owned: {path}")
    return path

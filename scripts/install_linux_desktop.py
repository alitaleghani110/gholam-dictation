"""Create user-local launcher and optional opt-in autostart, without root."""
import argparse,os,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/"src"))
from linux_paths import xdg
def quote(p):
    t=str(p)
    if any(c in t for c in "\r\n\x00"):raise ValueError("Invalid launcher path")
    return '"'+t.replace("\\","\\\\").replace('"','\\"').replace("`","\\`").replace("$","\\$").replace("%","%%")+'"'
def main():
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,required=True);p.add_argument("--autostart",action="store_true");a=p.parse_args()
    root=a.root.resolve();run=root/"run-linux.sh";icon=root/"assets/gholam-linux.png"
    if not run.is_file() or not icon.is_file():raise SystemExit("Missing launcher files")
    cmd=quote(run)
    base=f"""[Desktop Entry]
Type=Application
Name=Gholam Suite
Comment=Local bilingual voice dictation and project progress
Exec={cmd}
Icon={icon}
Terminal=false
Categories=Utility;Accessibility;
Actions=Show;Record1;Record2;
[Desktop Action Show]
Name=Show or hide panel
Exec={cmd} --toggle
[Desktop Action Record1]
Name=Record language 1
Exec={cmd} --record 1
[Desktop Action Record2]
Name=Record language 2
Exec={cmd} --record 2
"""
    data=xdg("XDG_DATA_HOME",Path.home()/".local/share")/"applications"
    data.mkdir(parents=True,exist_ok=True);target=data/"gholam-suite.desktop";target.write_text(base,encoding="utf-8");print(target)
    if a.autostart:
        conf=xdg("XDG_CONFIG_HOME",Path.home()/".config")/"autostart";conf.mkdir(parents=True,exist_ok=True)
        target=conf/"gholam-suite.desktop";target.write_text(base,encoding="utf-8");print(target)
if __name__=="__main__":main()

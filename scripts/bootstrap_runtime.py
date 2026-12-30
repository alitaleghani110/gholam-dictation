"""Install only the selected two languages and shared pinned runtime."""
import argparse,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from models_catalog import ALLOWED,digest,valid,destination,install,ensure_selected,DEFAULT,load_selection
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache-root",type=Path)
    parser.add_argument("--verify-only",action="store_true")
    parser.add_argument("--languages",nargs=2)
    args=parser.parse_args()
    selected=args.languages or load_selection()[0]
    ensure_selected(selected,cache=args.cache_root,verify_only=args.verify_only,progress=lambda s:print(s,flush=True))
    print("RUNTIME_VERIFIED")
if __name__=="__main__": main()

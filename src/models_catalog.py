"""Pinned TinyASR catalogue and local model cache. No inference traffic."""
import hashlib,json,os,re,shutil,tempfile,urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
CONFIG=(Path(os.environ.get("LOCALAPPDATA",str(Path.home())))/"GholamDictation" if os.name=="nt" else Path(os.environ.get("XDG_CONFIG_HOME",str(Path.home()/".config")))/"gholam-suite")/"languages.json"
MANIFEST=json.loads((ROOT/"runtime-manifest.json").read_text(encoding="utf-8-sig"))
LANGUAGES=MANIFEST["languages"]
DEFAULT=tuple(MANIFEST["default_languages"])
ITEMS={item["path"]:item for item in MANIFEST["files"]}
SHARED=("models/tinyasr/silero_vad.onnx.gz","bin/tinyasr/tinyasr.wasm")
ALLOWED=set(ITEMS)
if len(ITEMS)!=len(MANIFEST["files"]): raise ValueError("Duplicate runtime paths")
for path,item in ITEMS.items():
    if path==SHARED[1]:
        expected="https://dkaraush.github.io/tinyasr/web/tinyasr.wasm"
    else:
        if not re.fullmatch(r"models/tinyasr/[a-z0-9-]+[.]tzf[.]gz|models/tinyasr/silero_vad[.]onnx[.]gz",path): raise ValueError("Invalid model path")
        expected="https://huggingface.co/TelegramMessenger/TinyASR/resolve/"+MANIFEST["revision"]+"/models/"+Path(path).name
    if item["url"]!=expected or not re.fullmatch(r"[a-f0-9]{64}",item["sha256"]) or type(item["bytes"])!=int or item["bytes"]<=0: raise ValueError("Invalid pinned artifact metadata")
for code,lang in LANGUAGES.items():
    if not re.fullmatch(r"[A-Za-z0-9_-]+|no-Bokmål",code) or lang["path"] not in ALLOWED or lang["path"] in SHARED: raise ValueError("Invalid language mapping")

def validate_selection(value):
    if not isinstance(value,(list,tuple)) or len(value)!=2 or any(not isinstance(x,str) or x not in LANGUAGES for x in value) or value[0]==value[1]:
        raise ValueError("Select two different supported languages.")
    return tuple(value)

def load_selection(path=CONFIG):
    try: return validate_selection(json.loads(path.read_text(encoding="utf-8"))),""
    except FileNotFoundError: return DEFAULT,""
    except (OSError,ValueError,TypeError): return DEFAULT,"Invalid language preferences; defaults restored."

def save_selection(selection,path=CONFIG):
    value=validate_selection(selection); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".languages-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(value,f)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def selected_items(selection):
    value=validate_selection(selection)
    return [ITEMS[p] for p in dict.fromkeys((*SHARED,*(LANGUAGES[c]["path"] for c in value)))]

def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def valid(path,item):
    return path.is_file() and path.stat().st_size==item["bytes"] and digest(path)==item["sha256"]
def destination(root,item):
    if item["path"] not in ALLOWED: raise ValueError("Unexpected manifest path")
    path=(root/item["path"]).resolve()
    if not path.is_relative_to(root.resolve()): raise ValueError("Path leaves project")
    return path

def install(item,cache=None,verify_only=False,root=ROOT):
    if item!=ITEMS.get(item.get("path")): raise ValueError("Unpinned artifact")
    target=destination(root,item)
    if valid(target,item): return
    if verify_only: raise RuntimeError("Missing or invalid: "+item["path"])
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".download-",dir=target.parent)
    os.close(fd); tmp=Path(tmp)
    try:
        cached=destination(cache,item) if cache else None
        if cached and valid(cached,item): shutil.copyfile(cached,tmp)
        else:
            with urllib.request.urlopen(item["url"],timeout=60) as source,tmp.open("wb") as out:
                total=0
                while chunk:=source.read(1024*1024):
                    total+=len(chunk)
                    if total>item["bytes"]: raise RuntimeError("Artifact exceeds expected size")
                    out.write(chunk)
        if not valid(tmp,item): raise RuntimeError("Integrity verification failed: "+item["path"])
        os.replace(tmp,target)
    finally:
        if tmp.exists(): tmp.unlink()

def ensure_selected(selection,cache=None,verify_only=False,root=ROOT,progress=lambda _:None):
    for item in selected_items(selection):
        progress("Checking "+Path(item["path"]).name)
        install(item,cache,verify_only,root)
        progress("Verified "+Path(item["path"]).name)
    return validate_selection(selection)

def cached_size_ok(code,root=ROOT):
    for path in (*SHARED,LANGUAGES[code]["path"]):
        p=destination(root,ITEMS[path])
        if not p.is_file() or p.stat().st_size!=ITEMS[path]["bytes"]: return False
    return True

"""Install explicitly declared TinyASR artifacts, verifying size and SHA-256."""
import argparse, hashlib, json, os, shutil, tempfile, urllib.request
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
ALLOWED={
    "models/tinyasr/fa.tzf.gz",
    "models/tinyasr/en-ru-uk.tzf.gz",
    "models/tinyasr/silero_vad.onnx.gz",
    "bin/tinyasr/tinyasr.wasm",
}
def digest(path):
    with path.open("rb") as f: return hashlib.file_digest(f,"sha256").hexdigest()
def valid(path,item):
    return path.is_file() and path.stat().st_size==item["bytes"] and digest(path)==item["sha256"]
def destination(root,item):
    if item["path"] not in ALLOWED: raise ValueError("Unexpected manifest path")
    path=(root/item["path"]).resolve()
    if not path.is_relative_to(root.resolve()): raise ValueError("Path leaves project")
    return path
def install(item,cache=None,verify_only=False):
    target=destination(ROOT,item)
    if valid(target,item):
        print(f"Verified {item['path']}",flush=True); return
    if verify_only: raise RuntimeError(f"Missing or invalid: {item['path']}")
    target.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".download-",dir=target.parent)
    os.close(fd); tmp=Path(tmp)
    try:
        cached=destination(cache,item) if cache else None
        if cached and valid(cached,item):
            shutil.copyfile(cached,tmp)
        else:
            url=item["url"]
            if not url.startswith(("https://huggingface.co/TelegramMessenger/TinyASR/resolve/","https://dkaraush.github.io/tinyasr/web/")):
                raise ValueError("Unapproved upstream URL")
            with urllib.request.urlopen(url,timeout=60) as source,tmp.open("wb") as out:
                total=0
                while chunk:=source.read(1024*1024):
                    total+=len(chunk)
                    if total>item["bytes"]: raise RuntimeError("Artifact exceeds expected size")
                    out.write(chunk)
        if not valid(tmp,item): raise RuntimeError(f"Integrity verification failed: {item['path']}")
        os.replace(tmp,target)
        print(f"Verified {item['path']}",flush=True)
    finally:
        if tmp.exists(): tmp.unlink()
def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--cache-root",type=Path)
    parser.add_argument("--verify-only",action="store_true")
    args=parser.parse_args()
    info=json.loads((ROOT/"runtime-manifest.json").read_text(encoding="utf-8-sig"))
    assert {x["path"] for x in info["files"]}==ALLOWED
    for item in info["files"]: install(item,args.cache_root,args.verify_only)
    print("RUNTIME_VERIFIED")
if __name__=="__main__": main()

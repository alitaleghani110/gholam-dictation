#!/usr/bin/env python3
"""Local-only progress publisher compatible with the original v1 JSON feed."""
import argparse,fcntl,json,os,re,sys,tempfile
from datetime import datetime,timezone
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"src"))
from linux_paths import PROGRESS,private_dir
ID=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
STATES={"running","waiting","complete","failed","paused"}
def stamp(): return datetime.now(timezone.utc).isoformat()
def read(p):
    try:
        if p.is_symlink() or p.stat().st_size>262144:return None
        return json.loads(p.read_text(encoding="utf-8-sig"))
    except (OSError,ValueError):return None
def atomic(p,d):
    fd,tmp=tempfile.mkstemp(prefix=".status-",dir=p.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f:
            json.dump(d,f,ensure_ascii=False,separators=(",",":"));f.flush();os.fsync(f.fileno())
        os.replace(tmp,p)
    finally:
        if os.path.exists(tmp):os.unlink(tmp)
def lock(path):
    fd=os.open(path,os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600)
    f=os.fdopen(fd,"r+");fcntl.flock(f,fcntl.LOCK_EX);return f
def rootdir(p):
    p=Path(p);p.mkdir(parents=True,mode=0o700,exist_ok=True)
    if p.is_symlink() or p.stat().st_uid!=os.getuid() or p.stat().st_mode&0o077: raise PermissionError("Progress directory must be private")
    return p
def valid_id(id):
    if not ID.fullmatch(id):raise ValueError("Invalid project ID")
def publish(root,id,title,action="",log="",status="running",percent=None,done=None,total=None,title_en="",action_en="",log_en="",source_language="fa"):
    valid_id(id)
    if status not in STATES:raise ValueError("Invalid status")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,24}",source_language):raise ValueError("Invalid language")
    for x,n in [(title,120),(title_en,120),(action,400),(action_en,400),(log,1000),(log_en,1000)]:
        if not isinstance(x,str) or len(x)>n:raise ValueError("Text too long")
    if not title:raise ValueError("Title required")
    if (done is None)!=(total is None) or (percent is not None and done is not None):raise ValueError("Use percent OR done and total")
    if done is not None:
        if type(done)!=int or type(total)!=int or not 0<=done<=total<=10**9 or total==0:raise ValueError("Invalid milestones")
        percent=100*done//total
    if percent is not None and (type(percent)!=int or not 0<=percent<=100):raise ValueError("Invalid percent")
    percent=100 if status=="complete" else min(percent,99) if percent is not None else None
    root=rootdir(root);p=root/(id+".json")
    with lock(root/("."+id+".lock")):
        prior=read(p);prior=prior if isinstance(prior,dict) else {};logs=prior.get("logs",[]) if isinstance(prior.get("logs",[]),list) else []
        logs=[v for v in logs[-59:] if isinstance(v,dict)]
        now=stamp()
        def translation(field,value,en):
            prev=prior.get(field+"_i18n",{})
            d=dict(prev) if prior.get(field)==value and isinstance(prev,dict) else {}
            d[source_language]=value
            if en:d["en"]=en
            return d
        if log:logs.append(dict(at=now,text=log,text_i18n=translation("log",log,log_en),source_language=source_language))
        d=dict(version=1,id=id,title=title,title_i18n=translation("title",title,title_en),status=status,percent=percent,action=action,action_i18n=translation("action",action,action_en),source_language=source_language,updated=now,logs=logs)
        atomic(p,d)
        receipt={k:d[k] for k in ("id","status","percent","updated")}
        rq=read(root/"reset-requests"/(id+".json"))
        if isinstance(rq,dict) and rq.get("version")==1 and rq.get("project_id")==id and rq.get("status") in {"pending","accepted"} and re.fullmatch(r"[a-f0-9]{32}",str(rq.get("request_id",""))):receipt["reset_request"]=rq
        return receipt
def resets(root, id=None, request=None, resolution=None, note=""):
    root=rootdir(root);folder=root/"reset-requests"
    if resolution:
        valid_id(id or "")
        if resolution not in {"accepted","completed","cancelled","declined"} or not re.fullmatch(r"[a-f0-9]{32}",request or "") or len(note)>400:raise ValueError("Invalid resolution")
        with lock(root/("."+id+".lock")):
            p=folder/(id+".json");r=read(p)
            if not isinstance(r,dict) or r.get("version")!=1 or r.get("project_id")!=id or r.get("request_id")!=request or r.get("status") not in {"pending","accepted"}:raise ValueError("Request no longer pending")
            r.update(status=resolution,resolved_at=stamp(),outcome=note);atomic(p,r);return r
    return [r for p in sorted(folder.glob("*.json")) if (r:=read(p)) and isinstance(r,dict) and r.get("version")==1 and r.get("project_id")==p.stem and ID.fullmatch(p.stem) and (id is None or p.stem==id) and r.get("status") in {"pending","accepted"} and re.fullmatch(r"[a-f0-9]{32}",str(r.get("request_id","")))]
def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--state-dir",type=Path,default=PROGRESS)
    sub=p.add_subparsers(dest="command",required=True)
    q=sub.add_parser("publish")
    for k in ("id","title"):q.add_argument("--"+k,required=True)
    for k in ("action","log","title-en","action-en","log-en"):q.add_argument("--"+k,default="")
    q.add_argument("--source-language",default="fa");q.add_argument("--status",choices=sorted(STATES),default="running")
    for k in ("percent","done","total"):q.add_argument("--"+k,type=int)
    q=sub.add_parser("resets");q.add_argument("--id");q.add_argument("--request");q.add_argument("--resolution");q.add_argument("--note",default="")
    args=vars(p.parse_args());cmd=args.pop("command");root=args.pop("state_dir")
    try: print(json.dumps((publish if cmd=="publish" else resets)(root,**args),ensure_ascii=False,separators=(",",":")))
    except (ValueError,OSError) as exc:p.error(str(exc))
if __name__=="__main__":main()

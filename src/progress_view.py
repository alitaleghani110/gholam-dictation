"""Local Progress view used by the unified Gholam application. No network or command execution."""
from pathlib import Path
from datetime import datetime, timezone
import json, os, re, time, uuid, shutil
import tkinter as tk
from tkinter import ttk, messagebox

BG="#141c27";CARD="#243244";MUTED="#aab8c8";TEAL="#5dddc0";AMBER="#e9b96a";TEXT="#e8edf2"
ACTIVE={"running","waiting"}
VALID={"running","waiting","complete","failed","paused"}
ID=re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
LOCALE={
"fa":dict(running="در حال انجام",waiting="منتظر",complete="تکمیل‌شده",failed="خطا",paused="متوقف",stale="آخرین گزارش • قدیمی",logs="لاگ‌ها و اقدامات",archive="آرشیو پروژه‌ها",active="فعال",archived="آرشیو",none="پروژه فعالی وجود ندارد.",local="محلی",monitorOn="پایش فعال",monitorOff="پایش غیرفعال",pausedFeed="پایش متوقف • آخرین وضعیت",language="تغییر زبان",source="اصل",reset="ریست",resetPending="درخواست ریست",resetTip="بازخوانی همه وضعیت‌ها و درخواست اجرای مجدد پروژه‌های فعال",resetQuestion="همه وضعیت‌ها بازخوانی شدند. درخواست اجرای مجدد همه پروژه‌های فعال ثبت شود؟ اجرای مجدد پس از بررسی مسیر امن و محدودیت‌ها انجام می‌شود.",resetTitle="درخواست اجرای مجدد",resetQueued="درخواست‌های ریست ثبت شدند؛ منتظر بررسی غلام",resetNoActive="همه وضعیت‌ها بازخوانی شدند؛ پروژه فعال وجود ندارد."),
"en":dict(running="In progress",waiting="Waiting",complete="Completed",failed="Failed",paused="Paused",stale="Last report • stale",logs="Logs and actions",archive="Project archive",active="active",archived="archived",none="No active projects.",local="Local",monitorOn="Tracking on",monitorOff="Tracking off",pausedFeed="Tracking paused • last snapshot",language="Switch language",source="Original",reset="Reset",resetPending="Reset requested",resetTip="Re-read all statuses and request restart of active projects",resetQuestion="All statuses reloaded. Request restart of all active projects? Restarts wait for verified safe execution paths and limits.",resetTitle="Restart request",resetQueued="Restart requests queued; waiting for Gholam",resetNoActive="All statuses reloaded; no active projects.")
}
def now():return datetime.now(timezone.utc).isoformat()
def atomic_json(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+"."+uuid.uuid4().hex+".tmp")
    try:
        tmp.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf-8")
        os.replace(tmp,path)
    finally:
        if tmp.exists():tmp.unlink()
def read_json(path):
    if path.stat().st_size>262144:raise ValueError("Oversized status")
    return json.loads(path.read_text(encoding="utf-8-sig"))
def stale(d):
    try:return (datetime.now(timezone.utc)-datetime.fromisoformat(d["updated"]).astimezone(timezone.utc)).total_seconds()>300 and d["status"]=="running"
    except (ValueError,TypeError,KeyError):return False
class ProgressStore:
    def __init__(self,state_dir):
        self.dir=Path(state_dir);self.cache={};self.request_cache={};self.reads=0
    def read(self,force=False):
        if force:self.cache.clear();self.request_cache.clear()
        docs=[];seen=set()
        for p in self.dir.glob("*.json"):
            seen.add(p)
            try:
                st=p.stat();stamp=(st.st_mtime_ns,st.st_size);entry=self.cache.get(p)
                if entry and entry[0]==stamp:d=entry[1]
                else:
                    d=read_json(p);self.reads+=1
                    if not isinstance(d,dict) or d.get("version")!=1 or not ID.fullmatch(str(d.get("id",""))) or p.stem!=d["id"] or d.get("status") not in VALID or not isinstance(d.get("title"),str) or not d["title"] or len(d["title"])>120:continue
                    percent=d.get("percent")
                    if percent is not None and (isinstance(percent,bool) or not isinstance(percent,(int,float)) or not 0<=percent<=100):continue
                    if not isinstance(d.get("logs",[]),list):continue
                    datetime.fromisoformat(d["updated"])
                    self.cache[p]=(stamp,d)
                docs.append(d)
            except (OSError,ValueError,KeyError,TypeError):continue
        for p in list(self.cache):
            if p not in seen:self.cache.pop(p,None)
        docs.sort(key=lambda d:d["updated"],reverse=True)
        docs.sort(key=lambda d:0 if d["status"]=="running" else 1 if d["status"]=="waiting" else 2)
        return docs
    def request(self,id,force=False):
        if not ID.fullmatch(str(id)):return None
        p=self.dir/"reset-requests"/(id+".json")
        try:
            st=p.stat();stamp=(st.st_mtime_ns,st.st_size)
            v=self.request_cache.get(p)
            if not force and v and v[0]==stamp:return v[1]
            r=read_json(p)
            if r.get("version")!=1 or r.get("project_id")!=id or not re.fullmatch(r"[a-f0-9]{32}",str(r.get("request_id",""))) or r.get("status") not in {"pending","accepted","completed","declined","cancelled"}:return None
            self.request_cache[p]=(stamp,r);return r
        except (OSError,ValueError,TypeError,AttributeError):return None
    def queue_all(self):
        requests=[]
        # Re-read at confirmation: no stale/archive restart and no arbitrary executable/path.
        for d in self.read(force=True):
            if d["status"] not in ACTIVE:continue
            id=d["id"];old=self.request(id,True)
            if old and old["status"] in {"pending","accepted"}:requests.append(old);continue
            p=self.dir/"reset-requests"/(id+".json")
            if p.exists() and old:shutil.copy2(p,p.with_name(p.name+"."+uuid.uuid4().hex+".bak"))
            r=dict(version=1,project_id=id,request_id=uuid.uuid4().hex,requested_at=now(),observed_updated=d["updated"],status="pending",action="restart_requested")
            atomic_json(p,r);self.request_cache.pop(p,None);requests.append(r)
        return requests
    def signature(self,docs):
        out=[]
        for d in docs:
            r=self.request(d["id"]) if d["status"] in ACTIVE else None
            out.append((d["id"],d["updated"],d["status"],d.get("percent"),stale(d),r.get("request_id") if r else None,r.get("status") if r else None))
        return tuple(out)
class SlimBar(tk.Canvas):
    def __init__(self,parent,percent,color,animate=False):
        super().__init__(parent,height=5,bg="#35465a",highlightthickness=0,bd=0)
        self.percent=percent;self.color=color;self.anim=animate;self.phase=0;self.aid=None
        self.bind("<Configure>",lambda _:self.draw());self.bind("<Destroy>",self.stop)
        self.draw()
        if animate:self.tick()
    def draw(self):
        if not self.winfo_exists():return
        self.delete("seg");w=max(1,self.winfo_width())
        if self.percent is None:
            if self.anim:
                x=-w*.22+(w*1.22)*self.phase/100;self.create_rectangle(x,0,x+w*.22,5,fill=self.color,outline="",tags="seg")
        else:self.create_rectangle(0,0,w*float(self.percent)/100,5,fill=self.color,outline="",tags="seg")
    def tick(self):
        self.aid=None
        if not self.winfo_exists():return
        if self.winfo_ismapped():self.phase=(self.phase+5)%100;self.draw()
        self.aid=self.after(75 if self.winfo_ismapped() else 300,self.tick)
    def stop(self,event=None):
        if self.aid is not None:
            try:self.after_cancel(self.aid)
            except tk.TclError:pass
            self.aid=None
class ProgressView:
    def __init__(self,parent,state_dir,get_pair,on_summary,on_layout,busy=lambda:False,test=False,health_info=None):
        self.parent=parent;self.store=ProgressStore(state_dir);self.get_pair=get_pair
        self.on_summary=on_summary;self.on_layout=on_layout;self.busy=busy;self.test=test;self.health_info=health_info
        self.frame=ttk.Frame(parent,style="Base.TFrame")
        self.prefs=Path(state_dir)/"panel-preferences.config"
        self.pair=self.languages();self.lang=self.pair[0];self.enabled=True
        try:
            pref=read_json(self.prefs)
            if pref.get("language") in self.pair:self.lang=pref["language"]
            if isinstance(pref.get("enabled"),bool):self.enabled=pref["enabled"]
        except (OSError,ValueError,TypeError):pass
        self.docs=[];self.sig=None;self.archive_open=False;self.log_open={};self.log_offsets={};self.log_widgets={};self.width=360
        self.timer=None;self.last_health=0;self.last_input=0;self.closed=False
        toolbar=ttk.Frame(self.frame,style="Base.TFrame");toolbar.pack(fill="x",pady=(0,5))
        self.language=ttk.Button(toolbar,style="Quiet.TButton",command=self.switch_language);self.language.pack(side="left")
        self.tracking=ttk.Button(toolbar,style="Quiet.TButton",command=self.toggle_tracking);self.tracking.pack(side="left",padx=4)
        self.reset=ttk.Button(toolbar,style="Quiet.TButton",command=self.reset_all);self.reset.pack(side="left")
        self.note=tk.Label(self.frame,bg=BG,fg=MUTED,font=("Segoe UI",8),justify="left",anchor="w")
        self.note.pack(side="bottom",fill="x",pady=(3,1))
        self.cards=ttk.Frame(self.frame,style="Base.TFrame");self.cards.pack(fill="x")
        self.frame.bind("<Configure>",self.on_width,add="+")
        self.refresh(force=True)
        self.timer=self.frame.after(2000,self.poll)
    def languages(self):
        try:
            pair=tuple(self.get_pair())
            if len(pair)==2 and pair[0]!=pair[1]:return pair
        except Exception:pass
        return ("fa","en")
    def tr(self,key):return LOCALE.get(self.lang,LOCALE["en"]).get(key,key)
    def rtl(self):return self.lang.split("-")[0] in {"fa","ar","he","ur","ps","sd","ug"}
    def text(self,item,field):
        value=item.get(field+"_i18n",{})
        if isinstance(value,dict) and self.lang in value:return str(value[self.lang])
        raw=str(item.get(field,""))
        return raw+(" ["+self.tr("source")+"]" if raw and item.get("source_language","fa")!=self.lang else "")
    def save(self):
        if not self.test:
            try:atomic_json(self.prefs,dict(language=self.lang,enabled=self.enabled))
            except OSError:pass
    def toolbar_labels(self):
        other=next((x for x in self.pair if x!=self.lang),self.pair[0])
        self.language.configure(text=self.lang.upper()+" ↔ "+other.upper())
        self.tracking.configure(text=self.tr("monitorOn") if self.enabled else self.tr("monitorOff"))
        self.reset.configure(text=self.tr("reset"))
    def switch_language(self):
        self.lang=next(x for x in self.pair if x!=self.lang);self.save();self.refresh(force=True,cached=True)
    def toggle_tracking(self):
        self.enabled=not self.enabled;self.save();self.refresh(force=True,cached=not self.enabled)
    def on_width(self,event):
        if event.width>100:self.width=event.width
    def reset_all(self,confirmed=None):
        self.docs=self.store.read(force=True);self.refresh(force=True,cached=True)
        active=[d for d in self.docs if d["status"] in ACTIVE]
        if not active:self.note.configure(text=self.tr("resetNoActive"));return []
        if confirmed is None:confirmed=messagebox.askyesno(self.tr("resetTitle"),self.tr("resetQuestion")+f" ({len(active)})",parent=self.frame.winfo_toplevel())
        if not confirmed:return []
        requests=self.store.queue_all()
        self.docs=self.store.read();self.refresh(force=True,cached=True)
        self.note.configure(text=self.tr("resetQueued")+f" ({len(requests)})")
        return requests
    def remember(self):
        for id,widget in list(self.log_widgets.items()):
            try:self.log_offsets[id]=widget.yview()[0]
            except tk.TclError:pass
        self.log_widgets={}
    def label(self,parent,text,color=TEXT,size=10,bold=False,bg=CARD,wrap=None):
        return tk.Label(parent,text=text,bg=bg,fg=color,font=("Segoe UI",size,"bold" if bold else "normal"),anchor="e" if self.rtl() else "w",justify="right" if self.rtl() else "left",wraplength=wrap or max(200,self.width-28))
    def card(self,parent,d):
        id=d["id"];status=d["status"];percent=d.get("percent");color={"running":TEAL,"waiting":AMBER,"complete":"#6dcfa3","failed":"#f18c90","paused":MUTED}[status]
        label=self.tr("stale") if stale(d) else self.tr(status)
        if stale(d):color=AMBER
        r=self.store.request(id) if status in ACTIVE else None
        if r and r["status"] in {"pending","accepted"}:label+=" • "+self.tr("resetPending");color=AMBER
        f=tk.Frame(parent,bg=CARD);f.pack(fill="x",pady=(0,5))
        top=tk.Frame(f,bg=CARD);top.pack(fill="x",padx=8,pady=(5,2));top.columnconfigure(0,weight=1)
        title=self.label(top,self.text(d,"title"),size=11,bold=True,wrap=max(180,self.width-92));title.grid(row=0,column=0,sticky="ew")
        tk.Label(top,text="—" if percent is None else f"{int(percent)}%",bg=CARD,fg=color,font=("Segoe UI",12,"bold")).grid(row=0,column=1,sticky="e",padx=(8,0))
        SlimBar(f,percent,color,animate=percent is None and status=="running" and self.enabled and not stale(d)).pack(fill="x",padx=8,pady=3)
        self.label(f,label,color,9).pack(fill="x",padx=8)
        if d.get("action"):self.label(f,self.text(d,"action"),TEXT,10).pack(fill="x",padx=8,pady=(2,2))
        logs=[l for l in d.get("logs",[])[-60:] if isinstance(l,dict) and l.get("text")]
        btn=ttk.Button(f,style="Quiet.TButton")
        btn.pack(anchor="e" if self.rtl() else "w",padx=8,pady=(2,5))
        logbox=tk.Frame(f,bg=CARD)
        def populate():
            for child in logbox.winfo_children():child.destroy()
            scroll=ttk.Scrollbar(logbox,orient="vertical",style="Slim.Vertical.TScrollbar")
            view=tk.Text(logbox,height=min(6,max(2,len(logs))),wrap="word",font=("Segoe UI",10),bg=BG,fg=MUTED,highlightthickness=0,bd=0,padx=6,pady=4,yscrollcommand=scroll.set)
            scroll.config(command=view.yview);scroll.pack(side="right",fill="y");view.pack(side="left",fill="both",expand=True)
            for l in logs:
                try:stamp=datetime.fromisoformat(l["at"]).astimezone().strftime("%H:%M:%S")
                except Exception:stamp=""
                view.insert("end",stamp+"  |  "+self.text(l,"text")+"\n")
            view.configure(state="disabled");self.log_widgets[id]=view
            view.yview_moveto(self.log_offsets.get(id,0))
        def configure():
            btn.configure(text=("▾ " if self.log_open.get(id) else "▸ ")+self.tr("logs")+f" ({len(logs)})")
        def toggle():
            self.log_open[id]=not self.log_open.get(id,False)
            if self.log_open[id]:
                populate();logbox.pack(fill="x",padx=8,pady=(0,6))
            else:
                view=self.log_widgets.pop(id,None)
                if view:self.log_offsets[id]=view.yview()[0]
                logbox.pack_forget()
                for child in logbox.winfo_children():child.destroy()
            configure();self.on_layout()
        btn.configure(command=toggle);configure()
        if self.log_open.get(id):populate();logbox.pack(fill="x",padx=8,pady=(0,6))
    def active_archive(self):
        return [d for d in self.docs if d["status"] in ACTIVE],[d for d in self.docs if d["status"] not in ACTIVE]
    def refresh(self,force=False,cached=False):
        if self.closed:return
        pair=self.languages()
        if pair!=self.pair:
            self.pair=pair
            if self.lang not in pair:self.lang=pair[0]
            force=True
        if not cached and (self.enabled or force):self.docs=self.store.read(force=False)
        active,archive=self.active_archive()
        self.on_summary(f"{len(active)} {self.tr('active')} · {len(archive)} {self.tr('archived')}"+("" if self.enabled else " · "+self.tr("monitorOff")))
        self.toolbar_labels()
        sig=(self.lang,self.enabled,self.store.signature(self.docs),self.archive_open,self.width//30)
        if not force and (sig==self.sig or self.busy() or time.monotonic()-self.last_input<.45):
            self.health();return
        self.sig=sig;self.remember()
        for child in self.cards.winfo_children():child.destroy()
        if not active:self.label(self.cards,self.tr("none"),MUTED,10,bg=BG).pack(fill="x",pady=(2,5))
        for d in active:self.card(self.cards,d)
        button=ttk.Button(self.cards,style="Quiet.TButton",text=("▾ " if self.archive_open else "▸ ")+self.tr("archive")+f" ({len(archive)})",command=self.toggle_archive)
        button.pack(fill="x",pady=(2,4))
        if self.archive_open:
            for d in archive:self.card(self.cards,d)
        self.note.configure(text=(self.tr("local")+" • "+datetime.now().strftime("%H:%M:%S")) if self.enabled else self.tr("pausedFeed"))
        self.on_layout();self.health(force=True)
    def toggle_archive(self):
        self.archive_open=not self.archive_open;self.refresh(force=True,cached=True)
    def poll(self):
        if self.closed:return
        self.refresh(cached=not self.enabled)
        self.timer=self.frame.after(2000,self.poll)
    def health(self,force=False):
        if self.test:return
        if not force and time.monotonic()-self.last_health<4:return
        self.last_health=time.monotonic();a,b=self.active_archive()
        try:atomic_json(self.store.dir/"panel-runtime.status",dict(pid=os.getpid(),at=now(),visible=self.frame.winfo_toplevel().state()=="normal",**(self.health_info() if self.health_info is not None else dict(tray=True,taskbar=False,mode="suite")),enabled=self.enabled,language=self.lang,languages=list(self.pair),json_reads=self.store.reads,active=len(a),archived=len(b),projects=[dict(id=d["id"],percent=d.get("percent"),status=d["status"]) for d in self.docs]))
        except (OSError,tk.TclError):pass
    def close(self):
        self.closed=True
        if self.timer is not None:
            try:self.frame.after_cancel(self.timer)
            except tk.TclError:pass
        self.timer=None

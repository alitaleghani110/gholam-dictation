"""Gholam Suite Linux: local speech recognition and cooperative project progress."""
from pathlib import Path
import argparse, json, os, queue, sys, tempfile, threading, time
import tkinter as tk
from tkinter import ttk, messagebox
from linux_paths import CONFIG,STATE,PROGRESS,RUNTIME,private_dir
from linux_desktop import DEFAULT_KEYS,KEYS,validate_hotkeys,real_x11,X11Hotkeys,LocalControl,x11_tray_available
from linux_engine import StreamRecognizer,WarmRecognizer,recognize,write_audio
from linux_help import GUIDE
from progress_view import ProgressView,atomic_json
from help_view import HelpView
import models_catalog as catalog
ROOT=Path(__file__).resolve().parents[1]
BG="#141c27";CARD="#243244";FG="#e8edf2";MUTED="#aab8c8";TEAL="#5dddc0"
MAX_SECONDS=120
def read_config(path,default):
    try:
        if path.is_symlink() or path.stat().st_size>32768:return default
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError,ValueError):return default

class Recorder:
    """Bounded PCM capture; no microphone opened until the user starts."""
    def __init__(self,lang,events):
        self.lang=lang;self.events=events;self.chunks=[];self.stream=None;self.engine=None
        self.bytes=0;self.stopped=False;self.overflow=False;self.rate=16000
    def callback(self,indata,frames,timing,status):
        if self.stopped:return
        if status:self.overflow=True
        remaining=MAX_SECONDS*self.rate*2-self.bytes
        if remaining<=0:return
        data=bytes(indata)[:remaining];self.chunks.append(data);self.bytes+=len(data)
        if isinstance(self.engine,StreamRecognizer):self.engine.feed(data)
    def start(self):
        import sounddevice as sd
        for rate in (16000,48000,44100,32000):
            try:
                sd.check_input_settings(channels=1,dtype="int16",samplerate=rate)
                self.rate=rate;break
            except Exception:continue
        else:raise RuntimeError("No compatible microphone input")
        try:
            self.engine=StreamRecognizer(self.lang) if self.rate==16000 else WarmRecognizer(self.lang)
            self.stream=sd.RawInputStream(samplerate=self.rate,channels=1,dtype="int16",callback=self.callback,blocksize=0)
            self.stream.start()
        except Exception:
            self.stopped=True
            if self.stream:
                try:self.stream.close()
                except Exception:pass
            if self.engine:self.engine.close()
            raise
    def finish(self):
        if self.stopped:return
        self.stopped=True
        try:
            self.stream.stop()
        finally:self.stream.close()
        threading.Thread(target=self.process,daemon=True).start()
    def process(self):
        try:
            if not self.chunks:raise RuntimeError("No audio captured")
            # Private temporary file exists only for warm/cold fallback.
            with tempfile.TemporaryDirectory(prefix="gholam-recording-") as d:
                p=Path(d)/"recording.wav"
                if isinstance(self.engine,StreamRecognizer):
                    try:text=self.engine.finish_result()
                    except Exception:
                        write_audio(p,self.chunks,self.rate);text=recognize(p,self.lang)
                else:
                    write_audio(p,self.chunks,self.rate);text=self.engine.transcribe(p,self.lang)
            self.events.put(("transcript",text,self.overflow))
        except Exception as exc:self.events.put(("record-error",str(exc)[:240]))
        finally:
            if self.engine:self.engine.close()
            self.chunks.clear()

class LinuxTray:
    def __init__(self,events):
        self.icon=None;self.thread=None;self.ready=False
        if not x11_tray_available():return
        try:
            os.environ.setdefault("PYSTRAY_BACKEND","xorg")
            import pystray
            from PIL import Image
            with Image.open(ROOT/"assets/gholam.ico") as im: picture=im.convert("RGBA")
            self.icon=pystray.Icon("gholam-suite",picture,"Gholam Suite",pystray.Menu(pystray.MenuItem("Show Gholam",lambda *_:events.put("show"),default=True),pystray.MenuItem("Exit",lambda *_:events.put("exit"))))
            def setup(icon):
                try:icon.visible=True;self.ready=bool(icon.visible)
                except Exception:self.ready=False
            self.thread=threading.Thread(target=lambda:self.icon.run(setup=setup),daemon=True);self.thread.start()
        except Exception:self.ready=False
    def close(self):
        if self.icon:
            try:self.icon.stop()
            except Exception:pass

class App:
    def __init__(self,root,events,state=PROGRESS,config=CONFIG,test=False):
        self.root=root;self.events=events;self.state_dir=Path(state);self.config_dir=Path(config);self.test=test
        self.busy=False;self.recording=None;self.record_slot=None;self.started=0;self.download_busy=False;self.closed=False
        self.pair,_=catalog.load_selection(self.config_dir/"languages.json")
        raw=read_config(self.config_dir/"hotkeys.json",DEFAULT_KEYS)
        try:self.keys=validate_hotkeys(raw)
        except ValueError:self.keys=DEFAULT_KEYS.copy()
        pref=read_config(self.config_dir/"panel.json",{})
        if not isinstance(pref,dict):pref={}
        self.expanded={k:bool(pref.get(k,True)) for k in ("dictation","progress")}
        self.help_open=False;self.top=bool(pref.get("top",True));self.auto_copy=tk.BooleanVar(master=root,value=bool(pref.get("auto_copy",False)));self.tray=LinuxTray(events) if not test else None
        self.hotkeys=X11Hotkeys(events);self.hk_active=False
        root.title("Gholam Suite • Linux");root.configure(bg=BG);root.minsize(350,180)
        sw,sh=root.winfo_screenwidth(),root.winfo_screenheight()
        self.width=min(540,max(350,int(pref.get("width",430)) if isinstance(pref.get("width"),int) else 430),sw)
        self.height=min(700,max(180,int(pref.get("height",535)) if isinstance(pref.get("height"),int) else 535),max(180,sh-40))
        root.geometry(f"{self.width}x{self.height}+{max(0,sw-self.width-30)}+{max(0,min(40,sh-self.height))}")
        root.protocol("WM_DELETE_WINDOW",self.hide)
        try:root.attributes("-topmost",self.top)
        except tk.TclError:pass
        self.opacity=tk.DoubleVar(value=min(1.,max(.65,float(pref.get("opacity",.96)) if isinstance(pref.get("opacity"),(float,int)) else .96)))
        self.alpha(self.opacity.get())
        self.style()
        bar=ttk.Frame(root,style="Base.TFrame");bar.pack(fill="x",padx=9,pady=(8,4))
        ttk.Label(bar,text="GHOLAM  •  Linux",style="Header.TLabel").pack(side="left")
        ttk.Button(bar,text="—",style="Quiet.TButton",command=self.hide).pack(side="right")
        ttk.Button(bar,text="×",style="Quiet.TButton",command=self.exit).pack(side="right")
        self.help_btn=ttk.Button(bar,text="Help / راهنما",style="Quiet.TButton",command=self.toggle_help);self.help_btn.pack(side="right",padx=4)
        control=ttk.Frame(root,style="Base.TFrame");control.pack(fill="x",padx=9,pady=(0,4))
        self.top_btn=ttk.Button(control,text="◆ Top" if self.top else "◇ Top",style="Quiet.TButton",command=self.toggle_top);self.top_btn.pack(side="left")
        ttk.Label(control,text="Opacity",style="Muted.TLabel").pack(side="left",padx=6)
        ttk.Scale(control,from_=.65,to=1.,variable=self.opacity,command=self.alpha,length=105).pack(side="left")
        self.host=ttk.Frame(root,style="Base.TFrame");self.host.pack(fill="both",expand=True,padx=9,pady=(0,8))
        self.main=ttk.Frame(self.host,style="Base.TFrame");self.main.pack(fill="both",expand=True)
        self.scroll=ttk.Scrollbar(self.main,orient="vertical",style="Slim.Vertical.TScrollbar")
        self.canvas=tk.Canvas(self.main,bg=BG,highlightthickness=0,bd=0,yscrollcommand=self.scroll.set)
        self.scroll.config(command=self.canvas.yview);self.scroll.pack(side="right",fill="y");self.canvas.pack(side="left",fill="both",expand=True)
        self.inner=ttk.Frame(self.canvas,style="Base.TFrame");self.win=self.canvas.create_window((0,0),window=self.inner,anchor="nw")
        self.inner.bind("<Configure>",lambda _:self.layout());self.canvas.bind("<Configure>",lambda e:self.canvas.itemconfigure(self.win,width=e.width))
        self.canvas.bind_all("<Button-4>",self.wheel,add="+");self.canvas.bind_all("<Button-5>",self.wheel,add="+");self.canvas.bind_all("<MouseWheel>",self.wheel,add="+")
        self.dict_frame=ttk.Frame(self.inner,style="Base.TFrame");self.dict_header=ttk.Button(self.inner,style="Section.TButton",command=lambda:self.toggle_section("dictation"));self.dict_header.pack(fill="x",pady=(0,4))
        self.build_dictation()
        self.summary="";self.progress_header=ttk.Button(self.inner,style="Section.TButton",command=lambda:self.toggle_section("progress"))
        self.progress_header.pack(fill="x",pady=(8,4))
        self.progress=ProgressView(self.inner,self.state_dir,lambda:self.pair,self.set_summary,self.layout,busy=lambda:self.busy or self.download_busy,test=test,health_info=lambda:dict(tray=bool(self.tray and self.tray.ready),taskbar=not bool(self.tray and self.tray.ready),mode="linux-suite"))
        self.help=HelpView(self.host,self.pair[0],guide=GUIDE)
        self.refresh_sections()
        if not test:
            self.hk_active,msg=self.hotkeys.start(self.keys)
            self.hint.set(msg)
        else:self.hint.set("Synthetic UI test")
        self.timer=root.after(70,self.poll)
    def style(self):
        s=ttk.Style(self.root);s.theme_use("clam")
        s.configure(".",font=("DejaVu Sans",10),foreground=FG,background=BG)
        s.configure("Base.TFrame",background=BG)
        s.configure("Header.TLabel",font=("DejaVu Sans",11,"bold"),foreground=TEAL,background=BG)
        s.configure("Muted.TLabel",font=("DejaVu Sans",9),foreground=MUTED,background=BG)
        s.configure("Quiet.TButton",background=CARD,foreground=FG,borderwidth=0,padding=(7,5),relief="flat")
        s.map("Quiet.TButton",background=[("active","#345166"),("disabled","#202932")])
        s.configure("Section.TButton",background="#2a3e50",foreground=TEAL,font=("DejaVu Sans",11,"bold"),padding=(8,7),anchor="w")
        s.configure("Record.TButton",background="#285b57",foreground="#f5fffc",padding=(8,8),font=("DejaVu Sans",10,"bold"))
        s.configure("Slim.Vertical.TScrollbar",background="#52677a",troughcolor=BG,borderwidth=0,arrowsize=8,width=9)
        s.configure("TCombobox",fieldbackground=CARD,foreground=FG,background=CARD,arrowcolor=FG)
        s.map("TCombobox",fieldbackground=[("readonly",CARD)],foreground=[("readonly",FG)])
        s.configure("TProgressbar",background=TEAL,troughcolor=CARD,borderwidth=0,thickness=5)
    def wheel(self,e):
        if self.help_open:return
        if isinstance(e.widget,tk.Text):return
        self.canvas.yview_scroll(-1 if getattr(e,"num",0)==4 or getattr(e,"delta",0)>0 else 1,"units")
    def alpha(self,value):
        try:self.root.attributes("-alpha",float(value))
        except tk.TclError:pass
    def toggle_top(self):
        self.top=not self.top
        try:self.root.attributes("-topmost",self.top)
        except tk.TclError:pass
        self.top_btn.configure(text="◆ Top" if self.top else "◇ Top")
    def layout(self):
        try:self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        except (tk.TclError,AttributeError):pass
    def set_summary(self,value):
        self.summary=value
        if hasattr(self,"progress_header"):self.progress_header.configure(text=("▾ " if self.expanded["progress"] else "▸ ")+"Progress / پیشرفت   "+value)
    def refresh_sections(self):
        self.dict_frame.pack_forget();self.progress.frame.pack_forget()
        self.dict_header.configure(text=("▾ " if self.expanded["dictation"] else "▸ ")+"Dictation / تایپ صوتی")
        if self.expanded["dictation"]:self.dict_frame.pack(fill="x",after=self.dict_header)
        self.set_summary(self.summary)
        if self.expanded["progress"]:self.progress.frame.pack(fill="x",after=self.progress_header)
        self.layout()
    def toggle_section(self,k):
        self.expanded[k]=not self.expanded[k];self.refresh_sections()
    def toggle_help(self):
        self.help_open=not self.help_open
        if self.help_open:
            self.main.pack_forget();self.help.frame.pack(fill="both",expand=True)
        else:self.help.frame.pack_forget();self.main.pack(fill="both",expand=True)
        self.help_btn.configure(text="Close / بستن" if self.help_open else "Help / راهنما")
    def build_dictation(self):
        f=self.dict_frame
        buttons=ttk.Frame(f,style="Base.TFrame");buttons.pack(fill="x")
        self.rec_btn=[]
        for i in range(2):
            b=ttk.Button(buttons,style="Record.TButton",command=lambda i=i:self.record(i));b.pack(side="left",fill="x",expand=True,padx=(0,3));self.rec_btn.append(b)
        ttk.Button(buttons,text="Stop",style="Quiet.TButton",command=self.stop).pack(side="right")
        self.status=tk.StringVar(value="Ready / آماده")
        ttk.Label(f,textvariable=self.status,style="Muted.TLabel",wraplength=365).pack(fill="x",pady=(5,2))
        self.strip=ttk.Progressbar(f,mode="indeterminate");self.strip.pack(fill="x",pady=(0,4));self.strip.stop()
        txt=ttk.Frame(f,style="Base.TFrame");txt.pack(fill="x")
        scroll=ttk.Scrollbar(txt,orient="vertical",style="Slim.Vertical.TScrollbar")
        self.transcript=tk.Text(txt,height=7,wrap="word",bg=CARD,fg=FG,insertbackground=FG,highlightthickness=0,bd=0,padx=8,pady=8,yscrollcommand=scroll.set,font=("DejaVu Sans",12))
        scroll.config(command=self.transcript.yview);scroll.pack(side="right",fill="y");self.transcript.pack(side="left",fill="both",expand=True)
        row=ttk.Frame(f,style="Base.TFrame");row.pack(fill="x",pady=4)
        ttk.Button(row,text="Copy / کپی",style="Quiet.TButton",command=self.copy).pack(side="left")
        ttk.Button(row,text="Clear / پاک",style="Quiet.TButton",command=lambda:self.transcript.delete("1.0","end")).pack(side="left",padx=3)
        ttk.Button(row,text="Languages / زبان",style="Quiet.TButton",command=self.languages_dialog).pack(side="left")
        ttk.Button(row,text="Hotkeys",style="Quiet.TButton",command=self.hotkeys_dialog).pack(side="right")
        ttk.Checkbutton(f,text="Auto copy / کپی خودکار (clipboard)",variable=self.auto_copy,command=self.copy_pref).pack(anchor="w",pady=(0,3))
        self.hint=tk.StringVar(value="Clipboard paste only / درج دستی")
        ttk.Label(f,textvariable=self.hint,style="Muted.TLabel",wraplength=365).pack(fill="x")
        self.labels()
    def labels(self):
        for i,b in enumerate(self.rec_btn):
            lang=self.pair[i];shortcut="Ctrl+Shift+"+self.keys["record"+str(i+1)][1];b.configure(text=f"● {catalog.LANGUAGES[lang]['name'][:23]}\n{shortcut}")
    def copy_pref(self):
        if self.auto_copy.get() and not messagebox.askyesno("Auto copy / کپی خودکار","Copy each completed transcript to the clipboard? Your desktop clipboard history may retain it. No keys will be injected.",parent=self.root):self.auto_copy.set(False)
        self.save()
    def copy(self):
        text=self.transcript.get("1.0","end-1c")
        if not text.strip():return
        self.root.clipboard_clear();self.root.clipboard_append(text);self.root.update_idletasks()
        self.status.set("Copied • paste manually / کپی شد")
    def record(self,i):
        if self.recording:
            self.stop();return
        if self.busy or self.download_busy:return
        if not catalog.cached_size_ok(self.pair[i]):
            self.status.set("Download selected language first / ابتدا مدل را دانلود کنید");return
        self.status.set("Opening microphone / آماده‌سازی میکروفون")
        rec=Recorder(self.pair[i],self.events)
        try:rec.start()
        except Exception as exc:self.status.set("Microphone unavailable: "+str(exc)[:130]);return
        self.recording=rec;self.record_slot=i;self.started=time.monotonic();self.busy=True
        self.rec_btn[i].configure(text="■ Stop / توقف")
    def stop(self):
        if not self.recording:return
        rec=self.recording;self.recording=None;self.record_slot=None;self.labels();self.status.set("Processing locally / پردازش محلی");self.strip.start(13)
        try:rec.finish()
        except Exception as exc:
            self.strip.stop();self.busy=False;self.status.set("Audio error: "+str(exc)[:120]);rec.engine.close()
    def languages_dialog(self):
        if self.busy or self.download_busy:return
        win=tk.Toplevel(self.root);win.title("Languages / زبان‌ها");win.configure(bg=BG);win.transient(self.root);win.resizable(True,False)
        options={f"{v['name']}  [{k}]":k for k,v in catalog.LANGUAGES.items()}
        labels={k:v for v,k in options.items()};values=list(options);vars=[tk.StringVar(value=labels[x]) for x in self.pair]
        for i,v in enumerate(vars):
            ttk.Label(win,text=f"Language {i+1}",style="Muted.TLabel").pack(anchor="w",padx=10,pady=3)
            ttk.Combobox(win,textvariable=v,values=values,state="readonly",width=42).pack(fill="x",padx=10,pady=3)
        def apply():
            choice=tuple(options[v.get()] for v in vars)
            try:catalog.validate_selection(choice)
            except ValueError as exc:messagebox.showerror("Languages",str(exc),parent=win);return
            win.destroy();self.download_busy=True;self.status.set("Checking and downloading models / بررسی مدل");self.strip.start(13)
            def work():
                try:catalog.ensure_selected(choice,progress=lambda s:self.events.put(("download-status",s)));catalog.save_selection(choice,self.config_dir/"languages.json");self.events.put(("languages",choice))
                except Exception as exc:self.events.put(("download-error",str(exc)[:180]))
            threading.Thread(target=work,daemon=True).start()
        ttk.Button(win,text="Download & apply",style="Quiet.TButton",command=apply).pack(padx=10,pady=10)
    def hotkeys_dialog(self):
        if self.busy or self.download_busy:return
        if not real_x11():
            messagebox.showinfo("Wayland shortcuts","Set your desktop shortcuts to:\n"+str(ROOT/"run-linux.sh")+" --toggle\n"+str(ROOT/"run-linux.sh")+" --record 1\n"+str(ROOT/"run-linux.sh")+" --record 2",parent=self.root);return
        win=tk.Toplevel(self.root);win.title("X11 hotkeys");win.configure(bg=BG);win.transient(self.root)
        vals={}
        for name,p in self.keys.items():
            row=ttk.Frame(win,style="Base.TFrame");row.pack(fill="x",padx=8,pady=4)
            ttk.Label(row,text=name+"  Ctrl+Shift",style="Muted.TLabel").pack(side="left");v=tk.StringVar(value=p[1]);vals[name]=v
            ttk.Combobox(row,width=7,state="readonly",values=KEYS,textvariable=v).pack(side="right")
        def apply():
            try:keys=validate_hotkeys({k:("Ctrl + Shift",v.get()) for k,v in vals.items()})
            except ValueError as exc:messagebox.showerror("Hotkeys",str(exc),parent=win);return
            ok,msg=self.hotkeys.rebind(keys)
            if ok:
                self.keys=keys;atomic_json(self.config_dir/"hotkeys.json",keys);self.labels();win.destroy()
            else:messagebox.showwarning("Hotkeys",msg,parent=win)
            self.hint.set(msg)
        ttk.Button(win,text="Apply",style="Quiet.TButton",command=apply).pack(pady=8)
    def save(self):
        if self.test:return
        try:atomic_json(self.config_dir/"panel.json",dict(**self.expanded,top=self.top,auto_copy=self.auto_copy.get(),opacity=self.opacity.get(),width=self.root.winfo_width(),height=self.root.winfo_height()))
        except OSError:pass
    def hide(self):
        self.save()
        if self.tray and self.tray.ready:self.root.withdraw()
        else:self.root.iconify()
    def show(self):
        self.root.deiconify();self.root.lift()
    def poll(self):
        if self.closed:return
        if self.recording:
            elapsed=time.monotonic()-self.started;self.status.set(f"● Recording / ضبط   {int(elapsed)}s / {MAX_SECONDS}s")
            if elapsed>=MAX_SECONDS:self.stop()
        for _ in range(30):
            try:m=self.events.get_nowait()
            except queue.Empty:break
            if m=="show":
                self.show()
            elif m=="toggle":
                if self.root.state()=="normal":self.hide()
                else:self.show()
            elif m=="exit":self.exit()
            elif m=="record1":self.record(0)
            elif m=="record2":self.record(1)
            elif m=="stop":self.stop()
            elif isinstance(m,tuple):
                kind=m[0]
                if kind=="transcript":
                    self.busy=False;self.strip.stop();self.transcript.delete("1.0","end");self.transcript.insert("1.0",m[1]);self.status.set("Ready • Copy / آماده کپی"+(" • audio overflow" if m[2] else ""))
                    if self.auto_copy.get() and m[1].strip():self.copy()
                    else:
                        self.expanded["dictation"]=True;self.refresh_sections();self.show()
                elif kind=="record-error":self.busy=False;self.strip.stop();self.status.set("Error: "+m[1])
                elif kind=="download-status":self.status.set(m[1])
                elif kind=="languages":self.download_busy=False;self.strip.stop();self.pair=tuple(m[1]);self.labels();self.progress.refresh(force=True);self.status.set("Languages verified / زبان‌ها آماده")
                elif kind=="download-error":self.download_busy=False;self.strip.stop();self.status.set("Download failed: "+m[1])
        self.timer=self.root.after(70,self.poll)
    def exit(self):
        if self.busy or self.download_busy:
            self.status.set("Stop recording or wait until processing completes / ابتدا پردازش تمام شود");return
        self.closed=True;self.save();self.progress.close();self.hotkeys.close()
        if self.tray:self.tray.close()
        try:self.root.after_cancel(self.timer)
        except tk.TclError:pass
        self.root.destroy()

def self_test():
    from progress_test_support import run_gui_test
    run_gui_test(App)
def main():
    parser=argparse.ArgumentParser(description=__doc__);g=parser.add_mutually_exclusive_group();g.add_argument("--toggle",action="store_true");g.add_argument("--record",choices=["1","2"]);g.add_argument("--stop",action="store_true");g.add_argument("--self-test",action="store_true");g.add_argument("--transcribe-file",type=Path);g.add_argument("--doctor",action="store_true");parser.add_argument("--language",default="fa")
    args=parser.parse_args()
    if args.self_test:self_test();return
    if args.transcribe_file:print(recognize(args.transcribe_file,args.language));return
    if args.doctor:
        import sounddevice as sd
        from linux_engine import node_path
        print(json.dumps({"node":node_path(),"portaudio":sd.get_portaudio_version()[1],"input_devices":sum(1 for d in sd.query_devices() if d["max_input_channels"]>0),"native_x11":real_x11(),"languages":catalog.load_selection(CONFIG/"languages.json")[0]},ensure_ascii=False));return
    private_dir(CONFIG);private_dir(STATE);private_dir(PROGRESS)
    events=queue.Queue();ctl=LocalControl(RUNTIME,events);command="record"+args.record if args.record else "stop" if args.stop else "toggle" if args.toggle else "show"
    if not ctl.primary:
        if not ctl.forward(command):raise SystemExit("Gholam instance did not respond")
        return
    if args.stop:ctl.close();return
    try:
        root=tk.Tk();app=App(root,events)
        if args.record:events.put(command)
        root.mainloop()
    finally:ctl.close()
if __name__=="__main__":main()

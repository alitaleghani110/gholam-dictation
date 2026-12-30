"""Gholam Dictation — private, opt-in local voice typing for Windows."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import json, math, os, queue, shutil, subprocess, sys, tempfile, threading, time, wave
import tkinter as tk
from tkinter import ttk
import sounddevice as sd

HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
CLI=ROOT/"bin"/"tinyasr"/"transcribe.cjs"
MAX_SECONDS=120
ACTIONS={1:"fa",2:"en",3:"show"}
ORDER=("show","fa","en")
LABELS={"show":"Panel / پنل","fa":"Persian / فارسی","en":"English / انگلیسی"}
MODIFIERS={"Ctrl + Alt":3,"Ctrl + Shift":6,"Ctrl + Alt + Shift":7}
FUNCTION_KEYS=tuple(f"F{i}" for i in range(1,12))
DEFAULT_KEYS={"show":("Ctrl + Alt","F7"),"fa":("Ctrl + Alt","F9"),"en":("Ctrl + Alt","F10")}
CONFIG_FILE=Path(os.environ.get("LOCALAPPDATA",str(Path.home()))) / "GholamDictation" / "hotkeys.json"
REBIND_MSG=0x8001

def validate_hotkeys(value):
    if not isinstance(value,dict) or set(value)!=set(ORDER):
        raise ValueError("Choose one shortcut for each of the three actions.")
    result={}
    for action in ORDER:
        pair=value[action]
        if not isinstance(pair,(list,tuple)) or len(pair)!=2 or not all(isinstance(x,str) for x in pair):
            raise ValueError("Invalid shortcut format.")
        mod,key=pair
        if mod not in MODIFIERS or key not in FUNCTION_KEYS:
            raise ValueError("Use Ctrl with Alt and/or Shift + F1–F11. F12 and Win keys are not supported.")
        result[action]=(mod,key)
    if len(set(result.values()))!=3: raise ValueError("Shortcuts must be different.")
    return result

def key_label(pair): return " + ".join(pair)
def load_hotkeys(path=CONFIG_FILE):
    try:
        return validate_hotkeys(json.loads(path.read_text(encoding="utf-8"))),""
    except FileNotFoundError: return DEFAULT_KEYS.copy(),""
    except (OSError,ValueError,TypeError):
        return DEFAULT_KEYS.copy(),"Invalid saved shortcuts; defaults restored."

def save_hotkeys(keys,path=CONFIG_FILE):
    value=validate_hotkeys(keys); path.parent.mkdir(parents=True,exist_ok=True)
    fd,tmp=tempfile.mkstemp(prefix=".hotkeys-",dir=path.parent)
    try:
        with os.fdopen(fd,"w",encoding="utf-8") as f: json.dump(value,f,indent=2)
        os.replace(tmp,path)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)

def keycode(pair): return MODIFIERS[pair[0]],0x70+int(pair[1][1:])-1

def register_set(config,register):
    active=[]; failures=[]
    for i,action in ACTIONS.items():
        mods,vk=keycode(config[action])
        if register(i,mods|0x4000,vk): active.append(i)
        else: failures.append(action)
    return active,failures

def transactional_rebind(old,active,proposed,register,unregister):
    # Validate before relinquishing any old hotkey. Only unregister IDs owned by us.
    proposed=validate_hotkeys(proposed)
    if proposed==old and len(active)==3: return old,list(active),[],[]
    for i in active: unregister(i)
    new_ids,failures=register_set(proposed,register)
    if not failures: return proposed,new_ids,[],[]
    for i in new_ids: unregister(i)
    old_ids,rollback_failures=register_set(old,register)
    return old,old_ids,failures,rollback_failures
U=C.WinDLL("user32",use_last_error=True)
K=C.WinDLL("kernel32",use_last_error=True)
U.GetForegroundWindow.restype=W.HWND
U.GetWindowThreadProcessId.argtypes=[W.HWND,C.POINTER(W.DWORD)]
U.GetWindowThreadProcessId.restype=W.DWORD
U.GetWindowTextW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
U.GetWindowTextLengthW.argtypes=[W.HWND]
U.GetWindowTextLengthW.restype=C.c_int
U.GetAsyncKeyState.restype=C.c_short
K.GetCurrentThreadId.restype=W.DWORD
K.CreateEventW.argtypes=[C.c_void_p,W.BOOL,W.BOOL,W.LPCWSTR]
K.CreateEventW.restype=W.HANDLE
K.SetEvent.argtypes=[W.HANDLE]
K.WaitForSingleObject.argtypes=[W.HANDLE,W.DWORD]
K.WaitForSingleObject.restype=W.DWORD
K.CloseHandle.argtypes=[W.HANDLE]
class GUIINFO(C.Structure):
    _fields_=[("cbSize",W.DWORD),("flags",W.DWORD),("hwndActive",W.HWND),
              ("hwndFocus",W.HWND),("hwndCapture",W.HWND),("hwndMenuOwner",W.HWND),
              ("hwndMoveSize",W.HWND),("hwndCaret",W.HWND),("rcCaret",W.RECT)]
U.GetGUIThreadInfo.argtypes=[W.DWORD,C.POINTER(GUIINFO)]
U.RegisterHotKey.argtypes=[W.HWND,C.c_int,W.UINT,W.UINT]
U.UnregisterHotKey.argtypes=[W.HWND,C.c_int]
U.GetMessageW.argtypes=[C.POINTER(W.MSG),W.HWND,W.UINT,W.UINT]
U.GetMessageW.restype=C.c_int
U.PostThreadMessageW.argtypes=[W.DWORD,W.UINT,W.WPARAM,W.LPARAM]
U.keybd_event.argtypes=[W.BYTE,W.BYTE,W.DWORD,C.c_size_t]

def node_path():
    custom=os.environ.get("GHOLAM_NODE")
    if custom and Path(custom).is_file():
        return custom
    p=shutil.which("node.exe")
    if p: return p
    raise RuntimeError("Install Node.js 24 and ensure node.exe is on PATH.")

def recognize(path,lang):
    r=subprocess.run([node_path(),str(CLI),lang,str(path)],
                     stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=240,
                     creationflags=subprocess.CREATE_NO_WINDOW)
    if r.returncode:
        raise RuntimeError(r.stderr.decode("utf-8",errors="replace")[-600:])
    j=json.loads(r.stdout.decode("utf-8"))
    if not isinstance(j.get("text"),str):
        raise RuntimeError("Invalid transcription result.")
    return j["text"].strip()

def snapshot():
    h=U.GetForegroundWindow()
    if not h: return None
    b=C.create_unicode_buffer(U.GetWindowTextLengthW(h)+1)
    U.GetWindowTextW(h,b,len(b))
    # Limit injection to a deliberately focused ChatGPT/Codex window.
    if not any(s in b.value.casefold() for s in ("chatgpt","codex")):
        return None
    thread=U.GetWindowThreadProcessId(h,None)
    info=GUIINFO(); info.cbSize=C.sizeof(info)
    if not U.GetGUIThreadInfo(thread,C.byref(info)) or not info.hwndFocus:
        return None
    return (h,info.hwndFocus,b.value)

def safe_to_paste(target):
    return target is not None and snapshot()==target and not any(
        U.GetAsyncKeyState(k)&0x8000 for k in (0x10,0x11,0x12,0x5B,0x5C))

def paste(target):
    if not safe_to_paste(target): return False
    # Paste ONLY; never press Enter, click Send, or switch windows.
    U.keybd_event(0x11,0,0,0)
    try:
        U.keybd_event(0x56,0,0,0)
        U.keybd_event(0x56,0,2,0)
    finally:
        U.keybd_event(0x11,0,2,0)
    return True

def hotkey_loop(events,ready,commands,config):
    registered=[]
    def register(i,mods,vk): return bool(U.RegisterHotKey(None,i,mods,vk))
    def unregister(i): U.UnregisterHotKey(None,i)
    try:
        msg=W.MSG(); U.PeekMessageW(C.byref(msg),None,0,0,0)
        tid=K.GetCurrentThreadId()
        registered,failures=register_set(config,register)
        ready.put((tid,list(registered),failures))
        while True:
            result=U.GetMessageW(C.byref(msg),None,0,0)
            if result<=0: break
            if msg.message==REBIND_MSG:
                try: proposed=commands.get_nowait()
                except queue.Empty: continue
                config,registered,failures,rollback=transactional_rebind(config,registered,proposed,register,unregister)
                events.put(("rebind",config.copy(),list(registered),failures,rollback))
            elif msg.message==0x0312 and msg.wParam in registered:
                action=ACTIONS[msg.wParam]; mods,vk=keycode(config[action])
                if (int(msg.lParam)&0x000F)==mods and ((int(msg.lParam)>>16)&0xFFFF)==vk:
                    events.put(("hotkey",action,snapshot()))
    finally:
        for i in registered: unregister(i)

def write_audio(path, chunks, rate):
    raw=b"".join(chunks)
    if not raw: raise RuntimeError("No audio was captured.")
    if rate!=16000:
        import numpy as np
        from scipy.signal import resample_poly
        g=math.gcd(rate,16000)
        data=np.frombuffer(raw,dtype="<i2").astype(np.float32)
        data=resample_poly(data,16000//g,rate//g)
        raw=np.clip(np.rint(data),-32768,32767).astype("<i2").tobytes()
    with wave.open(str(path),"wb") as w:
        w.setparams((1,2,16000,0,"NONE","not compressed"))
        w.writeframes(raw)

class Tray:
    def __init__(self,events):
        import pystray
        from PIL import Image,ImageDraw
        self.events=events; self.ready=threading.Event()
        self.icons={}
        for state,color in [("idle","#167b72"),("recording","#c72f35"),("processing","#bb7b16")]:
            im=Image.new("RGBA",(64,64),(0,0,0,0)); d=ImageDraw.Draw(im)
            d.rounded_rectangle((2,2,62,62),radius=15,fill=color)
            d.rounded_rectangle((25,11,39,39),radius=7,fill="white")
            d.arc((18,23,46,48),0,180,fill="white",width=4)
            d.line((32,47,32,54),fill="white",width=4); d.line((23,54,41,54),fill="white",width=4)
            self.icons[state]=im
        def event(name):
            return lambda icon,item:events.put((name,))
        self.icon=pystray.Icon("GholamTinyASR",self.icons["idle"],"TinyASR - microphone off",
            menu=pystray.Menu(pystray.MenuItem("Show panel",event("show"),default=True),
                              pystray.MenuItem("Hide panel",event("hide")),
                              pystray.MenuItem("Exit TinyASR",event("quit"))))
        def setup(icon):
            icon.visible=True; self.ready.set()
        self.thread=threading.Thread(target=lambda:self.icon.run(setup=setup),daemon=True)
        self.thread.start()
    def change(self,state):
        if not self.ready.is_set(): return
        self.icon.icon=self.icons.get(state,self.icons["idle"])
        self.icon.title={"idle":"TinyASR - microphone off","recording":"TinyASR - RECORDING","processing":"TinyASR - processing; microphone off"}.get(state,"TinyASR")
    def stop(self):
        if self.ready.is_set(): self.icon.stop()
        self.thread.join(timeout=2)

class App:
    def __init__(self,root,test=False):
        self.root=root; self.events=queue.Queue(); self.ready=queue.Queue(); self.commands=queue.Queue()
        self.config,self.config_warning=(DEFAULT_KEYS.copy(),"") if test else load_hotkeys()
        self.settings=None; self.pending=False
        self.state="idle"; self.stream=None; self.chunks=[]; self.target=None
        self.limit=0; self.discard=False; self.warning=None; self.tray=None; self.show_event=None; self.exiting=False; self.test=test
        root.title("Gholam Dictation")
        root.geometry("540x565"); root.minsize(520,550); root.configure(bg="#101e29")
        root.attributes("-topmost",True)
        style=ttk.Style(root); style.theme_use("clam")
        style.configure("Base.TFrame",background="#101e29")
        style.configure("Card.TFrame",background="#203745")
        style.configure("Header.TLabel",background="#101e29",foreground="#f3f8f6",font=("Segoe UI",19,"bold"))
        style.configure("Sub.TLabel",background="#101e29",foreground="#a8c0c6",font=("Segoe UI",10))
        style.configure("Keys.TLabel",background="#203745",foreground="#d5e7e4",font=("Segoe UI",10,"bold"))
        style.configure("Action.TButton",font=("Segoe UI",10,"bold"),padding=(13,9),background="#1c8179",foreground="#ffffff",borderwidth=0)
        style.map("Action.TButton",background=[("active","#27978d"),("disabled","#344b54")])
        style.configure("Quiet.TButton",padding=(10,8),background="#2d4552",foreground="#e9f4f3",borderwidth=0)
        style.map("Quiet.TButton",background=[("active","#3a5361"),("disabled","#253943")])
        style.configure("Opt.TCheckbutton",background="#101e29",foreground="#c4d9d9")
        outer=ttk.Frame(root,padding=20,style="Base.TFrame"); outer.pack(fill="both",expand=True)
        header=ttk.Frame(outer,style="Base.TFrame"); header.pack(fill="x")
        ttk.Label(header,text="GHOLAM DICTATION",style="Header.TLabel").pack(side="left")
        self.settings_button=ttk.Button(header,text="Hotkeys",style="Quiet.TButton",command=self.open_settings)
        self.settings_button.pack(side="right")
        ttk.Label(outer,text="Private by design  •  فارسی / English  •  TinyASR",style="Sub.TLabel").pack(anchor="w",pady=(4,13))
        ttk.Label(outer,text="KEYBOARD SHORTCUTS  •  میانبرها",style="Sub.TLabel").pack(anchor="w",pady=(0,5))
        shortcuts=tk.Frame(outer,bg="#101e29"); shortcuts.pack(fill="x")
        self.key_cards={}
        descriptions={"show":("PANEL","Open / hide","#a7c7d6"),
                      "fa":("فارسی","شروع / توقف ضبط","#84eac7"),
                      "en":("ENGLISH","Start / stop recording","#8dc9ff")}
        for col,action in enumerate(ORDER):
            shortcuts.grid_columnconfigure(col,weight=1,uniform="shortcut")
            title,detail,color=descriptions[action]
            box=tk.Frame(shortcuts,bg="#203745",highlightbackground="#35535e",highlightthickness=1)
            box.grid(row=0,column=col,sticky="nsew",padx=(0,6) if col!=2 else 0)
            tk.Label(box,text=title,bg="#203745",fg=color,font=("Segoe UI",10,"bold")).pack(pady=(8,4))
            key=tk.Label(box,text=key_label(self.config[action]),bg="#142833",fg="#f1faf8",
                         font=("Segoe UI",10,"bold"),padx=5,pady=5)
            key.pack(fill="x",padx=6)
            tk.Label(box,text=detail,bg="#203745",fg="#bed0d3",font=("Segoe UI",9)).pack(pady=(5,8))
            self.key_cards[action]=key
            for widget in (box,key): widget.bind("<Button-1>",lambda event:self.open_settings())
        self.keys=tk.Label(outer,text="",bg="#101e29",fg="#eecb74",font=("Segoe UI",9),wraplength=485,justify="left")
        self.status=tk.StringVar(value="READY  •  microphone off")
        self.indicator=tk.Label(outer,textvariable=self.status,fg="#83e9ca",bg="#101e29",
                                anchor="w",font=("Segoe UI",10,"bold"),wraplength=480,justify="left")
        self.indicator.pack(fill="x",pady=(10,0))
        row=ttk.Frame(outer,style="Base.TFrame"); row.pack(fill="x",pady=(13,4))
        self.fa=ttk.Button(row,text="Record فارسی",style="Action.TButton",command=lambda:self.toggle("fa",None)); self.fa.pack(side="left",fill="x",expand=True)
        self.en=ttk.Button(row,text="Record English",style="Action.TButton",command=lambda:self.toggle("en",None)); self.en.pack(side="left",fill="x",expand=True,padx=6)
        self.stop=ttk.Button(row,text="Stop",style="Quiet.TButton",command=self.finish); self.stop.pack(side="left")
        self.cancel=ttk.Button(row,text="Cancel",style="Quiet.TButton",command=self.abort); self.cancel.pack(side="left",padx=(5,0))
        ttk.Label(outer,text="TRANSCRIPT  •  Review before sending",style="Sub.TLabel").pack(anchor="w",pady=(12,4))
        self.text=tk.Text(outer,height=5,font=("Segoe UI",12),wrap="word",undo=True,bg="#203745",fg="#f1faf8",insertbackground="#ffffff",relief="flat",padx=12,pady=10,highlightthickness=1,highlightbackground="#35535e")
        self.text.pack(fill="both",expand=True)
        row2=ttk.Frame(outer,style="Base.TFrame"); row2.pack(fill="x",pady=(12,0))
        ttk.Button(row2,text="Copy text",style="Quiet.TButton",command=self.copy).pack(side="left")
        self.auto=tk.BooleanVar(value=True)
        ttk.Checkbutton(row2,text="Paste only to unchanged ChatGPT window",style="Opt.TCheckbutton",variable=self.auto).pack(side="left",padx=8)
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.controls()
        if test:
            self.thread=None; self.tid=None; self.registered=[]
            self.fa.configure(state="disabled"); self.en.configure(state="disabled")
            return
        self.thread=threading.Thread(target=hotkey_loop,args=(self.events,self.ready,self.commands,self.config),daemon=True); self.thread.start()
        self.tid,self.registered,failures=self.ready.get(timeout=5)
        self.refresh_keys()
        if self.config_warning:
            self.keys.config(text=self.config_warning); self.keys.pack(fill="x",before=self.indicator)
        if not test:
            self.tray=Tray(self.events)
            root.protocol("WM_DELETE_WINDOW",self.hide)
            root.bind("<Unmap>",self.on_unmap,add="+")
            root.after(100,self.poll)
            root.after(1200,self.tray_check)
    def refresh_keys(self):
        for action,key in self.key_cards.items():
            label=key_label(self.config[action])
            active=self.test or any(ACTIONS[i]==action for i in self.registered)
            key.config(text=label if active else label+"  !",fg="#f1faf8" if active else "#eecb74")
        if not self.test and len(self.registered)!=3:
            unavailable=[LABELS[a] for i,a in ACTIONS.items() if i not in self.registered]
            self.keys.config(text="Unavailable: "+", ".join(unavailable)+". Use Hotkeys to change.")
            self.keys.pack(fill="x",before=self.indicator)
        else: self.keys.pack_forget()
    def open_settings(self):
        if self.state!="idle" or self.pending: return
        if self.settings is not None:
            self.settings.lift(); return
        w=tk.Toplevel(self.root); self.settings=w
        w.title("Gholam • Hotkeys"); w.configure(bg="#101e29"); w.attributes("-topmost",True)
        w.geometry("530x355"); w.resizable(False,False)
        w.transient(self.root); w.grab_set()
        frame=ttk.Frame(w,padding=20,style="Base.TFrame"); frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="CUSTOMIZE HOTKEYS",style="Header.TLabel").pack(anchor="w")
        ttk.Label(frame,text="Choose a modifier and an F-key for each action.",style="Sub.TLabel").pack(anchor="w",pady=(4,14))
        grid=ttk.Frame(frame,style="Base.TFrame"); grid.pack(fill="x")
        for c,title in enumerate(("Action","Modifiers","Function key")):
            ttk.Label(grid,text=title,style="Sub.TLabel").grid(row=0,column=c,sticky="w",padx=4)
        self.setting_vars={}; self.setting_widgets=[]
        for r,action in enumerate(ORDER,1):
            ttk.Label(grid,text=LABELS[action],style="Sub.TLabel").grid(row=r,column=0,sticky="w",pady=8,padx=4)
            m=tk.StringVar(value=self.config[action][0]); k=tk.StringVar(value=self.config[action][1])
            combo=ttk.Combobox(grid,textvariable=m,values=tuple(MODIFIERS),state="readonly",width=20)
            combo.grid(row=r,column=1,padx=4)
            key=ttk.Combobox(grid,textvariable=k,values=FUNCTION_KEYS,state="readonly",width=8)
            key.grid(row=r,column=2,padx=4)
            self.setting_vars[action]=(m,k); self.setting_widgets.extend((combo,key))
        self.settings_hint=tk.Label(frame,text="Two or three modifiers • F1–F11 • No duplicates\nWindows checks availability before applying changes.",
                                     bg="#101e29",fg="#a8c0c6",justify="left",wraplength=480,font=("Segoe UI",9))
        self.settings_hint.pack(fill="x",pady=(14,9))
        row=ttk.Frame(frame,style="Base.TFrame"); row.pack(fill="x")
        def defaults():
            for a,(m,k) in self.setting_vars.items(): m.set(DEFAULT_KEYS[a][0]); k.set(DEFAULT_KEYS[a][1])
        self.defaults_button=ttk.Button(row,text="Defaults",style="Quiet.TButton",command=defaults); self.defaults_button.pack(side="left")
        self.save_button=ttk.Button(row,text="Save shortcuts",style="Action.TButton",command=self.apply_settings); self.save_button.pack(side="right")
        self.close_button=ttk.Button(row,text="Cancel",style="Quiet.TButton",command=self.close_settings); self.close_button.pack(side="right",padx=6)
        w.protocol("WM_DELETE_WINDOW",self.close_settings); w.focus_force()
    def close_settings(self):
        if self.pending: return
        if self.settings is not None:
            self.settings.grab_release(); self.settings.destroy(); self.settings=None
    def apply_settings(self):
        try: proposed=validate_hotkeys({a:(m.get(),k.get()) for a,(m,k) in self.setting_vars.items()})
        except ValueError as e:
            self.settings_hint.config(text=str(e),fg="#ff8b89"); return
        if self.test:
            # Preview exercises visual updates without touching system shortcuts or storage.
            self.config=proposed; self.refresh_keys(); self.close_settings(); return
        self.pending=True
        for widget in self.setting_widgets: widget.config(state="disabled")
        for button in (self.save_button,self.close_button,self.defaults_button): button.config(state="disabled")
        self.settings_hint.config(text="Checking Windows shortcut availability…",fg="#83e9ca")
        self.commands.put(proposed)
        if not U.PostThreadMessageW(self.tid,REBIND_MSG,0,0):
            try: self.commands.get_nowait()
            except queue.Empty: pass
            self.rebind_done(self.config,self.registered,list(ORDER),[])
    def rebind_done(self,config,registered,failures,rollback):
        self.config=config; self.registered=registered; self.pending=False; self.refresh_keys(); self.health()
        if self.settings is None: return
        for widget in self.setting_widgets: widget.config(state="readonly")
        for button in (self.save_button,self.close_button,self.defaults_button): button.config(state="normal")
        if failures:
            msg="Unavailable: "+", ".join(LABELS[a] for a in failures)+". Previous settings kept."
            if rollback: msg+=" Some old keys could not be reclaimed; use buttons."
            self.settings_hint.config(text=msg,fg="#ff8b89"); return
        try: save_hotkeys(config)
        except OSError:
            self.settings_hint.config(text="Applied for this session; settings file could not be saved.",fg="#eecb74"); return
        self.close_settings(); self.set_status("Shortcuts saved • microphone off")
    def health(self):
        if self.test: return
        # Diagnostic state only; no microphone data, text, or clipboard contents.
        try:
            (HERE/"runtime-state.json").write_text(json.dumps({
                "pid":os.getpid(),"state":self.state,
                "panel":self.root.state(),"hotkeys":self.registered,
                "tray_ready":bool(self.tray and self.tray.ready.is_set())}),encoding="utf-8")
        except OSError: pass
    def tray_check(self):
        if not self.tray or not self.tray.ready.is_set():
            self.show(); self.set_status("Tray unavailable; keep panel open","#b21c1c")
        self.health()
    def show(self):
        self.root.deiconify(); self.root.lift(); self.root.focus_force()
        self.health()
    def hide(self):
        if self.settings is not None: return
        if self.tray and self.tray.ready.is_set():
            self.root.withdraw(); self.health()
        else:
            self.root.iconify()
    def on_unmap(self,event):
        if event.widget==self.root and self.root.state()=="iconic" and self.tray and self.tray.ready.is_set():
            self.root.after_idle(self.hide)
    def toggle_panel(self):
        if self.root.state() in ("withdrawn","iconic"): self.show()
        else: self.hide()
    def request_exit(self):
        if self.pending: return
        self.close_settings()
        self.exiting=True
        if self.state=="processing":
            self.abort()
        else:
            self.close()
    def controls(self):
        idle=self.state=="idle"; recording=self.state=="recording"
        self.fa.configure(state="normal" if idle else "disabled")
        self.en.configure(state="normal" if idle else "disabled")
        self.stop.configure(state="normal" if recording else "disabled")
        self.cancel.configure(state="normal" if not idle else "disabled")
        self.settings_button.configure(state="normal" if idle else "disabled")
    def set_status(self,txt,colour="#006b45"):
        palette={"#006b45":"#83e9ca","#b21c1c":"#ff8b89","#815c00":"#f5cb70"}
        self.status.set(txt); self.indicator.configure(fg=palette.get(colour,colour))
        if self.tray:
            self.tray.change(self.state)
        self.health()
    def copy(self):
        value=self.text.get("1.0","end-1c")
        if value:
            self.root.clipboard_clear(); self.root.clipboard_append(value)
            self.root.update_idletasks()
            self.set_status("Copied — paste with Ctrl+V")
    def toggle(self,lang,target):
        if self.state=="recording":
            self.finish()
        elif self.state=="idle":
            self.start(lang,target)
    def start(self,lang,target):
        self.chunks=[]; self.warning=None; self.target=target if self.auto.get() else None
        self.lang=lang; self.discard=False
        try:
            dev=sd.query_devices(kind="input")
            self.rate=16000
            try: sd.check_input_settings(channels=1,dtype="int16",samplerate=self.rate)
            except sd.PortAudioError: self.rate=int(dev["default_samplerate"])
            def collect(indata,frames,timing,status):
                if status: self.warning=str(status)
                self.chunks.append(bytes(indata))
            self.stream=sd.RawInputStream(samplerate=self.rate,channels=1,dtype="int16",callback=collect)
            self.stream.start()
            self.state="recording"; self.limit=time.monotonic()+MAX_SECONDS
            self.set_status(f"RECORDING {lang.upper()} — press hotkey again or Stop", "#b21c1c")
        except Exception as e:
            if self.stream:
                try: self.stream.close()
                except Exception: pass
            self.stream=None; self.chunks=[]; self.target=None
            self.state="idle"; self.set_status("Microphone unavailable: "+str(e)[:160],"#b21c1c")
        self.controls()
    def close_stream(self):
        if self.stream:
            try: self.stream.stop()
            finally: self.stream.close(); self.stream=None
    def finish(self):
        if self.state!="recording": return
        try: self.close_stream()
        except Exception as e:
            self.state="idle"; self.chunks=[]; self.target=None
            self.set_status("Capture error: "+str(e)[:150],"#b21c1c"); self.controls(); return
        raw=self.chunks; self.chunks=[]; rate=self.rate; lang=self.lang
        self.state="processing"; self.set_status("Transcribing locally — microphone off","#815c00"); self.controls()
        def worker():
            try:
                # Local temp only; cleanup occurs on success or error.
                with tempfile.TemporaryDirectory(prefix="gholam-dictation-") as folder:
                    wav=Path(folder)/"audio.wav"; write_audio(wav,raw,rate)
                    result=recognize(wav,lang)
                self.events.put(("result",result))
            except Exception as e: self.events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def abort(self):
        self.target=None
        if self.state=="recording":
            try: self.close_stream()
            except Exception: pass
            self.chunks=[]; self.state="idle"; self.set_status("Cancelled — microphone off"); self.controls()
        elif self.state=="processing":
            self.discard=True; self.set_status("Cancelling result — microphone off")
    def poll(self):
        if self.show_event and K.WaitForSingleObject(self.show_event,0)==0:
            self.show()
        if self.state=="recording" and time.monotonic()>=self.limit:
            self.target=None; self.finish()
        try:
            while True:
                e=self.events.get_nowait()
                if e[0]=="hotkey":
                    if self.settings is not None: continue
                    if e[1]=="show": self.toggle_panel()
                    else: self.toggle(e[1],e[2])
                elif e[0]=="rebind":
                    self.rebind_done(*e[1:])
                elif e[0]=="show":
                    self.show()
                elif e[0]=="hide":
                    self.hide()
                elif e[0]=="quit":
                    self.request_exit()
                    if self.state!="processing": return
                elif e[0]=="result":
                    self.state="idle"; self.controls()
                    if self.discard:
                        self.set_status("Cancelled — microphone off")
                    elif e[1]:
                        self.text.delete("1.0","end"); self.text.insert("1.0",e[1])
                        self.root.clipboard_clear(); self.root.clipboard_append(e[1]); self.root.update_idletasks()
                        sent_to_box=self.auto.get() and paste(self.target)
                        self.set_status("Pasted — review and send yourself" if sent_to_box else "Ready — text copied; paste with Ctrl+V")
                    else: self.set_status("No speech detected — microphone off")
                    self.target=None
                elif e[0]=="error":
                    self.state="idle"; self.controls()
                    self.set_status("Transcription error: "+e[1][:160],"#b21c1c"); self.target=None
        except queue.Empty: pass
        if self.exiting and self.state=="idle":
            self.close(); return
        self.root.after(100,self.poll)
    def close(self):
        if self.pending: return
        self.close_settings()
        if self.state=="processing":
            self.abort(); return
        self.abort()
        if self.thread is not None:
            U.PostThreadMessageW(self.tid,0x0012,0,0)
            self.thread.join(timeout=1)
        if self.tray: self.tray.stop()
        if not self.test:
            try: (HERE/"runtime-state.json").write_text(json.dumps({"pid":os.getpid(),"state":"stopped"}),encoding="utf-8")
            except OSError: pass
        self.root.destroy()

def ui_test():
    root=tk.Tk(); root.withdraw(); app=App(root,test=True); root.update_idletasks()
    app.text.insert("1.0","Preview, \u0633\u0644\u0627\u0645")
    assert app.text.get("1.0","end-1c")=="Preview, \u0633\u0644\u0627\u0645"
    assert app.state=="idle" and app.stream is None and not app.registered
    app.open_settings(); root.update_idletasks()
    app.setting_vars["show"][1].set("F6")
    app.apply_settings()
    assert app.config["show"]==("Ctrl + Alt","F6") and app.settings is None
    assert "F6" in app.key_cards["show"].cget("text")
    app.close(); print("GUI_PREVIEW_TEST_PASS")

if __name__=="__main__":
    if "--ui-test" in sys.argv:
        ui_test()
    elif "--preview" in sys.argv:
        root=tk.Tk(); app=App(root,test=True)
        app.text.insert("1.0","سلام، این یک نمونهٔ تایپ صوتی محلی است.\nHello, this is local voice typing.")
        root.mainloop()
    elif "--transcribe-file" in sys.argv:
        i=sys.argv.index("--transcribe-file")
        lang,path=sys.argv[i+1:i+3]
        if lang not in ("fa","en"): raise ValueError("language must be fa or en")
        print(json.dumps({"text":recognize(Path(path),lang)},ensure_ascii=True))
    else:
        K.CreateMutexW.argtypes=[C.c_void_p,W.BOOL,W.LPCWSTR]
        K.CreateMutexW.restype=W.HANDLE
        mutex=K.CreateMutexW(None,False,"Local\\GholamTinyASRDictation")
        if not mutex: raise C.WinError(C.get_last_error())
        existed=C.get_last_error()==183
        event=K.CreateEventW(None,False,False,r"Local\GholamTinyASRShowPanel")
        if not event:
            K.CloseHandle(mutex); raise C.WinError(C.get_last_error())
        if existed:
            if "--tray" not in sys.argv: K.SetEvent(event)
            K.CloseHandle(event); K.CloseHandle(mutex)
        else:
            try:
                root=tk.Tk()
                if "--tray" in sys.argv: root.withdraw()
                app=App(root); app.show_event=event
                if "--tray" in sys.argv: root.withdraw()
                app.health(); root.mainloop()
            except Exception:
                import traceback
                (HERE/"launch-error.log").write_text(traceback.format_exc(),encoding="utf-8")
                from tkinter import messagebox
                messagebox.showerror("TinyASR","Could not start. See launch-error.log in the dictation folder.")
                raise
            finally:
                K.CloseHandle(event); K.CloseHandle(mutex)





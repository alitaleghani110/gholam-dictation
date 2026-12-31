"""Gholam Suite — local dictation and project tracking in one window and tray."""
import ctypes as C
from ctypes import wintypes as W
from pathlib import Path
import base64, json, math, os, queue, shutil, subprocess, sys, tempfile, threading, time, wave
import tkinter as tk
from tkinter import ttk
import sounddevice as sd
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path.insert(0,str(ROOT/"src"))
from progress_view import ProgressView,atomic_json
from help_view import HelpView
import models_catalog as catalog
from clipboard_guard import protected_copy
from clipboard_guard_fast import protected_copy_seq

CLI=ROOT/"bin"/"tinyasr"/"transcribe.cjs"
FOCUS_PROBE=ROOT/"bin"/"focus-probe-warm.exe"
WARM_CLI=ROOT/"bin"/"tinyasr"/"transcribe-warm.cjs"
STREAM_CLI=ROOT/"bin"/"tinyasr"/"transcribe-stream.cjs"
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
U.GetClassNameW.argtypes=[W.HWND,W.LPWSTR,C.c_int]
U.GetClassNameW.restype=C.c_int
U.GetWindowLongW.argtypes=[W.HWND,C.c_int]
U.GetWindowLongW.restype=C.c_long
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

class WarmRecognizer:
    """Preload one pinned model during recording, use it for that recording only."""
    def __init__(self,lang):
        self.proc=subprocess.Popen([node_path(),str(WARM_CLI),"--warm",lang],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    def close(self):
        if self.proc.poll() is None:
            try:self.proc.terminate()
            except OSError:pass
        try:self.proc.wait(timeout=1)
        except subprocess.TimeoutExpired:pass
    def transcribe(self,path,lang):
        try:
            request=(json.dumps({"file":str(path)})+"\n").encode("utf-8")
            out,err=self.proc.communicate(request,timeout=240)
            lines=[json.loads(line) for line in out.decode("utf-8").splitlines() if line.strip()]
            if self.proc.returncode or len(lines)<2 or lines[0].get("ready") is not True or not isinstance(lines[-1].get("text"),str):
                raise RuntimeError("Warm engine unavailable")
            return lines[-1]["text"].strip()
        except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):
            self.close()
            # Cold fallback, at most once; no remote service.
            return recognize(path,lang)

class StreamRecognizer:
    """One local file session with the same 80,000-sample chunks as the offline API."""
    CHUNK_BYTES=160000
    def __init__(self,lang):
        self.proc=subprocess.Popen([node_path(),str(STREAM_CLI),"--stream",lang],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,creationflags=subprocess.CREATE_NO_WINDOW)
        self.audio=queue.SimpleQueue();self.failed=False;self.finished=False;self.closed=False
        self.lines=[];self.reader=threading.Thread(target=lambda:self.lines.extend(self.proc.stdout.readlines()),daemon=True);self.reader.start()
        self.writer=threading.Thread(target=self._write,daemon=True);self.writer.start()
    def feed(self,data):
        if not self.closed and not self.failed:self.audio.put(data)
    def _send(self,value):
        self.proc.stdin.write((json.dumps(value,separators=(",",":"))+"\n").encode("ascii"));self.proc.stdin.flush()
    def _write(self):
        buf=bytearray()
        try:
            while True:
                data=self.audio.get()
                if data is None:break
                buf.extend(data)
                while len(buf)>=self.CHUNK_BYTES:
                    ch=bytes(buf[:self.CHUNK_BYTES]);del buf[:self.CHUNK_BYTES]
                    self._send({"chunk":base64.b64encode(ch).decode("ascii")})
            if not self.closed:
                if buf:self._send({"chunk":base64.b64encode(buf).decode("ascii")})
                self._send({"finish":True});self.proc.stdin.close()
        except (OSError,ValueError):
            self.failed=True
    def finish_result(self):
        if self.finished:raise RuntimeError("Stream already finished")
        self.finished=True;self.audio.put(None)
        try:
            self.writer.join(timeout=240)
            if self.writer.is_alive() or self.failed:raise RuntimeError("Local stream failed")
            self.proc.wait(timeout=240);self.reader.join(2)
            lines=[json.loads(line.decode("utf-8")) for line in self.lines if line.strip()]
            if self.proc.returncode or len(lines)<2 or lines[0].get("ready") is not True or not isinstance(lines[-1].get("text"),str):raise RuntimeError("Local stream result invalid")
            return lines[-1]["text"].strip()
        finally:self.close()
    def close(self):
        if self.closed:return
        self.closed=True;self.audio.put(None)
        if self.proc.poll() is None:
            try:self.proc.terminate()
            except OSError:pass
        # The writer is daemonized and never blocks the audio callback.

def window_class(hwnd):
    buf=C.create_unicode_buffer(256)
    U.GetClassNameW(hwnd,buf,len(buf))
    return buf.value

def snapshot():
    h=U.GetForegroundWindow()
    if not h: return None
    pid=W.DWORD()
    thread=U.GetWindowThreadProcessId(h,C.byref(pid))
    if not thread or pid.value==os.getpid(): return None
    info=GUIINFO(); info.cbSize=C.sizeof(info)
    ok=U.GetGUIThreadInfo(thread,C.byref(info)) or U.GetGUIThreadInfo(0,C.byref(info))
    focus=info.hwndFocus if ok else None
    if not focus:
        # Some Electron/WebView windows expose only the foreground handle.
        # Such a target is eligible only with a verified editable UIA token.
        if not any(x in window_class(h).casefold() for x in ("chrome_","mozilla")): return None
        focus=h
    kind=window_class(focus).casefold()
    # Windows text password fields and terminal/command windows stay clipboard-only.
    if "edit" in kind and U.GetWindowLongW(focus,-16)&0x20: return None
    if window_class(h).casefold() in ("consolewindowclass","cascadia_hosting_window_class"): return None
    b=C.create_unicode_buffer(U.GetWindowTextLengthW(h)+1)
    U.GetWindowTextW(h,b,len(b))
    return (h,focus,pid.value,b.value)

def own_foreground():
    h=U.GetForegroundWindow()
    if not h: return False
    pid=W.DWORD(); U.GetWindowThreadProcessId(h,C.byref(pid))
    return pid.value==os.getpid()

def needs_edit_probe(target):
    if not target: return False
    return any("chrome_" in window_class(h).casefold() or "mozilla" in window_class(h).casefold() for h in target[:2])

class FocusProbeSession:
    """Warm local child for live UIA checks; does not cache focus identities."""
    def __init__(self):
        self.proc=None;self.lines=None;self.lock=threading.Lock()
    def _start(self):
        self.proc=subprocess.Popen([str(FOCUS_PROBE),"--server"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,text=True,encoding="ascii",bufsize=1,creationflags=subprocess.CREATE_NO_WINDOW)
        q=queue.Queue();self.lines=q;proc=self.proc
        def reader():
            try:
                for line in proc.stdout:q.put(line.strip())
            finally:q.put(None)
        threading.Thread(target=reader,daemon=True).start()
    def close(self):
        proc=self.proc;self.proc=None;self.lines=None
        if proc is not None:
            try:
                if proc.poll() is None:
                    proc.stdin.write("quit\n");proc.stdin.flush()
                    proc.wait(timeout=.25)
            except (OSError,ValueError,subprocess.TimeoutExpired):
                try:proc.terminate()
                except OSError:pass
    def query(self,command="probe"):
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:self._start()
                self.proc.stdin.write(command+"\n");self.proc.stdin.flush()
                return self.lines.get(timeout=1.5)
            except (OSError,ValueError,queue.Empty):
                self.close();return None
FOCUS_SESSION=FocusProbeSession()
def editable_token():
    try:
        token=FOCUS_SESSION.query()
        if token and all(c.isdigit() or c in "|,-" for c in token):return token
    except (OSError,ValueError):pass
    return None

def same_target(target,observed,edit_token=None):
    if target is None or observed is None: return False
    # Verified browser edit identity guards against a changed tab or field.
    return target[:3]==observed[:3] if edit_token else target==observed

def modifiers_down():
    return any(U.GetAsyncKeyState(k)&0x8000 for k in (0x10,0x11,0x12,0x5B,0x5C))

def safe_to_paste(target,edit_token=None):
    if not same_target(target,snapshot(),edit_token) or modifiers_down(): return False
    if edit_token:
        if editable_token()!=edit_token: return False
        return same_target(target,snapshot(),edit_token) and not modifiers_down()
    return not needs_edit_probe(target)

def arm_target(target):
    if not target or snapshot()!=target: return None,None
    if needs_edit_probe(target):
        token=editable_token()
        if not token or snapshot()!=target: return None,None
        return target,token
    return target,None

def restore_target(target):
    # Only the panel's explicit Record/Stop click may restore its recent destination.
    if not target or not own_foreground(): return False
    hwnd,_,pid,_=target; current=W.DWORD()
    U.IsWindow.argtypes=[W.HWND]; U.IsWindow.restype=W.BOOL
    U.SetForegroundWindow.argtypes=[W.HWND]; U.SetForegroundWindow.restype=W.BOOL
    if not U.IsWindow(hwnd) or not U.GetWindowThreadProcessId(hwnd,C.byref(current)) or current.value!=pid: return False
    if not U.SetForegroundWindow(hwnd): return False
    deadline=time.monotonic()+.22
    while time.monotonic()<deadline:
        if snapshot()==target: return True
        time.sleep(.015)
    return False

class MOUSEINPUT(C.Structure):
    _fields_=[("dx",W.LONG),("dy",W.LONG),("mouseData",W.DWORD),("dwFlags",W.DWORD),("time",W.DWORD),("dwExtraInfo",C.c_size_t)]
class KEYBDINPUT(C.Structure):
    _fields_=[("wVk",W.WORD),("wScan",W.WORD),("dwFlags",W.DWORD),("time",W.DWORD),("dwExtraInfo",C.c_size_t)]
class HARDWAREINPUT(C.Structure):
    _fields_=[("uMsg",W.DWORD),("wParamL",W.WORD),("wParamH",W.WORD)]
class INPUTUNION(C.Union):
    _fields_=[("mi",MOUSEINPUT),("ki",KEYBDINPUT),("hi",HARDWAREINPUT)]
class INPUT(C.Structure):
    _fields_=[("type",W.DWORD),("data",INPUTUNION)]
U.SendInput.argtypes=[W.UINT,C.POINTER(INPUT),C.c_int]
U.SendInput.restype=W.UINT
def paste(target,text,edit_token=None):
    """Insert Unicode text without a clipboard shortcut or any Enter key."""
    if not isinstance(text,str) or not text or any(ord(ch)<32 or ord(ch)==127 for ch in text): return False
    try: raw=text.encode("utf-16-le")
    except UnicodeError: return False
    if len(raw)>8192: return False
    units=[int.from_bytes(raw[i:i+2],"little") for i in range(0,len(raw),2)]
    items=(INPUT*(2*len(units)))()
    for i,unit in enumerate(units):
        for j,flag in enumerate((0x0004,0x0006)): # KEYEVENTF_UNICODE / KEYUP
            entry=items[i*2+j]; entry.type=1
            entry.data.ki=KEYBDINPUT(0,unit,flag,0,0)
    # Prepare before checking focus; SendInput submits the whole batch at once.
    if not (safe_to_paste(target,edit_token) if edit_token else safe_to_paste(target)): return False
    sent=U.SendInput(len(items),items,C.sizeof(INPUT))
    if sent%2: # Release an incomplete Unicode event without retrying text.
        up=(INPUT*1)(); up[0].type=1
        up[0].data.ki=KEYBDINPUT(0,units[sent//2],0x0006,0,0)
        U.SendInput(1,up,C.sizeof(INPUT))
    return sent==len(items)

U.GetClipboardSequenceNumber.argtypes=[]
U.GetClipboardSequenceNumber.restype=W.DWORD
def fast_clipboard_paste(target,text,edit_token,owner):
    """Single protected Ctrl+V, only into a verified editable browser field.
    No retry after any shortcut event has been submitted.
    """
    if not text or not edit_token or not same_target(target,snapshot(),edit_token) or modifiers_down():
        return "blocked"
    seq=protected_copy_seq(owner,text)
    if seq is None:return "unavailable"
    if not safe_to_paste(target,edit_token):
        return "copied" if int(U.GetClipboardSequenceNumber())==seq else "changed"
    if int(U.GetClipboardSequenceNumber())!=seq:return "changed"
    # Recheck native window, modifiers and clipboard immediately before the single gesture.
    if not same_target(target,snapshot(),edit_token) or modifiers_down():return "copied"
    if int(U.GetClipboardSequenceNumber())!=seq:return "changed"
    items=(INPUT*4)()
    for i,(vk,flags) in enumerate(((0x11,0),(0x56,0),(0x56,2),(0x11,2))):
        items[i].type=1;items[i].data.ki=KEYBDINPUT(vk,0,flags,0,0)
    n=U.SendInput(4,items,C.sizeof(INPUT))
    if n==4:return "accepted"
    if n:
        # Release only keys that may be left down; do not retry insertion.
        up=(INPUT*2)()
        for i,vk in enumerate((0x56,0x11)):
            up[i].type=1;up[i].data.ki=KEYBDINPUT(vk,0,2,0,0)
        U.SendInput(2,up,C.sizeof(INPUT))
        return "uncertain"
    return "copied"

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
            if state=="processing":
                d.arc((13,13,51,51),25,300,fill="white",width=6)
                d.polygon([(49,13),(52,28),(39,23)],fill="white")
            else:
                d.rounded_rectangle((25,11,39,39),radius=7,fill="white")
                d.arc((18,23,46,48),0,180,fill="white",width=4)
                d.line((32,47,32,54),fill="white",width=4); d.line((23,54,41,54),fill="white",width=4)
            self.icons[state]=im
        def event(name):
            return lambda icon,item:events.put((name,))
        self.icon=pystray.Icon("GholamSuite",self.icons["idle"],"Gholam - microphone off",
            menu=pystray.Menu(pystray.MenuItem("Show panel",event("show"),default=True),
                              pystray.MenuItem("Show Dictation",event("voice_show")),
                              pystray.MenuItem("Show Progress",event("progress_show")),
                              pystray.MenuItem("Hide panel",event("hide")),
                              pystray.MenuItem("Exit Gholam",event("quit"))))
        def setup(icon):
            icon.visible=True; self.ready.set()
        self.thread=threading.Thread(target=lambda:self.icon.run(setup=setup),daemon=True)
        self.thread.start()
    def change(self,state):
        if not self.ready.is_set(): return
        self.icon.icon=self.icons.get(state,self.icons["idle"])
        self.icon.title={"idle":"Gholam - microphone off","recording":"Gholam - RECORDING","processing":"Gholam - processing; microphone off"}.get(state,"Gholam")
    def stop(self):
        if self.ready.is_set(): self.icon.stop()
        self.thread.join(timeout=2)

class ProcessingStrip(tk.Canvas):
    """Indeterminate visual feedback only: never invents a completion percent."""
    def __init__(self,parent):
        super().__init__(parent,height=4,bg="#35465a",highlightthickness=0,bd=0)
        self.running=False;self.phase=0;self.tick_id=None
        self.segment=self.create_rectangle(0,0,1,4,fill="#5dddc0",outline="")
    def start(self):
        if self.running: return
        self.running=True;self.phase=0;self._animate()
    def _animate(self):
        if not self.running: return
        self.phase=(self.phase+5)%200
        w=max(1,self.winfo_width());seg=max(15,int(w*.23));travel=w+seg
        x=-seg+travel*self.phase/200
        self.coords(self.segment,x,0,x+seg,4)
        self.tick_id=self.after(30 if self.winfo_ismapped() else 120,self._animate)
    def stop(self):
        self.running=False
        if self.tick_id is not None:
            try: self.after_cancel(self.tick_id)
            except tk.TclError: pass
        self.tick_id=None
        self.coords(self.segment,0,0,0,4)

class App:
    def __init__(self,root,test=False,progress_dir=None):
        self.root=root; self.events=queue.Queue(); self.ready=queue.Queue(); self.commands=queue.Queue()
        self.config,self.config_warning=(DEFAULT_KEYS.copy(),"") if test else load_hotkeys()
        self.settings=None; self.pending=False
        self.lang_settings=None; self.lang_pending=False; self.lang_vars=[]
        chosen,lang_warning=(catalog.DEFAULT,"") if test else catalog.load_selection()
        self.languages=dict(zip(("fa","en"),chosen))
        self.state="idle"; self.stream=None; self.chunks=[]; self.target=None
        self.target_edit=None; self.last_target=None;self.last_target_at=0.0;self.own_focus_since=None;self.insert_result="not_started";self.panel_request=False;self.select_until=0.0;self.return_until=0.0;self.warm=None;self.latency_ms={};self.stop_started=None;self.result_at=None;self.paste_method="none";self.inference_mode="none";self.audio_duration_s=0
        self.limit=0; self.discard=False; self.warning=None; self.tray=None; self.show_event=None; self.exiting=False; self.test=test
        # Same local visual vocabulary as Gholam Progress, separate process and runtime.
        self.docked=True; self.drag_origin=None; self.fit_pending=False
        self.manual_size=None; self.resize_origin=None;self.resize_pending=None;self.resize_timer=None
        self.transcript_open=False;self.voice_open=True;self.progress_open=True;self.progress_summary="";self.fitting=False;self.section_layout_pending=False;self.help_open=False
        self.progress_event=None;self.layout_ready=False;self.layout_timer=None;self.saved_layout={}
        if not test:
            try:
                raw=json.loads((HERE/"layout.config").read_text(encoding="utf-8"))
                if isinstance(raw,dict):self.saved_layout=raw
            except (OSError,ValueError):pass
        root.title("Gholam Suite")
        root.overrideredirect(True)
        root.geometry("420x400"); root.resizable(True,True)
        root.configure(bg="#141c27")
        root.attributes("-topmost",True); root.attributes("-alpha",min(1.0,max(.65,float(self.saved_layout.get("opacity",.96)))) if isinstance(self.saved_layout.get("opacity",.96),(int,float)) else .96)
        style=ttk.Style(root); style.theme_use("clam")
        style.configure("Base.TFrame",background="#141c27")
        style.configure("Card.TFrame",background="#243244")
        style.configure("Header.TLabel",background="#141c27",foreground="#a5e8db",font=("Segoe UI",12,"bold"))
        style.configure("Sub.TLabel",background="#141c27",foreground="#aab8c8",font=("Segoe UI",10))
        style.configure("Keys.TLabel",background="#243244",foreground="#d7e1eb",font=("Segoe UI",10,"bold"))
        style.configure("Action.TButton",font=("Segoe UI",9,"bold"),padding=(6,4),background="#1b736b",foreground="#ffffff",borderwidth=0)
        style.map("Action.TButton",background=[("active","#258d80"),("disabled","#35465a")])
        style.configure("Quiet.TButton",font=("Segoe UI",9),padding=(6,3),background="#243244",foreground="#e8edf2",borderwidth=0)
        style.map("Quiet.TButton",background=[("active","#35465a"),("disabled","#202b37")])
        style.configure("Header.TButton",font=("Segoe UI",12,"bold"),padding=(4,1),background="#141c27",foreground="#a5e8db",borderwidth=0)
        style.map("Header.TButton",background=[("active","#243244")])
        style.configure("Opt.TCheckbutton",background="#141c27",foreground="#c4d2df",font=("Segoe UI",9))
        # Arrowless slim scrollbar; use the clam theme's trough/thumb only.
        style.layout("Slim.Vertical.TScrollbar",[("Vertical.Scrollbar.trough",{"sticky":"ns","children":[("Vertical.Scrollbar.thumb",{"expand":1,"sticky":"nswe"})]})])
        style.configure("Slim.Vertical.TScrollbar",arrowsize=6,width=6,borderwidth=0,troughcolor="#141c27",background="#637b8d",darkcolor="#637b8d",lightcolor="#637b8d",bordercolor="#141c27",relief="flat",gripcount=0)
        style.map("Slim.Vertical.TScrollbar",background=[("active","#5dddc0"),("pressed","#a5e8db")])
        style.configure("Slim.Horizontal.TScale",troughcolor="#35465a",background="#a5e8db",borderwidth=0,lightcolor="#a5e8db",darkcolor="#a5e8db",sliderlength=10)
        style.configure("Busy.Horizontal.TProgressbar",thickness=4,background="#5dddc0",troughcolor="#35465a",borderwidth=0,lightcolor="#5dddc0",darkcolor="#5dddc0")
        style.configure("Busy.TButton",font=("Segoe UI",9,"bold"),padding=(6,4),background="#b88331",foreground="#fff4dd",borderwidth=0)
        style.map("Busy.TButton",background=[("disabled","#6c512b")],foreground=[("disabled","#fff4dd")])
        style.configure("RecordOn.TButton",font=("Segoe UI",9,"bold"),padding=(6,4),background="#a23b42",foreground="#fff4f4",borderwidth=0)
        style.map("RecordOn.TButton",background=[("disabled","#773940")],foreground=[("disabled","#fff4f4")])
        outer=ttk.Frame(root,padding=(12,9),style="Base.TFrame"); outer.pack(fill="both",expand=True,padx=1,pady=1)
        self.outer=outer
        header=ttk.Frame(outer,style="Base.TFrame"); header.pack(fill="x")
        brand=ttk.Label(header,text="GHOLAM",style="Header.TLabel"); brand.pack(side="left")
        self.hide_button=ttk.Button(header,text="—",width=2,style="Header.TButton",command=self.hide); self.hide_button.pack(side="right")
        self.pin_button=ttk.Button(header,text="◆",width=2,style="Header.TButton",command=self.toggle_pin); self.pin_button.pack(side="right",padx=(0,4))
        self.help_button=ttk.Button(header,text="Help / راهنما",style="Quiet.TButton",command=self.toggle_help);self.help_button.pack(side="right",padx=(0,5))
        for widget in (header,brand):
            widget.bind("<ButtonPress-1>",self.drag_start); widget.bind("<B1-Motion>",self.drag_move); widget.bind("<ButtonRelease-1>",self.drag_end)
        # A single outer scroll surface fits both sections; the transcript and logs retain their own small scrollbars.
        self.global_footer=ttk.Frame(outer,style="Base.TFrame");self.global_footer.pack(side="bottom",fill="x",pady=(5,0))
        ttk.Label(self.global_footer,text="Local • private",style="Sub.TLabel").pack(side="left")
        self.opacity=tk.DoubleVar(value=float(root.attributes("-alpha")))
        self.opacity_slider=ttk.Scale(self.global_footer,from_=0.65,to=1.0,orient="horizontal",length=68,variable=self.opacity,command=self.change_opacity,style="Slim.Horizontal.TScale")
        self.opacity_slider.pack(side="right")
        ttk.Label(self.global_footer,text="Opacity",style="Sub.TLabel").pack(side="right",padx=(0,5))
        self.scroll_shell=ttk.Frame(outer,style="Base.TFrame");self.scroll_shell.pack(fill="both",expand=True)
        self.section_scroll=tk.Canvas(self.scroll_shell,bg="#141c27",highlightthickness=0,bd=0,height=310,width=380)
        self.section_bar=ttk.Scrollbar(self.scroll_shell,orient="vertical",style="Slim.Vertical.TScrollbar",command=self.section_scroll.yview)
        self.section_scroll.configure(yscrollcommand=self.section_bar.set)
        self.section_bar.pack(side="right",fill="y");self.section_scroll.pack(side="left",fill="both",expand=True)
        self.sections=ttk.Frame(self.section_scroll,style="Base.TFrame")
        self.sections_window=self.section_scroll.create_window((0,0),window=self.sections,anchor="nw",width=380)
        self.sections.bind("<Configure>",self.section_changed,add="+")
        self.section_scroll.bind("<Configure>",self.section_width,add="+")
        root.bind("<MouseWheel>",self.panel_wheel,add="+")
        self.voice_button=ttk.Button(self.sections,text="▾ Dictation",style="Quiet.TButton",command=self.toggle_voice)
        self.voice_button.pack(fill="x",pady=(0,4))
        voice=ttk.Frame(self.sections,padding=(3,2),style="Base.TFrame");self.voice_frame=voice;voice.pack(fill="x")
        self.active_label=ttk.Label(voice,text="",style="Sub.TLabel",wraplength=365); self.active_label.pack(anchor="w",pady=(1,3))
        tk.Frame(voice,bg="#364354",height=1).pack(fill="x",pady=(0,4))
        bar=ttk.Frame(voice,style="Base.TFrame"); bar.pack(fill="x",pady=(0,3))
        ttk.Label(bar,text="KEYBOARD SHORTCUTS",style="Sub.TLabel").pack(side="left")
        self.settings_button=ttk.Button(bar,text="Hotkeys",style="Quiet.TButton",command=self.open_settings); self.settings_button.pack(side="right")
        self.languages_button=ttk.Button(bar,text="Languages",style="Quiet.TButton",command=self.open_languages); self.languages_button.pack(side="right",padx=(0,5))
        shortcuts=tk.Frame(voice,bg="#141c27"); shortcuts.pack(fill="x")
        self.key_cards={}; self.language_titles={}
        descriptions={"show":("Panel  /  پنل","#aab8c8"),"fa":("فارسی","#5dddc0"),"en":("English","#8dc9ff")}
        for action in ORDER:
            name,color=descriptions[action]
            box=tk.Frame(shortcuts,bg="#243244",highlightbackground="#35465a",highlightthickness=1)
            box.pack(fill="x",pady=(0,3))
            box.grid_columnconfigure(0,weight=1)
            heading=tk.Label(box,text=name,bg="#243244",fg=color,font=("Segoe UI",10,"bold"),wraplength=190,justify="left",anchor="w")
            heading.grid(row=0,column=0,sticky="ew",padx=7,pady=2)
            if action!="show": self.language_titles[action]=heading
            key=tk.Label(box,text=key_label(self.config[action]),bg="#141c27",fg="#e8edf2",
                         font=("Segoe UI",9,"bold"),padx=6,pady=2)
            key.grid(row=0,column=1,sticky="e",padx=6,pady=2)
            self.key_cards[action]=key
            key.bind("<Button-1>",lambda event:self.open_settings())
            heading.bind("<Button-1>",lambda event:self.open_settings())
        self.keys=tk.Label(voice,text="",bg="#141c27",fg="#e9b96a",font=("Segoe UI",9),wraplength=365,justify="left")
        self.status=tk.StringVar(value="READY  •  microphone off")
        self.indicator=tk.Label(voice,textvariable=self.status,fg="#5dddc0",bg="#141c27",
                                anchor="w",font=("Segoe UI",10,"bold"),wraplength=365,justify="left")
        self.indicator.pack(fill="x",pady=(3,1))
        self.busy_progress=ProcessingStrip(voice)
        self.busy_shown=False
        row=ttk.Frame(voice,style="Base.TFrame"); row.pack(fill="x",pady=(4,4))
        self.record_row=row
        row.columnconfigure(0,weight=1,uniform="record"); row.columnconfigure(1,weight=1,uniform="record")
        self.fa=ttk.Button(row,text="Record فارسی",style="Action.TButton",command=lambda:self.record_from_panel("fa")); self.fa.grid(row=0,column=0,sticky="ew",padx=(0,3))
        self.en=ttk.Button(row,text="Record English",style="Action.TButton",command=lambda:self.record_from_panel("en")); self.en.grid(row=0,column=1,sticky="ew",padx=(0,3))
        self.stop=ttk.Button(row,text="Stop",width=5,style="Quiet.TButton",command=self.stop_from_panel); self.stop.grid(row=0,column=2,sticky="ew",padx=(0,3))
        self.cancel=ttk.Button(row,text="Cancel",width=6,style="Quiet.TButton",command=self.abort); self.cancel.grid(row=0,column=3,sticky="ew")
        self.transcript_button=ttk.Button(voice,text="▸  Transcript / متن تشخیص‌داده‌شده",style="Quiet.TButton",command=self.toggle_transcript); self.transcript_button.pack(fill="x",pady=(2,3))
        self.transcript_frame=ttk.Frame(voice,style="Card.TFrame",padding=(6,6))
        text_frame=tk.Frame(self.transcript_frame,bg="#243244")
        scroll=ttk.Scrollbar(text_frame,orient="vertical",style="Slim.Vertical.TScrollbar"); self.text_scroll=scroll
        self.text=tk.Text(text_frame,height=7,font=("Segoe UI",13,"bold"),wrap="word",undo=True,bg="#243244",fg="#f1f5f9",insertbackground="#ffffff",relief="flat",padx=7,pady=6,highlightthickness=0,yscrollcommand=scroll.set)
        scroll.config(command=self.text.yview);scroll.pack(side="right",fill="y");self.text.pack(side="left",fill="both",expand=True)
        ttk.Button(self.transcript_frame,text="Copy text",style="Quiet.TButton",command=self.copy).pack(side="bottom",anchor="e",pady=(4,0));text_frame.pack(fill="both",expand=True)
        self.footer=ttk.Frame(voice,style="Base.TFrame"); self.footer.pack(side="bottom",fill="x",pady=(4,0))
        self.auto=tk.BooleanVar(value=True)
        ttk.Checkbutton(self.footer,text="Auto insert",style="Opt.TCheckbutton",variable=self.auto).pack(side="left")
        self.fast_paste=tk.BooleanVar(value=True)
        ttk.Checkbutton(self.footer,text="Fast paste",style="Opt.TCheckbutton",variable=self.fast_paste).pack(side="left",padx=(4,0))
        self.progress_button=ttk.Button(self.sections,text="▾ Progress",style="Quiet.TButton",command=self.toggle_progress)
        self.progress_button.pack(fill="x",pady=(7,4))
        pdir=Path(progress_dir) if progress_dir else ROOT/"progress"/"state"
        self.progress_view=ProgressView(self.sections,pdir,lambda:(self.languages["fa"],self.languages["en"]),self.set_progress_summary,self.queue_fit,busy=lambda:self.state in ("recording","processing"),test=test)
        self.progress_view.frame.pack(fill="x")
        self.help_view=HelpView(outer,self.progress_view.lang)
        self.update_section_labels()
        self.install_resize_grips();self.set_transcript(bool(self.saved_layout.get("transcript_open",False)))
        self.set_voice(bool(self.saved_layout.get("voice_open",True)));self.set_progress(bool(self.saved_layout.get("progress_open",True)))
        size=self.saved_layout.get("size")
        if isinstance(size,list) and len(size)==2 and all(type(v) is int and v>0 for v in size):self.manual_size=tuple(size)
        root.update_idletasks(); self.fit_panel(initial=True);self.layout_ready=True
        root.protocol("WM_DELETE_WINDOW",self.close)
        self.refresh_languages()
        self.controls()
        if lang_warning: self.set_status(lang_warning,"#815c00")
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
    def update_section_labels(self):
        if not hasattr(self,"voice_button"):return
        status={"idle":"Mic off","recording":"Recording","processing":"Processing…"}.get(self.state,"Mic off")
        self.voice_button.configure(text=("▾ " if self.voice_open else "▸ ")+"Dictation   ·   "+status)
        if hasattr(self,"progress_button"):
            label="پیشرفت" if getattr(getattr(self,"progress_view",None),"lang","en")=="fa" else "Progress"
            self.progress_button.configure(text=("▾ " if self.progress_open else "▸ ")+label+"   ·   "+self.progress_summary)
    def toggle_help(self):
        self.help_open=not self.help_open
        if self.help_open:
            # Swap the entire content, leaving existing widgets, state and text intact.
            self.scroll_shell.pack_forget();self.global_footer.pack_forget()
            self.help_view.set_language(self.progress_view.lang)
            self.help_view.frame.pack(fill="both",expand=True,pady=(5,0))
            self.help_button.configure(text="Close / بستن")
        else:
            self.help_view.frame.pack_forget()
            self.global_footer.pack(side="bottom",fill="x",pady=(5,0))
            self.scroll_shell.pack(fill="both",expand=True)
            self.help_button.configure(text="Help / راهنما")
        self.queue_fit()
    def set_progress_summary(self,summary):
        if summary!=self.progress_summary:
            self.progress_summary=summary;self.update_section_labels()
    def set_voice(self,show):
        self.voice_open=bool(show)
        if self.voice_open:self.voice_frame.pack(fill="x",before=self.progress_button)
        else:self.voice_frame.pack_forget()
        self.update_section_labels();self.queue_fit();self.save_layout_later()
    def toggle_voice(self):self.set_voice(not self.voice_open)
    def set_progress(self,show):
        self.progress_open=bool(show)
        if self.progress_open:self.progress_view.frame.pack(fill="x",after=self.progress_button)
        else:self.progress_view.frame.pack_forget()
        self.update_section_labels();self.queue_fit();self.save_layout_later()
    def toggle_progress(self):self.set_progress(not self.progress_open)
    def save_layout_later(self):
        if self.test or not self.layout_ready:return
        if self.layout_timer is not None:
            try:self.root.after_cancel(self.layout_timer)
            except tk.TclError:pass
        self.layout_timer=self.root.after(350,self.save_layout)
    def save_layout(self):
        self.layout_timer=None
        if self.test or not self.layout_ready:return
        try:atomic_json(HERE/"layout.config",dict(voice_open=self.voice_open,progress_open=self.progress_open,transcript_open=self.transcript_open,opacity=float(self.root.attributes("-alpha")),size=list(self.manual_size) if self.manual_size else None))
        except (OSError,tk.TclError):pass
    def section_changed(self,event=None):
        if self.section_layout_pending:return
        self.section_layout_pending=True
        self.root.after_idle(self.section_layout)
    def section_layout(self):
        self.section_layout_pending=False
        try:
            self.section_scroll.configure(scrollregion=self.section_scroll.bbox("all"))
            if not self.fitting:self.queue_fit()
        except tk.TclError:pass
    def section_width(self,event):
        try:
            self.section_scroll.itemconfigure(self.sections_window,width=max(100,event.width))
            self.section_scroll.configure(scrollregion=self.section_scroll.bbox("all"))
        except tk.TclError:pass
    def panel_wheel(self,event):
        # Text and its own scrollbar retain their native wheel behaviour.
        if self.help_open or isinstance(event.widget,(tk.Text,ttk.Scrollbar)):return
        if hasattr(self,"progress_view"):self.progress_view.last_input=time.monotonic()
        if event.delta:self.section_scroll.yview_scroll(-int(event.delta/120) if abs(event.delta)>=120 else (-1 if event.delta>0 else 1),"units")
    def work_area(self):
        class MONITORINFO(C.Structure):
            _fields_=[("cbSize",W.DWORD),("rcMonitor",W.RECT),("rcWork",W.RECT),("dwFlags",W.DWORD)]
        try:
            U.GetParent.argtypes=[W.HWND]; U.GetParent.restype=W.HWND
            U.MonitorFromWindow.argtypes=[W.HWND,W.DWORD]; U.MonitorFromWindow.restype=W.HMONITOR
            U.GetMonitorInfoW.argtypes=[W.HMONITOR,C.POINTER(MONITORINFO)]
            U.GetMonitorInfoW.restype=W.BOOL
            hwnd=U.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            monitor=U.MonitorFromWindow(hwnd,2)
            mi=MONITORINFO(); mi.cbSize=C.sizeof(mi)
            if U.GetMonitorInfoW(monitor,C.byref(mi)):
                r=mi.rcWork; return r.left,r.top,r.right,r.bottom
        except (AttributeError,tk.TclError,OSError): pass
        return 0,0,self.root.winfo_screenwidth(),self.root.winfo_screenheight()
    def set_position(self,x,y,width,height):
        # SetWindowPos uses monitor coordinates, including negative secondary-monitor positions.
        try:
            U.GetParent.argtypes=[W.HWND]; U.GetParent.restype=W.HWND
            U.SetWindowPos.argtypes=[W.HWND,W.HWND,C.c_int,C.c_int,C.c_int,C.c_int,W.UINT]
            U.SetWindowPos.restype=W.BOOL
            handle=U.GetParent(self.root.winfo_id()) or self.root.winfo_id()
            self.root.geometry(f"{width}x{height}")
            if U.SetWindowPos(handle,None,int(x),int(y),width,height,0x0010|0x0004): return
        except (AttributeError,tk.TclError,OSError): pass
        self.root.geometry(f"{width}x{height}+{max(0,int(x))}+{max(0,int(y))}")
    def fit_panel(self,initial=False):
        self.fit_pending=False
        if self.fitting:return
        self.fitting=True
        try:
            self.root.update_idletasks()
            left,top,right,bottom=self.work_area();gap=12
            max_w=max(350,right-left-2*gap);max_h=max(150,bottom-top-2*gap)
            width=max(350,min(self.manual_size[0] if self.manual_size else 420,max_w))
            self.active_label.configure(wraplength=width-55);self.indicator.configure(wraplength=width-55)
            if self.help_open:
                height=max(145,min(self.manual_size[1] if self.manual_size else 620,max_h))
            else:
                self.section_scroll.itemconfigure(self.sections_window,width=max(220,width-39))
                self.root.update_idletasks()
                needed=self.sections.winfo_reqheight()
                self.section_scroll.configure(height=max(70,min(needed,max_h-72)))
                self.root.update_idletasks()
                height=max(145,min(self.manual_size[1] if self.manual_size else self.outer.winfo_reqheight()+2,max_h))
            x=(right-gap-width if initial else self.root.winfo_x())
            y=(bottom-gap-height if initial or self.docked else self.root.winfo_y())
            x=max(left+gap,min(x,right-gap-width));y=max(top+gap,min(y,bottom-gap-height))
            self.set_position(x,y,width,height)
        except tk.TclError:pass
        finally:self.fitting=False
    def install_resize_grips(self):
        for edge,cursor,place in (
            ("L","sb_h_double_arrow",dict(relx=0,rely=0,relheight=1,width=5,anchor="nw")),
            ("R","sb_h_double_arrow",dict(relx=1,rely=0,relheight=1,width=5,anchor="ne")),
            ("T","sb_v_double_arrow",dict(relx=0,rely=0,relwidth=1,height=5,anchor="nw")),
            ("B","sb_v_double_arrow",dict(relx=0,rely=1,relwidth=1,height=5,anchor="sw")),
            ("RB","sizing",dict(relx=1,rely=1,width=12,height=12,anchor="se")),
            ("LB","sizing",dict(relx=0,rely=1,width=10,height=10,anchor="sw")),
            ("LT","sizing",dict(relx=0,rely=0,width=10,height=10,anchor="nw")),
            ("RT","sizing",dict(relx=1,rely=0,width=10,height=10,anchor="ne"))):
            if edge=="RB":
                grip=tk.Canvas(self.root,bg="#141c27",highlightthickness=0,bd=0,cursor=cursor)
                grip.create_line(3,10,10,3,fill="#637b8d");grip.create_line(7,10,10,7,fill="#637b8d")
            else: grip=tk.Frame(self.root,bg="#141c27",cursor=cursor)
            grip.place(**place);grip.tk.call("raise",grip._w)
            grip.bind("<ButtonPress-1>",lambda event,e=edge:self.resize_begin(event,e))
            grip.bind("<B1-Motion>",self.resize_drag)
            grip.bind("<ButtonRelease-1>",self.resize_end)
    def resize_to(self,edge,dx,dy,origin):
        l,t,w,h=origin;r=l+w;b=t+h;al,at,ar,ab=self.work_area();gap=12
        if "L" in edge:l=max(al+gap,min(r-350,l+dx))
        if "R" in edge:r=min(ar-gap,max(l+350,r+dx))
        if "T" in edge:t=max(at+gap,min(b-145,t+dy))
        if "B" in edge:b=min(ab-gap,max(t+145,b+dy))
        self.manual_size=(int(r-l),int(b-t));self.docked=False
        self.set_position(int(l),int(t),*self.manual_size)
    def resize_begin(self,event,edge):
        self.resize_origin=(edge,event.x_root,event.y_root,(self.root.winfo_x(),self.root.winfo_y(),self.root.winfo_width(),self.root.winfo_height()))
    def resize_drag(self,event):
        if not self.resize_origin:return
        edge,sx,sy,origin=self.resize_origin
        self.resize_pending=(edge,event.x_root-sx,event.y_root-sy,origin)
        if hasattr(self,"progress_view"):self.progress_view.last_input=time.monotonic()
        if self.resize_timer is None:self.resize_timer=self.root.after(16,self.resize_apply)
    def resize_apply(self):
        self.resize_timer=None
        if self.resize_pending:
            args=self.resize_pending;self.resize_pending=None;self.resize_to(*args)
    def resize_end(self,event):
        self.resize_drag(event)
        if self.resize_timer is not None:self.root.after_cancel(self.resize_timer)
        self.resize_apply();self.resize_origin=None;self.queue_fit();self.save_layout_later()
    def queue_fit(self):
        if not self.fit_pending and self.resize_origin is None and not self.fitting:
            self.fit_pending=True; self.root.after_idle(self.fit_panel)
    def drag_start(self,event):
        self.drag_origin=(event.x_root,event.y_root,self.root.winfo_x(),self.root.winfo_y())
        self.docked=False
    def drag_move(self,event):
        if self.drag_origin is None: return
        sx,sy,x,y=self.drag_origin
        self.set_position(x+event.x_root-sx,y+event.y_root-sy,self.root.winfo_width(),self.root.winfo_height())
    def drag_end(self,event):
        self.drag_origin=None
        _,_,_,bottom=self.work_area()
        self.docked=abs(bottom-12-(self.root.winfo_y()+self.root.winfo_height()))<28
        self.fit_panel()
    def change_opacity(self,value):
        self.root.attributes("-alpha",min(1.0,max(0.65,float(value))));self.save_layout_later()
    def toggle_pin(self):
        pinned=not bool(self.root.attributes("-topmost"))
        self.root.attributes("-topmost",pinned); self.pin_button.config(text="◆" if pinned else "◇")
    def set_transcript(self,show):
        self.transcript_open=bool(show)
        self.transcript_button.configure(text=("▾" if show else "▸")+"  Transcript / متن تشخیص‌داده‌شده")
        if show: self.transcript_frame.pack(fill="both",expand=True,pady=(0,2))
        else: self.transcript_frame.pack_forget()
        self.queue_fit();self.save_layout_later()
    def toggle_transcript(self):
        self.set_transcript(not self.transcript_open)
    def place_dialog(self,window,width,height):
        self.root.update_idletasks(); left,top,right,bottom=self.work_area()
        width=min(width,right-left-24);height=min(height,bottom-top-24)
        x=max(left+12,min(self.root.winfo_x()+(self.root.winfo_width()-width)//2,right-width-12))
        y=max(top+12,min(self.root.winfo_y()+(self.root.winfo_height()-height)//2,bottom-height-12))
        window.geometry(f"{width}x{height}+{max(0,x)}+{max(0,y)}")
    def action_name(self,action):
        return LABELS["show"] if action=="show" else catalog.LANGUAGES[self.languages[action]]["name"]
    def refresh_languages(self):
        for slot,button in (("fa",self.fa),("en",self.en)):
            name=self.action_name(slot).split(" / ")[0]
            if self.languages[slot]=="fa": name="فارسی"
            self.language_titles[slot].configure(text=name)
            button.configure(text="Record "+name[:11])
        self.active_label.configure(text="Local • "+self.action_name("fa")+" / "+self.action_name("en")); self.queue_fit()
        if hasattr(self,"progress_view"):self.progress_view.refresh(force=True,cached=True)
    def open_languages(self):
        if self.state!="idle" or self.pending or self.settings is not None: return
        if self.lang_settings is not None: self.lang_settings.lift(); return
        w=tk.Toplevel(self.root); self.lang_settings=w; w.title("Gholam • Languages")
        w.configure(bg="#141c27"); w.attributes("-topmost",True); self.place_dialog(w,590,340); w.resizable(False,False)
        w.transient(self.root); w.grab_set()
        body=ttk.Frame(w,padding=20,style="Base.TFrame"); body.pack(fill="both",expand=True)
        ttk.Label(body,text="CHOOSE TWO LANGUAGES",style="Header.TLabel").pack(anchor="w")
        ttk.Label(body,text="94 language/script/dialect choices • models are kept locally",style="Sub.TLabel").pack(anchor="w",pady=(5,12))
        self.choices={f"{v['name']} [{k}]":k for k,v in catalog.LANGUAGES.items()}
        self.lang_vars=[]; self.lang_combos=[]
        for slot in ("fa","en"):
            row=ttk.Frame(body,style="Base.TFrame"); row.pack(fill="x",pady=5)
            ttk.Label(row,text=key_label(self.config[slot]),style="Sub.TLabel").pack(side="left",padx=(0,10))
            current=next(label for label,code in self.choices.items() if code==self.languages[slot])
            var=tk.StringVar(value=current); self.lang_vars.append(var)
            combo=ttk.Combobox(row,textvariable=var,values=tuple(self.choices),state="readonly",width=37)
            combo.pack(side="right",fill="x",expand=True); combo.bind("<<ComboboxSelected>>",lambda _:self.language_hint()); self.lang_combos.append(combo)
        self.lang_hint=tk.Label(body,text="",bg="#141c27",fg="#aab8c8",wraplength=530,justify="left",anchor="w")
        self.lang_hint.pack(fill="x",pady=(12,8))
        row=ttk.Frame(body,style="Base.TFrame"); row.pack(fill="x")
        self.lang_apply=ttk.Button(row,text="Download & apply",style="Action.TButton",command=self.apply_languages); self.lang_apply.pack(side="right")
        self.lang_cancel=ttk.Button(row,text="Cancel",style="Quiet.TButton",command=self.close_languages); self.lang_cancel.pack(side="right",padx=6)
        self.language_hint(); w.protocol("WM_DELETE_WINDOW",self.close_languages); w.focus_force()
    def language_hint(self):
        if not self.lang_settings or self.lang_pending: return
        try:
            codes=catalog.validate_selection([self.choices[v.get()] for v in self.lang_vars])
            missing=sum(i["bytes"] for i in catalog.selected_items(codes) if not (catalog.destination(catalog.ROOT,i).is_file() and catalog.destination(catalog.ROOT,i).stat().st_size==i["bytes"]))
            self.lang_hint.configure(text=f"Download if needed: ~{missing/1_000_000:.1f} MB. Existing models are reused, all hashes verified. A failed download keeps your previous languages.",fg="#aab8c8")
        except (ValueError,KeyError,OSError) as e: self.lang_hint.configure(text=str(e),fg="#ff8b89")
    def close_languages(self):
        if self.lang_pending: return
        if self.lang_settings:
            self.lang_settings.grab_release(); self.lang_settings.destroy(); self.lang_settings=None
    def apply_languages(self):
        try: codes=catalog.validate_selection([self.choices[v.get()] for v in self.lang_vars])
        except (ValueError,KeyError) as e: self.lang_hint.configure(text=str(e),fg="#ff8b89"); return
        if self.test: self.languages=dict(zip(("fa","en"),codes)); self.refresh_languages(); self.close_languages(); return
        self.lang_pending=True; self.controls()
        for c in self.lang_combos: c.configure(state="disabled")
        self.lang_apply.configure(state="disabled"); self.lang_cancel.configure(state="disabled")
        self.lang_hint.configure(text="Verifying selected language files…",fg="#5dddc0")
        def worker():
            try:
                catalog.ensure_selected(codes,progress=lambda msg:self.events.put(("lang-progress",msg)))
                catalog.save_selection(codes)
                self.events.put(("lang-done",codes,None))
            except Exception as e: self.events.put(("lang-done",None,str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def languages_done(self,codes,error):
        self.lang_pending=False; self.controls()
        if error:
            if self.lang_settings:
                for c in self.lang_combos: c.configure(state="readonly")
                self.lang_apply.configure(state="normal"); self.lang_cancel.configure(state="normal")
                self.lang_hint.configure(text="Previous languages kept: "+error[:220],fg="#ff8b89")
            return
        self.languages=dict(zip(("fa","en"),codes)); self.refresh_languages(); self.close_languages()
        self.set_status("Languages ready — microphone off")
    def refresh_keys(self):
        for action,key in self.key_cards.items():
            label=key_label(self.config[action])
            active=self.test or any(ACTIONS[i]==action for i in self.registered)
            key.config(text=label if active else label+"  !",fg="#e8edf2" if active else "#e9b96a")
        if not self.test and len(self.registered)!=3:
            unavailable=[self.action_name(a) for i,a in ACTIONS.items() if i not in self.registered]
            self.keys.config(text="Unavailable: "+", ".join(unavailable)+". Use Hotkeys to change.")
            self.keys.pack(fill="x",before=self.indicator)
        else: self.keys.pack_forget()
    def open_settings(self):
        if self.state!="idle" or self.pending or self.lang_settings is not None: return
        if self.settings is not None:
            self.settings.lift(); return
        w=tk.Toplevel(self.root); self.settings=w
        w.title("Gholam • Hotkeys"); w.configure(bg="#141c27"); w.attributes("-topmost",True)
        self.place_dialog(w,530,355); w.resizable(False,False)
        w.transient(self.root); w.grab_set()
        frame=ttk.Frame(w,padding=20,style="Base.TFrame"); frame.pack(fill="both",expand=True)
        ttk.Label(frame,text="CUSTOMIZE HOTKEYS",style="Header.TLabel").pack(anchor="w")
        ttk.Label(frame,text="Choose a modifier and an F-key for each action.",style="Sub.TLabel").pack(anchor="w",pady=(4,14))
        grid=ttk.Frame(frame,style="Base.TFrame"); grid.pack(fill="x")
        for c,title in enumerate(("Action","Modifiers","Function key")):
            ttk.Label(grid,text=title,style="Sub.TLabel").grid(row=0,column=c,sticky="w",padx=4)
        self.setting_vars={}; self.setting_widgets=[]
        for r,action in enumerate(ORDER,1):
            ttk.Label(grid,text=self.action_name(action),style="Sub.TLabel",wraplength=150).grid(row=r,column=0,sticky="w",pady=8,padx=4)
            m=tk.StringVar(value=self.config[action][0]); k=tk.StringVar(value=self.config[action][1])
            combo=ttk.Combobox(grid,textvariable=m,values=tuple(MODIFIERS),state="readonly",width=20)
            combo.grid(row=r,column=1,padx=4)
            key=ttk.Combobox(grid,textvariable=k,values=FUNCTION_KEYS,state="readonly",width=8)
            key.grid(row=r,column=2,padx=4)
            self.setting_vars[action]=(m,k); self.setting_widgets.extend((combo,key))
        self.settings_hint=tk.Label(frame,text="Two or three modifiers • F1–F11 • No duplicates\nWindows checks availability before applying changes.",
                                     bg="#141c27",fg="#aab8c8",justify="left",wraplength=480,font=("Segoe UI",9))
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
        self.settings_hint.config(text="Checking Windows shortcut availability…",fg="#5dddc0")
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
            msg="Unavailable: "+", ".join(self.action_name(a) for a in failures)+". Previous settings kept."
            if rollback: msg+=" Some old keys could not be reclaimed; use buttons."
            self.settings_hint.config(text=msg,fg="#ff8b89"); return
        try: save_hotkeys(config)
        except OSError:
            self.settings_hint.config(text="Applied for this session; settings file could not be saved.",fg="#e9b96a"); return
        self.close_settings(); self.set_status("Shortcuts saved • microphone off")
    def health(self):
        if self.test: return
        # Diagnostic state only; no microphone data, text, or clipboard contents.
        try:
            info={"pid":os.getpid(),"state":self.state,"mode":"suite",
                "panel":self.root.state(),"hotkeys":self.registered,
                "tray_ready":bool(self.tray and self.tray.ready.is_set()),"insert_result":self.insert_result,"target_armed":bool(self.target),"latency_ms":self.latency_ms,"paste_method":self.paste_method,"inference_mode":self.inference_mode,"audio_duration_s":self.audio_duration_s}
            atomic_json(HERE/"runtime-state.json",info)

        except OSError: pass
    def tray_check(self):
        if not self.tray or not self.tray.ready.is_set():
            self.show(); self.set_status("Tray unavailable; keep panel open","#b21c1c")
        self.health()
    def show(self):
        self.root.deiconify(); self.fit_panel(); self.root.lift(); self.root.focus_force()
        self.health()
    def hide(self):
        if self.settings is not None or self.lang_settings is not None: return
        if self.test or (self.tray and self.tray.ready.is_set()):
            self.root.withdraw(); self.health()
        else:
            self.set_status("Tray unavailable; keep panel open","#b21c1c")
    def on_unmap(self,event):
        if event.widget==self.root and self.root.state()=="iconic" and self.tray and self.tray.ready.is_set():
            self.root.after_idle(self.hide)
    def toggle_panel(self):
        if self.root.state() in ("withdrawn","iconic"): self.show()
        else: self.hide()
    def request_exit(self):
        if self.pending or self.lang_pending: return
        self.close_settings(); self.close_languages()
        self.exiting=True
        if self.state=="processing":
            self.abort()
        else:
            self.close()
    def controls(self):
        idle=self.state=="idle" and not self.lang_pending; recording=self.state=="recording"
        processing=self.state=="processing"
        for slot,button in (("fa",self.fa),("en",self.en)):
            name=self.action_name(slot).split(" / ")[0]
            if self.languages[slot]=="fa": name="فارسی"
            current=getattr(self,"lang",None)==self.languages[slot]
            if processing and current: text,style="Processing…","Busy.TButton"
            elif recording and current: text,style="Recording…","RecordOn.TButton"
            else: text,style="Record "+name[:11],"Action.TButton"
            button.configure(text=text,style=style,state="normal" if idle and not self.test else "disabled")
        self.stop.configure(state="normal" if recording and not self.test else "disabled")
        self.cancel.configure(state="normal" if not idle and not self.test else "disabled")
        self.settings_button.configure(state="normal" if idle else "disabled")
        self.languages_button.configure(state="normal" if idle else "disabled")
        if processing and not self.busy_shown:
            self.busy_shown=True
            self.busy_progress.pack(fill="x",before=self.record_row,pady=(2,1))
            self.busy_progress.start()
        elif not processing and self.busy_shown:
            self.busy_shown=False
            self.busy_progress.stop(); self.busy_progress.pack_forget()
        self.queue_fit();self.update_section_labels()
    def set_status(self,txt,colour="#006b45"):
        palette={"#006b45":"#5dddc0","#b21c1c":"#ff8b89","#815c00":"#f5cb70"}
        self.status.set(txt); self.indicator.configure(fg=palette.get(colour,colour)); self.queue_fit();self.update_section_labels()
        if self.tray:
            self.tray.change(self.state)
        self.health()
    def copy(self):
        value=self.text.get("1.0","end-1c")
        if value:
            if protected_copy(self.root.winfo_id(),value):
                self.set_status("Copied — paste with Ctrl+V")
            else:
                self.set_status("Clipboard unavailable — text remains in panel","#815c00")
    def record_from_panel(self,slot):
        if self.state!="idle" or self.test: return
        target=snapshot()
        if self.auto.get() and not target and self.last_target and time.monotonic()-self.last_target_at<=15:
            if restore_target(self.last_target): target=self.last_target
        self.panel_request=True;self.toggle(slot,target)
    def stop_from_panel(self):
        if self.state!="recording":return
        if self.target and own_foreground():
            if not restore_target(self.target):
                self.return_until=time.monotonic()+2.5;self.insert_result="return_to_target"
        self.finish()
        if self.return_until>time.monotonic():self.set_status("Processing — click original text field","#815c00")
    def toggle(self,lang,target):
        if self.state=="recording":
            self.finish()
        elif self.state=="idle" and not self.lang_pending:
            self.start(self.languages[lang],target)
    def start(self,lang,target):
        if not catalog.cached_size_ok(lang):
            self.set_status("Model not installed — choose Languages, then Download & apply","#b21c1c"); return
        self.chunks=[];self.warning=None;self.target=None;self.target_edit=None;self.own_focus_since=None
        self.insert_result="auto_off" if not self.auto.get() else "no_target"
        if self.auto.get() and target:
            self.target,self.target_edit=arm_target(target)
            self.insert_result="armed" if self.target else "not_editable_or_changed"
        self.select_until=time.monotonic()+5 if self.panel_request and self.auto.get() and not self.target else 0.0
        self.panel_request=False;self.return_until=0.0
        self.lang=lang; self.discard=False
        try:
            dev=sd.query_devices(kind="input")
            self.rate=16000
            try: sd.check_input_settings(channels=1,dtype="int16",samplerate=self.rate)
            except sd.PortAudioError: self.rate=int(dev["default_samplerate"])
            # For 16 kHz, overlap the same file-processing chunks with recording.
            # Other sample rates retain the current resampling and warm-engine path.
            try:self.warm=StreamRecognizer(lang) if self.rate==16000 else WarmRecognizer(lang)
            except (OSError,RuntimeError):self.warm=None
            def collect(indata,frames,timing,status):
                if status: self.warning=str(status)
                data=bytes(indata);self.chunks.append(data)
                if isinstance(self.warm,StreamRecognizer):self.warm.feed(data)
            self.stream=sd.RawInputStream(samplerate=self.rate,channels=1,dtype="int16",callback=collect)
            self.stream.start()
            self.state="recording"; self.limit=time.monotonic()+MAX_SECONDS
            self.set_status(f"RECORDING {lang.upper()} — "+("auto insert armed" if self.target else ("click target text field" if self.select_until else "clipboard only")), "#b21c1c")
        except Exception as e:
            if self.warm:self.warm.close();self.warm=None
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
        self.stop_started=time.perf_counter();self.latency_ms={};self.result_at=None
        try: self.close_stream()
        except Exception as e:
            if self.warm:self.warm.close();self.warm=None
            self.state="idle"; self.chunks=[]; self.target=None
            self.set_status("Capture error: "+str(e)[:150],"#b21c1c"); self.controls(); return
        raw=self.chunks; self.chunks=[]; rate=self.rate; lang=self.lang;warm=self.warm;self.warm=None
        self.audio_duration_s=round(sum(len(x) for x in raw)/(2*rate),3);self.paste_method="none"
        self.state="processing"; self.set_status("Transcribing locally — microphone off","#815c00"); self.controls()
        def worker():
            try:
                result=None;mode="cold"
                if isinstance(warm,StreamRecognizer):
                    try:result=warm.finish_result();mode="overlapped"
                    except (OSError,ValueError,RuntimeError,subprocess.TimeoutExpired):warm.close();mode="cold_fallback"
                if result is None:
                    # Fallback keeps all original audio, no partial transcription is sent.
                    with tempfile.TemporaryDirectory(prefix="gholam-dictation-") as folder:
                        wav=Path(folder)/"audio.wav";write_audio(wav,raw,rate)
                        if isinstance(warm,WarmRecognizer):result=warm.transcribe(wav,lang);mode="warm"
                        else:result=recognize(wav,lang)
                self.events.put(("result",result,time.perf_counter(),mode))
            except Exception as e: self.events.put(("error",str(e)))
        threading.Thread(target=worker,daemon=True).start()
    def abort(self):
        self.target=None
        if self.state=="recording":
            if self.warm:self.warm.close();self.warm=None
            try: self.close_stream()
            except Exception: pass
            self.chunks=[]; self.state="idle"; self.set_status("Cancelled — microphone off"); self.controls()
        elif self.state=="processing":
            self.discard=True; self.set_status("Cancelling result — microphone off")
    def poll(self):
        if self.show_event and K.WaitForSingleObject(self.show_event,0)==0:
            self.set_voice(True);self.show()
        if self.progress_event and K.WaitForSingleObject(self.progress_event,0)==0:
            self.set_progress(True);self.show()
        # Remember only a recent native identity; never read a field or log its title.
        if self.state=="idle":
            if not self.auto.get(): self.last_target=None
            elif not own_foreground():
                self.last_target=snapshot();self.last_target_at=time.monotonic()
        if self.state=="recording" and self.target is None and self.select_until>time.monotonic() and self.auto.get() and not own_foreground():
            chosen=snapshot();self.select_until=0.0
            self.target,self.target_edit=arm_target(chosen)
            self.insert_result="armed" if self.target else "not_editable_or_changed"
            self.set_status("RECORDING — auto insert armed" if self.target else "RECORDING — clipboard only","#b21c1c")
        if self.target is not None:
            current=snapshot()
            if not self.auto.get():
                self.target=None;self.target_edit=None;self.insert_result="auto_off"
            elif same_target(self.target,current,self.target_edit):
                self.own_focus_since=None
            elif own_foreground() and self.state=="processing" and time.monotonic()<self.return_until:
                pass
            elif own_foreground() and self.state=="recording":
                if self.own_focus_since is None:self.own_focus_since=time.monotonic()
                elif time.monotonic()-self.own_focus_since>0.9:
                    self.target=None;self.target_edit=None;self.insert_result="focus_changed"
            else:
                self.target=None;self.target_edit=None;self.insert_result="focus_changed"
        if self.state=="recording" and time.monotonic()>=self.limit:
            self.target=None; self.finish()
        try:
            while True:
                e=self.events.get_nowait()
                if e[0]=="hotkey":
                    if self.settings is not None or self.lang_settings is not None: continue
                    if e[1]=="show": self.toggle_panel()
                    else: self.toggle(e[1],e[2])
                elif e[0]=="rebind":
                    self.rebind_done(*e[1:])
                elif e[0]=="lang-progress":
                    if self.lang_settings: self.lang_hint.configure(text=e[1],fg="#5dddc0")
                elif e[0]=="lang-done":
                    self.languages_done(*e[1:])
                elif e[0]=="show":
                    self.show()
                elif e[0]=="voice_show":
                    self.set_voice(True);self.show()
                elif e[0]=="progress_show":
                    self.set_progress(True);self.show()
                elif e[0]=="hide":
                    self.hide()
                elif e[0]=="quit":
                    self.request_exit()
                    if self.state!="processing": return
                elif e[0]=="result":
                    self.result_at=e[2] if len(e)>2 else time.perf_counter();self.inference_mode=e[3] if len(e)>3 else "unknown"
                    self.deliver_result(e[1],time.monotonic()+0.85)
                elif e[0]=="error":
                    self.state="idle"; self.controls()
                    self.set_status("Transcription error: "+e[1][:160],"#b21c1c"); self.target=None
        except queue.Empty: pass
        if self.exiting and self.state=="idle":
            self.close(); return
        self.root.after(30 if self.state in ("recording","processing") else 100,self.poll)
    def deliver_result(self,text,deadline):
        # If the user still holds the stop shortcut, wait briefly without injecting.
        if (not self.discard and self.target is not None and self.auto.get() and
            same_target(self.target,snapshot(),self.target_edit) and modifiers_down() and time.monotonic()<deadline):
            self.root.after(45,lambda:self.deliver_result(text,deadline));return
        if (not self.discard and self.target is not None and self.auto.get() and
            own_foreground() and time.monotonic()<self.return_until):
            self.root.after(70,lambda:self.deliver_result(text,deadline));return
        self.state="idle";self.controls()
        if self.result_at is not None and self.stop_started is not None:self.latency_ms={"stop_to_result":round((self.result_at-self.stop_started)*1000)}
        if self.discard:
            self.set_status("Cancelled — microphone off")
        elif text:
            # Flatten line separators for direct input; the full original stays in the panel.
            flat=text.replace("\r\n"," ").replace("\r"," ").replace("\n"," ").replace("\t"," ")
            sent_to_box=False;clip_outcome="not_used";self.paste_method="none"
            if self.target is not None and self.auto.get():
                insert_start=time.perf_counter()
                if self.fast_paste.get() and self.target_edit and len(flat)>=60:
                    clip_outcome=fast_clipboard_paste(self.target,text,self.target_edit,self.root.winfo_id())
                    self.paste_method="clipboard"
                    sent_to_box=clip_outcome=="accepted"
                if clip_outcome in ("not_used","unavailable"):
                    self.paste_method="unicode"
                    sent_to_box=paste(self.target,flat,self.target_edit)
                if self.result_at is not None:
                    self.latency_ms={"stop_to_result":round((self.result_at-self.stop_started)*1000) if self.stop_started is not None else None,"result_to_insert":round((time.perf_counter()-self.result_at)*1000),"guard_and_insert":round((time.perf_counter()-insert_start)*1000)}
                self.insert_result="insert_requested" if sent_to_box else "guard_or_injection_rejected"
            self.text.delete("1.0","end");self.text.insert("1.0",text);self.set_transcript(True)
            if not sent_to_box:self.set_voice(True)
            if sent_to_box:
                self.set_status("Inserted in active field — review before sending")
            elif clip_outcome=="uncertain":
                self.show();self.set_status("Paste gesture incomplete — review the destination; no retry","#815c00")
            elif clip_outcome=="changed":
                self.show();self.set_status("Clipboard changed — text remains in panel","#815c00")
            elif clip_outcome=="copied" or protected_copy(self.root.winfo_id(),text):
                reason={"no_target":"No target selected","not_editable_or_changed":"Target not verified editable","focus_changed":"Target changed","return_to_target":"Original field not active","guard_or_injection_rejected":"Target or key safety check","auto_off":"Auto insert off"}.get(self.insert_result,"Auto insert not safe")
                self.set_status(reason+" • copied, press Ctrl+V","#815c00")
            else:
                self.show();self.set_status("Text in panel — copy manually","#815c00")
        else: self.set_status("No speech detected — microphone off")
        self.target=None;self.target_edit=None;self.health()
    def close(self):
        if self.pending or self.lang_pending: return
        self.close_settings(); self.close_languages()
        if self.state=="processing":
            self.abort(); return
        self.abort()
        if self.thread is not None:
            U.PostThreadMessageW(self.tid,0x0012,0,0)
            self.thread.join(timeout=1)
        if hasattr(self,"progress_view"):self.progress_view.close()
        self.save_layout()
        if self.tray: self.tray.stop()
        if self.warm:self.warm.close();self.warm=None
        if not self.test:FOCUS_SESSION.close()
        if not self.test:
            try:
                info={"pid":os.getpid(),"state":"stopped","mode":"suite"};atomic_json(HERE/"runtime-state.json",info)
            except OSError: pass
        self.root.destroy()

def ui_test():
    test_dir=tempfile.TemporaryDirectory(prefix="gholam-suite-qa-");td=Path(test_dir.name)
    from datetime import datetime,timezone
    for id,title,status,percent in (("sample","Test project","running",40),("second","Second project","waiting",20),("done","Archived","complete",100)):
        atomic_json(td/(id+".json"),dict(version=1,id=id,title=title,title_i18n={"fa":"پروژه "+id,"en":title},status=status,percent=percent,action="Review",action_i18n={"fa":"بررسی","en":"Review"},source_language="en",updated=datetime.now(timezone.utc).isoformat(),logs=[dict(at=datetime.now(timezone.utc).isoformat(),text="Test log",text_i18n={"fa":"لاگ آزمون","en":"Test log"},source_language="en")]))
    root=tk.Tk(); root.withdraw(); app=App(root,test=True,progress_dir=td); root.update_idletasks()
    assert len(app.progress_view.active_archive()[0])==2 and len(app.progress_view.active_archive()[1])==1
    app.progress_view.switch_language();assert app.progress_view.lang=="en"
    app.progress_view.toggle_tracking();assert not app.progress_view.enabled
    app.progress_view.toggle_tracking();assert app.progress_view.enabled
    req=app.progress_view.reset_all(confirmed=True);assert len(req)==2
    assert {r["request_id"] for r in req}=={r["request_id"] for r in app.progress_view.reset_all(confirmed=True)}
    assert not (td/"reset-requests"/"done.json").exists()
    app.show();root.update();app.set_voice(False);app.set_progress(False);root.update();app.fit_panel(initial=True);root.update()
    assert not app.voice_frame.winfo_ismapped() and not app.progress_view.frame.winfo_ismapped()
    folded=root.winfo_height()
    app.set_voice(True);app.set_progress(True);root.update();app.fit_panel(initial=True);root.update()
    assert app.voice_frame.winfo_ismapped() and app.progress_view.frame.winfo_ismapped() and root.winfo_height()>folded
    before_help=(app.voice_open,app.progress_open,app.transcript_open)
    app.toggle_help();root.update();app.fit_panel();root.update()
    assert app.help_open and app.help_view.frame.winfo_ismapped() and not app.scroll_shell.winfo_ismapped() and not app.global_footer.winfo_ismapped()
    app.help_view.set_language("fa");assert "شروع کار" in app.help_view.text.get("1.0","end")
    if "--help-preview-fa" in sys.argv:
        from PIL import ImageGrab
        target=Path(sys.argv[sys.argv.index("--help-preview-fa")+1])
        root.attributes("-alpha",1.0);root.update()
        hwnd=U.GetParent(root.winfo_id()) or root.winfo_id()
        ImageGrab.grab(window=hwnd).save(target)
        root.attributes("-alpha",0.96)
    app.help_view.set_language("en");assert "Getting started" in app.help_view.text.get("1.0","end")
    if "--help-preview" in sys.argv:
        from PIL import ImageGrab
        target=Path(sys.argv[sys.argv.index("--help-preview")+1])
        root.attributes("-alpha",1.0);root.update()
        hwnd=U.GetParent(root.winfo_id()) or root.winfo_id()
        ImageGrab.grab(window=hwnd).save(target)
        root.attributes("-alpha",0.96)
    app.toggle_help();root.update();app.fit_panel();root.update()
    assert not app.help_view.frame.winfo_ismapped() and app.scroll_shell.winfo_ismapped() and before_help==(app.voice_open,app.progress_open,app.transcript_open)
    if "--suite-preview" in sys.argv:
        from PIL import ImageGrab
        target=Path(sys.argv[sys.argv.index("--suite-preview")+1])
        root.attributes("-alpha",1.0);root.update()
        hwnd=U.GetParent(root.winfo_id()) or root.winfo_id()
        ImageGrab.grab(window=hwnd).save(target)
        root.attributes("-alpha",0.96)
    app.set_progress(False);root.update()
    app.text.insert("1.0","Preview, \u0633\u0644\u0627\u0645")
    assert app.text.get("1.0","end-1c")=="Preview, \u0633\u0644\u0627\u0645"
    assert app.state=="idle" and app.stream is None and not app.registered
    app.open_settings(); root.update_idletasks()
    app.setting_vars["show"][1].set("F6")
    app.apply_settings()
    assert app.config["show"]==("Ctrl + Alt","F6") and app.settings is None
    assert "F6" in app.key_cards["show"].cget("text")
    app.open_languages(); root.update_idletasks(); app.lang_vars[0].set(next(k for k,v in app.choices.items() if v=="de")); app.lang_vars[1].set(next(k for k,v in app.choices.items() if v=="fr")); app.apply_languages()
    assert app.languages=={"fa":"de","en":"fr"} and app.lang_settings is None
    assert "German" in app.fa.cget("text") and "French" in app.en.cget("text")
    # Verify actual window layout, opacity, collapse/reopen and log-style transcript.
    app.show(); root.update(); app.fit_panel(initial=True); root.update()
    assert root.overrideredirect() and abs(float(root.attributes("-alpha"))-0.96)<0.02
    assert int(app.text.cget("height"))>=7;app.set_transcript(True);root.update()
    app.set_transcript(False);root.update();app.fit_panel();root.update()
    h0=root.winfo_height()
    app.set_transcript(True); root.update(); app.fit_panel(); root.update()
    h1=root.winfo_height(); left,top,right,bottom=app.work_area()
    assert h1>h0 and root.winfo_y()>=top-2 and root.winfo_y()+h1<=bottom+2 and root.winfo_x()>=left-2 and root.winfo_x()+root.winfo_width()<=right+2,(h0,h1,root.winfo_x(),root.winfo_y(),bottom)
    app.text.focus_force();root.update();assert root.focus_get()==app.text
    # Synthetic text and a simulated state transition only: no microphone or API.
    app.text.delete("1.0","end")
    app.text.insert("1.0",("متن آزمایشی برای بررسی خوانایی و اسکرول.\nHello — local transcription preview.\n")*9)
    root.update();app.text.yview_moveto(1);root.update()
    assert app.text.yview()[0]>0
    assert app.text_scroll.winfo_width()<=9,app.text_scroll.winfo_width()
    app.text.yview_moveto(0)
    app.lang=app.languages["fa"];app.state="processing";app.set_status("PROCESSING locally — microphone off","#815c00");app.controls();root.update()
    assert app.busy_shown and app.busy_progress.winfo_ismapped() and app.fa.cget("text")=="Processing…" and app.busy_progress.running and app.busy_progress.winfo_height()<=5
    v=app.busy_progress.phase;root.after(180,lambda:None)
    deadline=time.monotonic()+0.18
    while time.monotonic()<deadline: root.update();time.sleep(0.012)
    assert app.busy_progress.phase!=v, "Progress animation did not advance"
    app.fit_panel();root.update()
    assert root.winfo_y()+root.winfo_height()<=bottom+2

    if "--preview-image" in sys.argv:
        from PIL import ImageGrab
        target=Path(sys.argv[sys.argv.index("--preview-image")+1])
        root.attributes("-alpha",1.0); root.update()
        hwnd=U.GetParent(root.winfo_id()) or root.winfo_id()
        ImageGrab.grab(window=hwnd).save(target)
        root.attributes("-alpha",0.96)
    app.state="idle";app.controls();root.update()
    assert not app.busy_shown and not app.busy_progress.winfo_ismapped()
    assert app.fa.cget("text")=="Record German"
    app.set_transcript(False);root.update();app.fit_panel();root.update()
    assert root.winfo_height()<h1
    app.hide();root.update();assert root.state()=="withdrawn"
    app.show();root.update();assert root.state()=="normal"
    app.set_transcript(True);root.update();app.fit_panel();root.update()
    orig=(root.winfo_x(),root.winfo_y(),root.winfo_width(),root.winfo_height())
    app.resize_to("LT",-55,-65,orig);root.update()
    wide,tall=root.winfo_width(),root.winfo_height()
    assert wide>orig[2] and tall>orig[3],(orig,wide,tall)
    orig2=(root.winfo_x(),root.winfo_y(),wide,tall)
    app.resize_to("RB",-35,-45,orig2);root.update()
    assert root.winfo_width()<wide and root.winfo_height()<tall
    left,top,right,bottom=app.work_area()
    assert root.winfo_x()>=left-2 and root.winfo_x()+root.winfo_width()<=right+2 and root.winfo_y()>=top-2 and root.winfo_y()+root.winfo_height()<=bottom+2
    app.close();test_dir.cleanup(); print(f"SUITE_GUI_TEST_PASS help=true sections=true global_reset=true bilingual=true folded={folded} compact={h0} expanded={h1} bounds={bottom} opacity=.96 scroll<=9 animated=true")

if __name__=="__main__":
    if "--ui-test" in sys.argv:
        ui_test()
    elif "--preview" in sys.argv:
        # Never use the real user's projects or microphone in preview mode.
        with tempfile.TemporaryDirectory(prefix="gholam-suite-preview-") as td:
            root=tk.Tk(); app=App(root,test=True,progress_dir=Path(td))
            app.text.insert("1.0","سلام، این یک نمونهٔ تایپ صوتی محلی است.\nHello, this is local voice typing."); app.set_transcript(True)
            root.mainloop()
    elif "--transcribe-file" in sys.argv:
        i=sys.argv.index("--transcribe-file")
        lang,path=sys.argv[i+1:i+3]
        if lang not in catalog.LANGUAGES: raise ValueError("Unsupported language code")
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
            progress_mutex=K.CreateMutexW(None,True,r"Local\GholamProgressPanel")
            progress_exists=C.get_last_error()==183
            if not progress_mutex or progress_exists:
                if progress_mutex:K.CloseHandle(progress_mutex)
                K.CloseHandle(event);K.CloseHandle(mutex)
                raise RuntimeError("Legacy Progress is still running; close it before starting Suite.")
            progress_event=K.CreateEventW(None,False,False,r"Local\GholamProgressShow")
            if not progress_event:K.CloseHandle(progress_mutex);K.CloseHandle(event);K.CloseHandle(mutex);raise C.WinError(C.get_last_error())
            try:
                root=tk.Tk()
                if "--tray" in sys.argv: root.withdraw()
                app=App(root); app.show_event=event;app.progress_event=progress_event
                if "--tray" in sys.argv: root.withdraw()
                app.health(); root.mainloop()
            except Exception:
                import traceback
                (HERE/"launch-error.log").write_text(traceback.format_exc(),encoding="utf-8")
                from tkinter import messagebox
                messagebox.showerror("Gholam","Could not start. See launch-error.log in the Gholam Suite folder.")
                raise
            finally:
                K.ReleaseMutex.argtypes=[W.HANDLE];K.ReleaseMutex(progress_mutex);K.CloseHandle(progress_event);K.CloseHandle(progress_mutex);K.CloseHandle(event); K.CloseHandle(mutex)

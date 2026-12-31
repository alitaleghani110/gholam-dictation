"""Conservative Linux desktop integration: native X11 grabs, private local IPC.
Wayland uses desktop compositor shortcuts -> fixed commands; no input injection.
"""
import fcntl, os, queue, select, threading, time
from pathlib import Path
DEFAULT_KEYS={"show":("Ctrl + Shift","F7"),"record1":("Ctrl + Shift","F9"),"record2":("Ctrl + Shift","F10")}
MODIFIERS=("Ctrl + Shift","Ctrl + Alt","Ctrl + Alt + Shift")
KEYS=tuple(f"F{i}" for i in range(1,12))
COMMANDS={"show","toggle","record1","record2","stop"}
def real_x11():
    return bool(os.environ.get("DISPLAY")) and not os.environ.get("WAYLAND_DISPLAY") and os.environ.get("XDG_SESSION_TYPE","").lower()!="wayland"
def validate_hotkeys(value):
    if not isinstance(value,dict) or set(value)!=set(DEFAULT_KEYS):raise ValueError("Choose three shortcuts")
    out={}
    for a,p in value.items():
        if not isinstance(p,(tuple,list)) or len(p)!=2 or p[0] not in MODIFIERS or p[1] not in KEYS:raise ValueError("Invalid shortcut")
        # Linux reserves Ctrl+Alt+Fn for virtual terminals. Do not grab it.
        if "Alt" in p[0]:raise ValueError("Ctrl+Alt+Fn is reserved on Linux; choose Ctrl+Shift+Fn")
        out[a]=tuple(p)
    if len(set(out.values()))!=3:raise ValueError("Shortcuts must be different")
    return out
class LocalControl:
    """One user-owned mailbox; only fixed commands, no socket or network listener."""
    def __init__(self,dir,events):
        from linux_paths import private_dir
        import uuid
        self.dir=private_dir(dir);self.events=events
        self.mail=private_dir(self.dir/"commands");self.instance=self.dir/"instance.json"
        self.lockfile=os.fdopen(os.open(self.dir/"instance.lock",os.O_CREAT|os.O_RDWR|os.O_NOFOLLOW,0o600),"r+")
        try:fcntl.flock(self.lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB);self.primary=True
        except BlockingIOError:self.primary=False;self.lockfile.close()
        self.thread=None;self.closing=threading.Event()
        if self.primary:
            self.token=uuid.uuid4().hex;self._atomic(self.instance,{"token":self.token})
            self.thread=threading.Thread(target=self._serve,daemon=True);self.thread.start()
    @staticmethod
    def _atomic(path,data):
        import json,tempfile
        fd,tmp=tempfile.mkstemp(prefix=".control-",dir=path.parent)
        try:
            with os.fdopen(fd,"w",encoding="ascii") as f:json.dump(data,f)
            os.replace(tmp,path)
        finally:
            if os.path.exists(tmp):os.unlink(tmp)
    @staticmethod
    def _read(path):
        import json,stat
        try:
            s=path.lstat()
            if not stat.S_ISREG(s.st_mode) or s.st_uid!=os.getuid() or s.st_mode&0o077 or s.st_size>1024:return None
            return json.loads(path.read_text(encoding="ascii"))
        except (OSError,ValueError,UnicodeError):return None
    def _serve(self):
        import re
        while not self.closing.wait(.15):
            for p in sorted(self.mail.glob("*.request"))[:100]:
                if not re.fullmatch(r"[a-f0-9]{32}\.request",p.name):continue
                data=self._read(p)
                try:p.unlink()
                except OSError:continue
                if isinstance(data,dict) and data.get("token")==self.token and isinstance(data.get("command"),str) and data["command"] in COMMANDS and isinstance(data.get("created"),(float,int)) and 0<=time.time()-data["created"]<=5:
                    self.events.put(data["command"])
                    self._atomic(p.with_suffix(".ack"),{"token":self.token})
    def forward(self,cmd):
        import uuid,re
        if cmd not in COMMANDS:raise ValueError("Invalid command")
        token=None
        for _ in range(15):
            v=self._read(self.instance)
            if isinstance(v,dict) and re.fullmatch(r"[a-f0-9]{32}",str(v.get("token",""))):token=v["token"];break
            time.sleep(.1)
        if not token:return False
        p=self.mail/(uuid.uuid4().hex+".request");ack=p.with_suffix(".ack")
        self._atomic(p,{"token":token,"command":cmd,"created":time.time()})
        try:
            for _ in range(25):
                v=self._read(ack)
                if isinstance(v,dict) and v.get("token")==token:return True
                time.sleep(.1)
            return False
        finally:
            for f in (p,ack):
                try:f.unlink()
                except FileNotFoundError:pass
    def close(self):
        if not self.primary:return
        self.closing.set()
        if self.thread:self.thread.join(.6)
        try:
            v=self._read(self.instance)
            if isinstance(v,dict) and v.get("token")==self.token:self.instance.unlink()
        finally:self.lockfile.close();self.primary=False
class X11Hotkeys:
    def __init__(self,events):
        self.events=events;self.commands=queue.Queue();self.thread=None
        self.ready=queue.Queue();self.closed=False
    def start(self,keys):
        if not real_x11():return False,"Wayland or no native X11: set desktop shortcuts"
        self.thread=threading.Thread(target=self._loop,args=(validate_hotkeys(keys),),daemon=True);self.thread.start()
        try:return self.ready.get(timeout=3)
        except queue.Empty:return False,"Global shortcut connection timed out"
    def rebind(self,keys):
        keys=validate_hotkeys(keys)
        if not self.thread or not self.thread.is_alive():return False,"X11 shortcut service unavailable"
        reply=queue.Queue();self.commands.put((keys,reply))
        try:return reply.get(timeout=3)
        except queue.Empty:return False,"Shortcut update timed out"
    def close(self):
        self.closed=True
        if self.thread:self.thread.join(.6)
    def _loop(self,keys):
        d=None;grabs=[];active={};held=set();last_release={}
        try:
            from Xlib import X,XK,display,error
            d=display.Display();root=d.screen().root
            # Include CapsLock / NumLock / ScrollLock mask combinations.
            lock_codes={d.keysym_to_keycode(XK.string_to_keysym(n)) for n in ("Caps_Lock","Num_Lock","Scroll_Lock")}
            locks=[1<<i for i,codes in enumerate(d.get_modifier_mapping()) if any(v in lock_codes and v for v in codes)]
            masks={0}
            for m in locks:masks|={x|m for x in masks}
            lockmask=0
            for m in locks:lockmask|=m
            mods=X.ControlMask|X.ShiftMask
            def clear():
                for code,mask in grabs:root.ungrab_key(code,mask)
                d.sync();grabs.clear();active.clear();held.clear()
            def bind(config):
                failed=[]
                for name,p in config.items():
                    code=d.keysym_to_keycode(XK.string_to_keysym(p[1]))
                    if not code:failed.append(name);continue
                    for mask in masks:
                        catcher=error.CatchError(error.BadAccess, error.BadValue)
                        root.grab_key(code,mods|mask,False,X.GrabModeAsync,X.GrabModeAsync,onerror=catcher);d.sync()
                        if catcher.get_error() is not None:failed.append(name)
                        else:grabs.append((code,mods|mask))
                    active[code]="toggle" if name=="show" else name
                return failed
            failures=bind(keys)
            if failures:clear();self.ready.put((False,"Shortcut already in use: "+", ".join(sorted(set(failures)))))
            else:self.ready.put((True,"X11 shortcuts ready"))
            current=keys if not failures else None
            while not self.closed:
                try:
                    while True:
                        nextkeys,reply=self.commands.get_nowait();old=current;clear();fail=bind(nextkeys)
                        if fail:
                            clear();rollback=bind(old) if old else []
                            if rollback:clear();current=None
                            reply.put((False,"Conflict; prior shortcuts "+("unavailable" if rollback or not old else "restored")))
                        else:current=nextkeys;reply.put((True,"X11 shortcuts ready"))
                except queue.Empty:pass
                if not d.pending_events():select.select([d.fileno()],[],[],.08)
                while d.pending_events():
                    ev=d.next_event()
                    if ev.type==X.KeyPress and ev.detail in active and (ev.state&~lockmask)&(X.ShiftMask|X.ControlMask|X.Mod1Mask|X.Mod4Mask)==mods:
                        if ev.detail not in held and last_release.get(ev.detail)!=ev.time:self.events.put(active[ev.detail])
                        held.add(ev.detail)
                    elif ev.type==X.KeyRelease:
                        held.discard(ev.detail);last_release[ev.detail]=ev.time
        except Exception as exc:
            if self.ready.empty():self.ready.put((False,"X11 shortcuts unavailable"))
        finally:
            if d:
                try:d.close()
                except Exception:pass
def x11_tray_available():
    if not real_x11():return False
    try:
        from Xlib import display
        d=display.Display()
        try:
            owner=d.get_selection_owner(d.intern_atom("_NET_SYSTEM_TRAY_S"+str(d.get_default_screen())))
            return bool(owner)
        finally:d.close()
    except Exception:return False

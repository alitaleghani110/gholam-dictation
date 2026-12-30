import sys,queue,threading,ctypes as C
from pathlib import Path
project=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(project/"src"))
import gholam_dictation as a
candidates=[]
for key in a.FUNCTION_KEYS:
    pair=("Ctrl + Shift",key); mods,vk=a.keycode(pair)
    if a.U.RegisterHotKey(None,301,mods|0x4000,vk):
        a.U.UnregisterHotKey(None,301); candidates.append(pair)
assert len(candidates)>=4,candidates
old=dict(zip(a.ORDER,candidates[:3]))
blocked=candidates[3]; mods,vk=a.keycode(blocked)
assert a.U.RegisterHotKey(None,302,mods|0x4000,vk)
events=queue.Queue(); ready=queue.Queue(); commands=queue.Queue()
thread=threading.Thread(target=a.hotkey_loop,args=(events,ready,commands,old),daemon=True); thread.start()
tid,ids,failed=ready.get(timeout=5)
try:
    assert not failed and len(ids)==3
    proposed=old.copy(); proposed["show"]=blocked
    commands.put(proposed); assert a.U.PostThreadMessageW(tid,a.REBIND_MSG,0,0)
    kind,restored,ids,failures,rollback=events.get(timeout=5)
    assert kind=="rebind" and restored==old and len(ids)==3 and failures==["show"] and not rollback
    print("LIVE_WINDOWS_COLLISION_ROLLBACK_PASS")
    a.U.UnregisterHotKey(None,302)
    commands.put(proposed); assert a.U.PostThreadMessageW(tid,a.REBIND_MSG,0,0)
    kind,config,ids,failures,rollback=events.get(timeout=5)
    assert kind=="rebind" and config==proposed and len(ids)==3 and not failures and not rollback
    print("LIVE_WINDOWS_REBIND_PASS")
finally:
    a.U.UnregisterHotKey(None,302)
    a.U.PostThreadMessageW(tid,0x0012,0,0);thread.join(timeout=3)


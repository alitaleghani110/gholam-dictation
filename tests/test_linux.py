import os,json,queue,subprocess,sys,tempfile,unittest,wave,socket
from pathlib import Path
if sys.platform!="linux":raise unittest.SkipTest("Linux-only checks")
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from linux_desktop import validate_hotkeys,DEFAULT_KEYS,LocalControl,real_x11,X11Hotkeys
from linux_engine import write_audio
from progress_view import ProgressStore
from linux_paths import private_dir
import importlib.util
spec=importlib.util.spec_from_file_location("publish_linux",ROOT/"progress/publish-linux.py");p=importlib.util.module_from_spec(spec);spec.loader.exec_module(p)
class ProtocolTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
 def tearDown(self):self.tmp.cleanup()
 def pub(self,**kw):return p.publish(self.root,"test","نمونه",title_en="Test",**kw)
 def test_unknown(self):self.assertIsNone(self.pub()["percent"])
 def test_actual_milestone(self):self.assertEqual(self.pub(done=2,total=3)["percent"],66)
 def test_100_guard(self):self.assertEqual(self.pub(percent=100)["percent"],99);self.assertEqual(self.pub(status="complete")["percent"],100)
 def test_bad_id(self):
    with self.assertRaises(ValueError):p.publish(self.root,"../evil","x")
 def testBadInputs(self):
    for kw in [dict(percent=101),dict(done=2,total=1),dict(done=1),dict(total=0,done=0),dict(percent=30,done=1,total=2),dict(status="wrong")]:
     with self.assertRaises(ValueError):self.pub(**kw)
 def test_i18n(self):
    self.pub(action="آزمون",action_en="Testing",log="درست",log_en="Valid")
    d=ProgressStore(self.root).read()[0]
    self.assertEqual(d["title_i18n"]["en"],"Test");self.assertEqual(d["logs"][0]["text_i18n"]["en"],"Valid")
 def test_compact_receipt(self):self.assertNotIn("logs",self.pub(log="step"))
 def test_bounded_history(self):
    for i in range(70):self.pub(log=str(i))
    self.assertEqual(len(ProgressStore(self.root).read()[0]["logs"]),60)
 def test_reset(self):
    self.pub();st=ProgressStore(self.root);r=st.queue_all()[0];self.assertEqual(self.pub()["reset_request"]["request_id"],r["request_id"])
    self.assertEqual(p.resets(self.root)[0]["project_id"],"test")
    with self.assertRaises(ValueError):p.resets(self.root,"test","0"*32,"completed")
    p.resets(self.root,"test",r["request_id"],"completed");self.assertEqual(p.resets(self.root),[])
 def test_invalid_nonprivate(self):
    q=self.root/"public";q.mkdir(mode=0o755)
    with self.assertRaises(PermissionError):p.publish(q,"test","x")
 def test_symlink_dir(self):
    q=self.root/"link";q.symlink_to(self.root)
    with self.assertRaises(PermissionError):p.publish(q,"test","x")
 def test_cli(self):
    r=subprocess.check_output([sys.executable,str(ROOT/"progress/publish-linux.py"),"--state-dir",str(self.root),"publish","--id","cli","--title","test","--done","1","--total","4"],text=True)
    self.assertEqual(json.loads(r)["percent"],25)
class DesktopTests(unittest.TestCase):
 def test_keys(self):self.assertEqual(validate_hotkeys(DEFAULT_KEYS),DEFAULT_KEYS)
 def test_duplicate(self):
    with self.assertRaises(ValueError):validate_hotkeys(dict(DEFAULT_KEYS,record1=DEFAULT_KEYS["show"]))
 def test_reserved_linux(self):
    with self.assertRaises(ValueError):validate_hotkeys(dict(DEFAULT_KEYS,record1=("Ctrl + Alt","F9")))
 def test_ipc(self):
    with tempfile.TemporaryDirectory() as d:
     q=queue.Queue();a=LocalControl(Path(d),q)
     try:
      b=LocalControl(Path(d),q);self.assertFalse(b.primary);self.assertTrue(b.forward("record1"));self.assertEqual(q.get(timeout=1),"record1")
      with self.assertRaises(ValueError):b.forward("exec")
      self.assertEqual((Path(d)/"instance.json").stat().st_mode&0o777,0o600)
     finally:a.close()
 def test_audio_resample(self):
    with tempfile.TemporaryDirectory() as d:
     f=Path(d)/"out.wav";write_audio(f,[b"\x00\x00"*4800],48000)
     with wave.open(str(f),"rb") as w:self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()),(16000,1,2,1600))
 @unittest.skipUnless(real_x11(),"native X11 required")
 def test_x11_real_grab(self):
    from Xlib import display,X,XK
    from Xlib.ext import xtest
    q=queue.Queue();a=X11Hotkeys(q);b=X11Hotkeys(queue.Queue())
    ok,msg=a.start(DEFAULT_KEYS);self.assertTrue(ok,msg)
    d=display.Display()
    try:
     ok,msg=b.start(DEFAULT_KEYS);self.assertFalse(ok,"conflict not caught")
     c=d.keysym_to_keycode(XK.string_to_keysym("Control_L"));s=d.keysym_to_keycode(XK.string_to_keysym("Shift_L"));f=d.keysym_to_keycode(XK.string_to_keysym("F9"))
     for k in (c,s,f):xtest.fake_input(d,X.KeyPress,k)
     for k in (f,s,c):xtest.fake_input(d,X.KeyRelease,k)
     d.sync();self.assertEqual(q.get(timeout=2),"record1")
     # Collision rollback: keep old keys when proposed overlaps another owner.
     b.close();other=X11Hotkeys(queue.Queue());config={k:("Ctrl + Shift",v) for k,v in zip(DEFAULT_KEYS,("F1","F2","F3"))};self.assertTrue(other.start(config)[0])
     try:self.assertFalse(a.rebind(config)[0])
     finally:other.close()
    finally:b.close();a.close();d.close()
if __name__=="__main__":unittest.main()

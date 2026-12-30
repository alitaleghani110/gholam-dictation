import hashlib, importlib.util, json, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"scripts"))
import gholam_dictation as app
import bootstrap_runtime as runtime

class Core(unittest.TestCase):
    def test_safety_gate(self):
        self.assertFalse(app.safe_to_paste(None))
        with patch.object(app,"snapshot",return_value=("different",42,"ChatGPT")):
            self.assertFalse(app.safe_to_paste(("original",42,"ChatGPT")))
    def test_valid_json(self):
        with patch.object(app,"node_path",return_value="node"), patch.object(app.subprocess,"run") as run:
            run.return_value.returncode=0
            run.return_value.stdout='{"text":"\\u0633\\u0644\\u0627\\u0645"}'.encode('utf-8')
            self.assertEqual(app.recognize("sample.wav","fa"),"\u0633\u0644\u0627\u0645")
    def test_invalid_json_type(self):
        with patch.object(app,"node_path",return_value="node"), patch.object(app.subprocess,"run") as run:
            run.return_value.returncode=0; run.return_value.stdout=b'{"text":123}'
            with self.assertRaises(RuntimeError): app.recognize("sample.wav","fa")
    def test_audio_resample(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"silence.wav"
            app.write_audio(p,[b"\x00\x00"*4410],44100)
            with wave.open(str(p),"rb") as w:
                self.assertEqual((w.getframerate(),w.getnchannels(),w.getsampwidth(),w.getnframes()),(16000,1,2,1600))
    def test_empty_audio(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(RuntimeError): app.write_audio(Path(d)/"empty.wav",[],16000)
    def test_manifest(self):
        info=json.loads((ROOT/"runtime-manifest.json").read_text(encoding="utf-8-sig"))
        self.assertEqual({x["path"] for x in info["files"]},runtime.ALLOWED)
        for x in info["files"]:
            self.assertEqual(len(x["sha256"]),64)
            self.assertTrue(x["url"].startswith("https://"))
    def test_runtime_hash(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"payload"; p.write_bytes(b"test")
            item={"bytes":4,"sha256":hashlib.sha256(b"test").hexdigest()}
            self.assertTrue(runtime.valid(p,item))
            p.write_bytes(b"fake"); self.assertFalse(runtime.valid(p,item))
    def test_path_escape(self):
        with self.assertRaises(ValueError): runtime.destination(ROOT,{"path":"../outside"})
class Hotkeys(unittest.TestCase):
    def test_allowed_defaults(self):
        self.assertEqual(app.validate_hotkeys(app.DEFAULT_KEYS),app.DEFAULT_KEYS)
    def test_reject_duplicate(self):
        keys=app.DEFAULT_KEYS.copy(); keys["show"]=keys["fa"]
        with self.assertRaises(ValueError): app.validate_hotkeys(keys)
    def test_reject_reserved_or_unsafe(self):
        for pair in [("Ctrl","F7"),("Win + Alt","F7"),("Ctrl + Alt","F12"),("Ctrl + Alt","A")]:
            keys=app.DEFAULT_KEYS.copy(); keys["show"]=pair
            with self.subTest(pair=pair), self.assertRaises(ValueError): app.validate_hotkeys(keys)
    def test_settings_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"hotkeys.json"; keys=app.DEFAULT_KEYS.copy(); keys["show"]=("Ctrl + Shift","F6")
            app.save_hotkeys(keys,p)
            self.assertEqual(app.load_hotkeys(p),(keys,""))
            p.write_text("{}")
            self.assertEqual(app.load_hotkeys(p)[0],app.DEFAULT_KEYS)
            self.assertTrue(app.load_hotkeys(p)[1])
    def test_rebind_success(self):
        old=app.DEFAULT_KEYS.copy(); new=old.copy(); new["show"]=("Ctrl + Shift","F6")
        bound={}
        def register(i,m,k):
            if (m,k) in bound.values(): return False
            bound[i]=(m,k); return True
        def unregister(i): bound.pop(i,None)
        active,_=app.register_set(old,register)
        config,ids,failures,rollback=app.transactional_rebind(old,active,new,register,unregister)
        self.assertEqual(config,new); self.assertEqual(set(ids),{1,2,3})
        self.assertFalse(failures or rollback)
    def test_rebind_collision_rolls_back(self):
        old=app.DEFAULT_KEYS.copy(); proposed=old.copy(); proposed["show"]=("Ctrl + Shift","F6")
        blocked=(6|0x4000,0x75); bound={}
        def register(i,m,k):
            if (m,k)==blocked or (m,k) in bound.values(): return False
            bound[i]=(m,k); return True
        def unregister(i): bound.pop(i,None)
        active,_=app.register_set(old,register)
        config,ids,failures,rollback=app.transactional_rebind(old,active,proposed,register,unregister)
        self.assertEqual(config,old); self.assertEqual(set(ids),{1,2,3})
        self.assertEqual(failures,["show"]); self.assertFalse(rollback)
        self.assertEqual(bound[3],(3|0x4000,0x76))
if __name__=="__main__": unittest.main()


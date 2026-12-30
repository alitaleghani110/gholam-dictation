import hashlib, importlib.util, json, sys, tempfile, unittest, wave
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src")); sys.path.insert(0,str(ROOT/"scripts"))
import gholam_dictation as app
import bootstrap_runtime as runtime
import models_catalog as catalog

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
class Languages(unittest.TestCase):
    def test_catalog_coverage(self):
        self.assertEqual(len(catalog.LANGUAGES),94)
        self.assertEqual(len({x["path"] for x in catalog.LANGUAGES.values()}),37)
        self.assertEqual(catalog.DEFAULT,("fa","en"))
    def test_two_distinct(self):
        for codes in [["fa"],["fa","fa"],["fa","xx"],["fa","en","de"],["fa",[]]]:
            with self.subTest(codes=codes),self.assertRaises(ValueError): catalog.validate_selection(codes)
    def test_shared_model_dedup(self):
        items=catalog.selected_items(("fr","de"))
        self.assertEqual(len(items),3)
        self.assertEqual(sum(i["path"].endswith("fr-de.tzf.gz") for i in items),1)
        self.assertEqual(len(catalog.selected_items(("fa","en"))),4)
    def test_selection_roundtrip(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/"languages.json"; catalog.save_selection(("de","fr"),p)
            self.assertEqual(catalog.load_selection(p)[0],("de","fr"))
            with self.assertRaises(ValueError): catalog.save_selection(("fa","fa"),p)
            self.assertEqual(catalog.load_selection(p)[0],("de","fr"))
    def test_install_selected_only(self):
        with patch.object(catalog,"install") as install:
            self.assertEqual(catalog.ensure_selected(("en","ru")),("en","ru"))
            self.assertEqual(install.call_count,3)
    def test_reject_unpinned_artifact(self):
        i=dict(catalog.ITEMS[catalog.SHARED[0]]); i["url"]="https://example.invalid/fake"
        with self.assertRaises(ValueError): catalog.install(i)
    def test_unchanged_nonchat_target(self):
        t=(123,456,789,"Notepad")
        with patch.object(app,"snapshot",return_value=t),patch.object(app.U,"GetAsyncKeyState",return_value=0):
            self.assertTrue(app.safe_to_paste(t))
    def test_changed_target_or_modifier_no_paste(self):
        t=(123,456,789,"Notepad")
        with patch.object(app,"snapshot",return_value=(123,457,789,"Notepad")),patch.object(app.U,"SendInput") as send:
            self.assertFalse(app.paste(t,"test"));send.assert_not_called()
        with patch.object(app,"snapshot",return_value=t),patch.object(app.U,"GetAsyncKeyState",return_value=0x8000):
            self.assertFalse(app.safe_to_paste(t))
    def test_injection_result(self):
        t=(123,456,789,"Notepad")
        with patch.object(app,"safe_to_paste",return_value=True),patch.object(app.U,"SendInput",return_value=8):
            self.assertTrue(app.paste(t,"test"))
        with patch.object(app,"safe_to_paste",return_value=True),patch.object(app.U,"SendInput",return_value=0):
            self.assertFalse(app.paste(t,"test"))
    def test_no_control_or_oversize_input(self):
        t=(123,456,789,"Notepad")
        with patch.object(app.U,"SendInput") as send:
            for value in ("", "line\nfeed", "\t", "x"*4097):
                self.assertFalse(app.paste(t,value))
            send.assert_not_called()
if __name__=="__main__": unittest.main()

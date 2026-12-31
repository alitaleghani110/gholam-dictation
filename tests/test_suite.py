import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
from progress_view import ProgressStore, atomic_json, ProgressView, now
from help_view import GUIDE
import gholam_suite as app
import clipboard_guard_fast as guard

class ProgressProtocol(unittest.TestCase):
 def setUp(self):
    self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.store=ProgressStore(self.root)
    for id,status,percent in (("one","running",30),("two","waiting",None),("old","complete",100)):
        atomic_json(self.root/(id+".json"),dict(version=1,id=id,title=id,status=status,percent=percent,action="Review",updated=now(),logs=[]))
 def tearDown(self):self.tmp.cleanup()
 def test_cache(self):
    first=self.store.read();n=self.store.reads
    self.assertEqual(len(first),3);self.store.read();self.assertEqual(self.store.reads,n)
 def test_invalid_is_ignored(self):
    atomic_json(self.root/"bad.json",dict(version=1,id="different",title="bad",status="running",percent=200,updated=now()))
    self.assertEqual(len(self.store.read()),3)
 def test_global_reset_dedup(self):
    before={p.name:p.read_bytes() for p in self.root.glob("*.json")}
    one=self.store.queue_all();two=self.store.queue_all()
    self.assertEqual({r["project_id"] for r in one},{"one","two"})
    self.assertEqual({r["request_id"] for r in one},{r["request_id"] for r in two})
    self.assertFalse((self.root/"reset-requests"/"old.json").exists())
    self.assertEqual(before,{p.name:p.read_bytes() for p in self.root.glob("*.json")})
 def test_localization(self):
    v=object.__new__(ProgressView);v.lang="en"
    d=dict(title="نمونه",title_i18n={"fa":"نمونه","en":"Example"},source_language="fa")
    self.assertEqual(v.text(d,"title"),"Example");v.lang="fa";self.assertEqual(v.text(d,"title"),"نمونه")
 def test_help_languages(self):
    self.assertEqual(set(GUIDE),{"fa","en"});self.assertEqual(len(GUIDE["fa"]),len(GUIDE["en"]))
    self.assertIn("Ctrl+Alt+F9",str(GUIDE["en"]))

class FastPaste(unittest.TestCase):
 def test_single_paste(self):
    t=(11,22,33,"Scratch browser")
    with patch.object(app,"snapshot",return_value=t),patch.object(app,"modifiers_down",return_value=False),patch.object(app,"protected_copy_seq",return_value=700),patch.object(app,"safe_to_paste",return_value=True),patch.object(app.U,"GetClipboardSequenceNumber",return_value=700),patch.object(app.U,"SendInput",return_value=4) as put:
        self.assertEqual(app.fast_clipboard_paste(t,"long text","33|50004|1,22",1),"accepted")
        self.assertEqual(put.call_count,1);n,items,size=put.call_args.args
        self.assertEqual(n,4);self.assertEqual([(i.data.ki.wVk,i.data.ki.dwFlags) for i in items],[(0x11,0),(0x56,0),(0x56,2),(0x11,2)])
 def test_clipboard_changed(self):
    t=(11,22,33,"Scratch browser")
    with patch.object(app,"snapshot",return_value=t),patch.object(app,"modifiers_down",return_value=False),patch.object(app,"protected_copy_seq",return_value=700),patch.object(app,"safe_to_paste",return_value=True),patch.object(app.U,"GetClipboardSequenceNumber",return_value=701),patch.object(app.U,"SendInput") as put:
        self.assertEqual(app.fast_clipboard_paste(t,"long text","33|50004|1,22",1),"changed");put.assert_not_called()
 def test_changed_edit(self):
    t=(11,22,33,"Scratch browser")
    with patch.object(app,"snapshot",return_value=t),patch.object(app,"modifiers_down",return_value=False),patch.object(app,"protected_copy_seq",return_value=700),patch.object(app,"safe_to_paste",return_value=False),patch.object(app.U,"GetClipboardSequenceNumber",return_value=700),patch.object(app.U,"SendInput") as put:
        self.assertEqual(app.fast_clipboard_paste(t,"text","33|50004|1,22",1),"copied");put.assert_not_called()
 def test_partial_never_retry_paste(self):
    t=(11,22,33,"Scratch browser")
    with patch.object(app,"snapshot",return_value=t),patch.object(app,"modifiers_down",return_value=False),patch.object(app,"protected_copy_seq",return_value=700),patch.object(app,"safe_to_paste",return_value=True),patch.object(app.U,"GetClipboardSequenceNumber",return_value=700),patch.object(app.U,"SendInput",side_effect=[2,2]) as put:
        self.assertEqual(app.fast_clipboard_paste(t,"text","33|50004|1,22",1),"uncertain");self.assertEqual(put.call_count,2);self.assertEqual([x.data.ki.dwFlags for x in put.call_args_list[1].args[1]],[2,2])
 def test_no_verified_token_no_copy(self):
    with patch.object(app,"protected_copy_seq") as cp,patch.object(app.U,"SendInput") as put:
        self.assertEqual(app.fast_clipboard_paste((11,22,33,"Scratch"),"text",None,1),"blocked");cp.assert_not_called();put.assert_not_called()
 def test_exclusion_sequence(self):
    with patch.object(guard,"_block",side_effect=[101,102]),patch.object(guard.U,"RegisterClipboardFormatW",return_value=50000),patch.object(guard.U,"OpenClipboard",return_value=True),patch.object(guard.U,"EmptyClipboard",return_value=True),patch.object(guard.U,"SetClipboardData",side_effect=[101,102]) as write,patch.object(guard.U,"IsClipboardFormatAvailable",return_value=True),patch.object(guard.U,"CloseClipboard"),patch.object(guard.U,"GetClipboardSequenceNumber",side_effect=[700,700]),patch.object(guard.K,"GlobalFree"):
        self.assertEqual(guard.protected_copy_seq(1,"سلام"),700);self.assertEqual([c.args for c in write.call_args_list],[(50000,101),(13,102)])
 def test_browser_token_changes(self):
    t=(11,22,33,"Scratch browser")
    with patch.object(app,"snapshot",return_value=t),patch.object(app,"needs_edit_probe",return_value=True),patch.object(app,"editable_token",return_value="33|50004|1,22"),patch.object(app,"modifiers_down",return_value=False):
        self.assertEqual(app.arm_target(t),(t,"33|50004|1,22"))
        self.assertTrue(app.safe_to_paste(t,"33|50004|1,22"))
        self.assertFalse(app.safe_to_paste(t,"33|50004|1,99"))
if __name__=="__main__":unittest.main()

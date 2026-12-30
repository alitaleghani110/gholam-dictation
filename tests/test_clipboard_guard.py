import ctypes as C,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"src"))
import clipboard_guard as guard
class ClipboardGuard(unittest.TestCase):
    def test_exclusion_first(self):
        with patch.object(guard,"_block",side_effect=[101,102]),patch.object(guard.U,"RegisterClipboardFormatW",return_value=50000),patch.object(guard.U,"OpenClipboard",return_value=True),patch.object(guard.U,"EmptyClipboard",return_value=True),patch.object(guard.U,"SetClipboardData",side_effect=[101,102]) as write,patch.object(guard.U,"IsClipboardFormatAvailable",return_value=True),patch.object(guard.U,"CloseClipboard"),patch.object(guard.K,"GlobalFree") as free:
            self.assertTrue(guard.protected_copy(1,"سلام"))
            self.assertEqual([c.args for c in write.call_args_list],[(50000,101),(13,102)])
            free.assert_not_called()
    def test_exclusion_failure_no_text(self):
        with patch.object(guard,"_block",side_effect=[101,102]),patch.object(guard.U,"RegisterClipboardFormatW",return_value=50000),patch.object(guard.U,"OpenClipboard",return_value=True),patch.object(guard.U,"EmptyClipboard",return_value=True),patch.object(guard.U,"SetClipboardData",return_value=0) as write,patch.object(guard.U,"CloseClipboard"),patch.object(guard.K,"GlobalFree") as free:
            self.assertFalse(guard.protected_copy(1,"test"))
            write.assert_called_once_with(50000,101)
            self.assertEqual(free.call_count,2)
    def test_marker_registration_failure(self):
        with patch.object(guard.U,"RegisterClipboardFormatW",return_value=0),patch.object(guard.U,"EmptyClipboard") as empty:
            self.assertFalse(guard.protected_copy(1,"test"));empty.assert_not_called()
    def test_invalid_text(self):
        with patch.object(guard.U,"RegisterClipboardFormatW") as reg:
            self.assertFalse(guard.protected_copy(1,"bad\0text"));reg.assert_not_called()
if __name__=="__main__":unittest.main()

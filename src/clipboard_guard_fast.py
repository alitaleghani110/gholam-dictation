"""Protected clipboard write with an exact sequence check for a single paste."""
import ctypes as C,time
from ctypes import wintypes as W
from clipboard_guard import U,K,_block,CF_UNICODETEXT,EXCLUSION
U.GetClipboardSequenceNumber.argtypes=[]
U.GetClipboardSequenceNumber.restype=W.DWORD
def protected_copy_seq(hwnd,value):
    if not hwnd or not isinstance(value,str) or not value or "\0" in value:return None
    try:data=(value+"\0").encode("utf-16-le")
    except UnicodeError:return None
    flag=U.RegisterClipboardFormatW(EXCLUSION)
    if not flag:return None
    marker=text=None;opened=False;seq=None
    try:
        marker=_block(b"\x01");text=_block(data)
        for _ in range(6):
            if U.OpenClipboard(hwnd):opened=True;break
            time.sleep(.015)
        if not opened or not U.EmptyClipboard():return None
        if not U.SetClipboardData(flag,marker):return None
        marker=None
        if not U.SetClipboardData(CF_UNICODETEXT,text):return None
        text=None
        if U.IsClipboardFormatAvailable(flag) and U.IsClipboardFormatAvailable(CF_UNICODETEXT):
            seq=int(U.GetClipboardSequenceNumber())
    except OSError:return None
    finally:
        if marker:K.GlobalFree(marker)
        if text:K.GlobalFree(text)
        if opened:U.CloseClipboard()
    return seq if seq and int(U.GetClipboardSequenceNumber())==seq else None

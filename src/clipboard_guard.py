"""Windows clipboard copies excluded from history and cloud sync when supported."""
import ctypes as C
from ctypes import wintypes as W
import time
U=C.WinDLL("user32",use_last_error=True)
K=C.WinDLL("kernel32",use_last_error=True)
U.RegisterClipboardFormatW.argtypes=[W.LPCWSTR]; U.RegisterClipboardFormatW.restype=W.UINT
U.OpenClipboard.argtypes=[W.HWND]; U.OpenClipboard.restype=W.BOOL
U.EmptyClipboard.restype=W.BOOL; U.CloseClipboard.restype=W.BOOL
U.SetClipboardData.argtypes=[W.UINT,W.HANDLE]; U.SetClipboardData.restype=W.HANDLE
U.IsClipboardFormatAvailable.argtypes=[W.UINT]; U.IsClipboardFormatAvailable.restype=W.BOOL
K.GlobalAlloc.argtypes=[W.UINT,C.c_size_t]; K.GlobalAlloc.restype=W.HANDLE
K.GlobalLock.argtypes=[W.HANDLE]; K.GlobalLock.restype=C.c_void_p
K.GlobalUnlock.argtypes=[W.HANDLE]; K.GlobalUnlock.restype=W.BOOL
K.GlobalFree.argtypes=[W.HANDLE]; K.GlobalFree.restype=W.HANDLE
CF_UNICODETEXT=13
EXCLUSION="ExcludeClipboardContentFromMonitorProcessing"

def _block(data):
    handle=K.GlobalAlloc(0x0002,len(data))
    if not handle: raise OSError("Unable to allocate clipboard memory")
    p=K.GlobalLock(handle)
    if not p:
        K.GlobalFree(handle);raise OSError("Unable to lock clipboard memory")
    try: C.memmove(p,data,len(data))
    finally: K.GlobalUnlock(handle)
    return handle

def protected_copy(hwnd,value):
    """Write the exclusion marker before any text; fail closed if unavailable."""
    if not hwnd or not isinstance(value,str) or not value or "\0" in value: return False
    try: data=(value+"\0").encode("utf-16-le")
    except UnicodeError: return False
    flag=U.RegisterClipboardFormatW(EXCLUSION)
    if not flag: return False
    marker=text=None;opened=False
    try:
        marker=_block(b"\x01")
        text=_block(data)
        for _ in range(6):
            if U.OpenClipboard(hwnd): opened=True;break
            time.sleep(.025)
        if not opened or not U.EmptyClipboard(): return False
        if not U.SetClipboardData(flag,marker): return False
        marker=None # Windows owns this handle now.
        if not U.SetClipboardData(CF_UNICODETEXT,text): return False
        text=None
        return bool(U.IsClipboardFormatAvailable(flag) and U.IsClipboardFormatAvailable(CF_UNICODETEXT))
    except OSError:
        return False
    finally:
        if marker:K.GlobalFree(marker)
        if text:K.GlobalFree(text)
        if opened: U.CloseClipboard()

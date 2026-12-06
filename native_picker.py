"""Windows 原生「选择文件夹」对话框。进程内调用 shell32，不启外部进程。"""

from __future__ import annotations

import ctypes
import os
import sys
import threading

_IS_WIN = sys.platform.startswith("win")

_COINIT_APARTMENTTHREADED = 0x2
_CLSCTX_INPROC_SERVER = 0x1
_S_OK = 0
_S_FALSE = 1
_FOS_PICKFOLDERS = 0x00000020
_FOS_FORCEFILESYSTEM = 0x00000040
_FOS_PATHMUSTEXIST = 0x00000800
_SIGDN_FILESYSPATH = 0x80058000
_BIF_RETURNONLYFSDIRS = 0x00000001
_BIF_EDITBOX = 0x00000010
_BIF_NEWDIALOGSTYLE = 0x00000040
_ASFW_ANY = 0xFFFFFFFF


class _GUID(ctypes.Structure):
    _fields_ = (
        ("Data1", ctypes.c_ulong),
        ("Data2", ctypes.c_ushort),
        ("Data3", ctypes.c_ushort),
        ("Data4", ctypes.c_ubyte * 8),
    )


def _guid(d1, d2, d3, rest):
    return _GUID(d1, d2, d3, (ctypes.c_ubyte * 8)(*rest))


# {DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}
_CLSID_FILE_OPEN_DIALOG = _guid(
    0xDC1C5A9C, 0xE88A, 0x4DDE, (0xA5, 0xA1, 0x60, 0xF8, 0x2A, 0x20, 0xAE, 0xF7)
)
# {D57C7288-D4AD-4768-BE02-9D969532D960}
_IID_IFILE_OPEN_DIALOG = _guid(
    0xD57C7288, 0xD4AD, 0x4768, (0xBE, 0x02, 0x9D, 0x96, 0x95, 0x32, 0xD9, 0x60)
)
# {43826D1E-E718-42EE-BC55-A1E261C37BFE}
_IID_ISHELL_ITEM = _guid(
    0x43826D1E, 0xE718, 0x42EE, (0xBC, 0x55, 0xA1, 0xE2, 0x61, 0xC3, 0x7B, 0xFE)
)


def _vfn(ptr, index, *argtypes):
    vtbl = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
    proto = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)
    return proto(vtbl[index])


def _release(ptr):
    try:
        _vfn(ptr, 2)(ptr)
    except Exception:
        pass


def _foreground_hwnd():
    try:
        return int(ctypes.windll.user32.GetForegroundWindow() or 0)
    except Exception:
        return 0


def _attach_thread_input():
    """挂到前台线程的输入队列，否则对话框往往只在任务栏闪一下。"""
    try:
        user32 = ctypes.windll.user32
        kernel32 = ctypes.windll.kernel32
        fg = _foreground_hwnd()
        if not fg:
            return None
        fg_thread = int(user32.GetWindowThreadProcessId(fg, None) or 0)
        cur_thread = int(kernel32.GetCurrentThreadId() or 0)
        if not fg_thread or not cur_thread or fg_thread == cur_thread:
            return None
        if user32.AttachThreadInput(fg_thread, cur_thread, True):
            return (fg_thread, cur_thread)
    except Exception:
        pass
    return None


def _detach_thread_input(token):
    if not token:
        return
    try:
        ctypes.windll.user32.AttachThreadInput(token[0], token[1], False)
    except Exception:
        pass


def _allow_foreground():
    try:
        ctypes.windll.user32.AllowSetForegroundWindow(_ASFW_ANY)
    except Exception:
        pass


def _pick_modern(title, initial_dir):
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32

    init = ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    need_uninit = init in (_S_OK, _S_FALSE)
    ptr = ctypes.c_void_p()
    owner = _foreground_hwnd()
    attached = _attach_thread_input()
    _allow_foreground()
    try:
        hr = ole32.CoCreateInstance(
            ctypes.byref(_CLSID_FILE_OPEN_DIALOG),
            None,
            _CLSCTX_INPROC_SERVER,
            ctypes.byref(_IID_IFILE_OPEN_DIALOG),
            ctypes.byref(ptr),
        )
        if hr != _S_OK or not ptr.value:
            raise OSError("CoCreateInstance(FileOpenDialog) 失败 0x%08X" % (hr & 0xFFFFFFFF))

        opts = ctypes.c_uint(0)
        _vfn(ptr, 10, ctypes.POINTER(ctypes.c_uint))(ptr, ctypes.byref(opts))
        _vfn(ptr, 9, ctypes.c_uint)(
            ptr, opts.value | _FOS_PICKFOLDERS | _FOS_FORCEFILESYSTEM | _FOS_PATHMUSTEXIST
        )

        if title:
            _vfn(ptr, 17, ctypes.c_wchar_p)(ptr, str(title))

        if initial_dir and os.path.isdir(initial_dir):
            item = ctypes.c_void_p()
            hr2 = shell32.SHCreateItemFromParsingName(
                ctypes.c_wchar_p(os.path.abspath(initial_dir)),
                None,
                ctypes.byref(_IID_ISHELL_ITEM),
                ctypes.byref(item),
            )
            if hr2 == _S_OK and item.value:
                try:
                    _vfn(ptr, 12, ctypes.c_void_p)(ptr, item)
                finally:
                    _release(item)

        # Show 必须带 owner，否则窗口没有属主，只会在任务栏闪一下。
        if _vfn(ptr, 3, ctypes.c_void_p)(ptr, ctypes.c_void_p(owner)) != _S_OK:
            return ""

        result = ctypes.c_void_p()
        hr = _vfn(ptr, 20, ctypes.POINTER(ctypes.c_void_p))(ptr, ctypes.byref(result))
        if hr != _S_OK or not result.value:
            return ""
        try:
            buf = ctypes.c_wchar_p()
            hr = _vfn(result, 5, ctypes.c_uint, ctypes.POINTER(ctypes.c_wchar_p))(
                result, _SIGDN_FILESYSPATH, ctypes.byref(buf)
            )
            if hr != _S_OK or not buf.value:
                return ""
            path = str(buf.value)
            try:
                ole32.CoTaskMemFree(ctypes.cast(buf, ctypes.c_void_p))
            except Exception:
                pass
            return path
        finally:
            _release(result)
    finally:
        _detach_thread_input(attached)
        _release(ptr)
        if need_uninit:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


class _BROWSEINFOW(ctypes.Structure):
    _fields_ = (
        ("hwndOwner", ctypes.c_void_p),
        ("pidlRoot", ctypes.c_void_p),
        ("pszDisplayName", ctypes.c_wchar_p),
        ("lpszTitle", ctypes.c_wchar_p),
        ("ulFlags", ctypes.c_uint),
        ("lpfn", ctypes.c_void_p),
        ("lParam", ctypes.c_void_p),
        ("iImage", ctypes.c_int),
    )


def _pick_legacy(title, initial_dir):
    ole32 = ctypes.windll.ole32
    shell32 = ctypes.windll.shell32
    del initial_dir

    init = ole32.CoInitializeEx(None, _COINIT_APARTMENTTHREADED)
    need_uninit = init in (_S_OK, _S_FALSE)
    owner = _foreground_hwnd()
    attached = _attach_thread_input()
    _allow_foreground()
    try:
        shell32.SHBrowseForFolderW.restype = ctypes.c_void_p
        shell32.SHGetPathFromIDListW.argtypes = (ctypes.c_void_p, ctypes.c_wchar_p)
        shell32.SHGetPathFromIDListW.restype = ctypes.c_int

        shown = ctypes.create_unicode_buffer(260)
        info = _BROWSEINFOW(
            ctypes.c_void_p(owner),
            None,
            shown,
            str(title or "选择文件夹"),
            _BIF_RETURNONLYFSDIRS | _BIF_EDITBOX | _BIF_NEWDIALOGSTYLE,
            None,
            None,
            0,
        )
        pidl = shell32.SHBrowseForFolderW(ctypes.byref(info))
        if not pidl:
            return ""
        try:
            out = ctypes.create_unicode_buffer(1024)
            if not shell32.SHGetPathFromIDListW(ctypes.c_void_p(pidl), out):
                return ""
            return str(out.value or "")
        finally:
            try:
                ole32.CoTaskMemFree(ctypes.c_void_p(pidl))
            except Exception:
                pass
    finally:
        _detach_thread_input(attached)
        if need_uninit:
            try:
                ole32.CoUninitialize()
            except Exception:
                pass


def available():
    """当前平台是否支持原生文件夹对话框。"""
    return bool(_IS_WIN)


_busy_lock = threading.Lock()


def pick_folder(title="选择文件夹", initial_dir=""):
    """打开原生选择文件夹窗口。取消或已有窗口在开时返回空字符串。"""
    if not _IS_WIN:
        raise RuntimeError("not_supported")
    if not _busy_lock.acquire(blocking=False):
        return ""
    try:
        try:
            return _pick_modern(title, initial_dir)
        except Exception as exc:
            print(f"[TextFileSave] 现代文件夹对话框不可用（{exc}），改用经典对话框。")
            return _pick_legacy(title, initial_dir)
    finally:
        _busy_lock.release()


async def pick_folder_async(title="选择文件夹", initial_dir=""):
    """在独立 STA 线程里打开对话框，不阻塞 ComfyUI 的事件循环。"""
    import asyncio

    loop = asyncio.get_running_loop()
    fut = loop.create_future()

    def _finish(value, err):
        try:
            if fut.done():
                return
            if err is not None:
                fut.set_exception(err)
            else:
                fut.set_result(value)
        except Exception:
            pass

    def _worker():
        try:
            res = pick_folder(title, initial_dir)
        except BaseException as exc:
            loop.call_soon_threadsafe(_finish, None, exc)
        else:
            loop.call_soon_threadsafe(_finish, res, None)

    threading.Thread(target=_worker, name="text-file-save-folder-picker", daemon=True).start()
    return await fut

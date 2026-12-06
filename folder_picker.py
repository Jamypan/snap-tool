"""V52.4：Windows 原生「选择文件夹」对话框（IFileOpenDialog + FOS_PICKFOLDERS）。

为什么不用 QFileDialog：
    Qt 的目录模式（ShowDirsOnly）在部分平台插件 / 打包环境下会退回 Qt 自绘
    对话框，也就是「Look in:」+「Directory:」+「Choose」那套 Win9x 样式；
    旧 API SHBrowseForFolder 同样是老样式。两者都不是 Windows 10/11 的资源
    管理器风格。

这里直接调 COM 的 IFileOpenDialog 并设置 FOS_PICKFOLDERS，拿到的是系统现代
「选择文件夹」窗口：面包屑地址栏、左侧导航窗格、新建文件夹、搜索框，跟随系统
深色模式。

实现只用 ctypes 手写 vtable 调用，不引入 comtypes / pywin32，打包无额外依赖。
主线程若被第三方库占成 MTA 公寓，会自动改到临时 STA 线程里弹窗，避免死锁。

V53.4：同一套 COM 逻辑扩出 pick_file()，给「导入 license.dat」选文件用——
Qt 原生文件对话框在该打包环境里会卡住界面（与 V52.2 保存位置同类问题），
选文件也必须绕开。

V53.5：查清了「导入 license.dat 挂起」的真因，三处补强（实测数据见下）：
  1. 取消与失败分开——Show 返回 HRESULT_FROM_WIN32(ERROR_CANCELLED) 才是
     用户取消（返回 None）；其它错误一律抛 FolderPickerUnavailable，
     调用方据此决定要不要兜底，不会在用户取消后又弹第二个框。
  2. 临时 STA 线程分支不再 busy-wait 死等：有 Qt 事件循环时改用
     QEventLoop(ExcludeUserInputEvents) 抽事件。实测（probe6）主线程不抽
     事件时，工作线程里的对话框根本不会出现在窗口枚举里、Show 也不返回，
     看上去就是程序挂起；一旦主线程照常抽事件，对话框立刻出现并可正常关闭。
  3. MTA 分支不能把 Qt 窗口句柄跨线程当 owner 传给 IFileOpenDialog——实测
     一给 owner，Show 会立刻以失败返回（框都不弹）。所以那条分支固定
     owner=0，再用一个小线程把对话框提到最前，免得被本程序窗口挡住。
"""

from __future__ import annotations

import ctypes
import os
import threading
from ctypes import POINTER, byref, c_void_p, c_wchar_p
from ctypes import wintypes

__all__ = ["pick_folder", "pick_file", "pick_save_file", "available",
           "FolderPickerUnavailable"]


class FolderPickerUnavailable(RuntimeError):
    """当前环境拿不到原生文件夹对话框。"""


_IS_WIN = os.name == "nt"

# CLSID_FileOpenDialog / IID_IFileOpenDialog / IID_IShellItem
_CLSID_FILE_OPEN_DIALOG = "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
_IID_FILE_OPEN_DIALOG = "{D57C7288-D4AD-4768-BE02-9D969532D960}"
# VA54.3：保存对话框走 IFileSaveDialog，避免 QFileDialog 在该打包环境挂起
_CLSID_FILE_SAVE_DIALOG = "{C0B4E2F3-BA21-4773-8DBA-335EC946EB8B}"
_IID_FILE_SAVE_DIALOG = "{84BCCD23-5FDE-4CDB-AEA4-AF64B83D78AB}"
_IID_SHELL_ITEM = "{43826D1E-E718-42EE-BC55-A1E261C37BFE}"

FOS_PICKFOLDERS = 0x00000020
FOS_FORCEFILESYSTEM = 0x00000040
FOS_NOCHANGEDIR = 0x00000008
FOS_PATHMUSTEXIST = 0x00000800
FOS_FILEMUSTEXIST = 0x00001000
FOS_OVERWRITEPROMPT = 0x00000002

SIGDN_FILESYSPATH = 0x80058000

RPC_E_CHANGED_MODE = 0x80010106
COINIT_APARTMENTTHREADED = 0x2
CLSCTX_INPROC_SERVER = 0x1
HRESULT_CANCELLED = 0x800704C7      # HRESULT_FROM_WIN32(ERROR_CANCELLED)


class GUID(ctypes.Structure):
    _fields_ = [
        ("Data1", wintypes.DWORD),
        ("Data2", wintypes.WORD),
        ("Data3", wintypes.WORD),
        ("Data4", ctypes.c_ubyte * 8),
    ]


class COMDLG_FILTERSPEC(ctypes.Structure):
    """IFileDialog::SetFileTypes 用的「类型名 + 通配符」结构。"""

    _fields_ = [
        ("pszName", c_wchar_p),
        ("pszSpec", c_wchar_p),
    ]


if _IS_WIN:  # pragma: no cover - 平台相关
    _ole32 = ctypes.windll.ole32
    _shell32 = ctypes.windll.shell32

    _ole32.CLSIDFromString.argtypes = [c_wchar_p, POINTER(GUID)]
    _ole32.CLSIDFromString.restype = ctypes.c_long
    _ole32.CoCreateInstance.argtypes = [
        POINTER(GUID), c_void_p, wintypes.DWORD, POINTER(GUID), POINTER(c_void_p)
    ]
    _ole32.CoCreateInstance.restype = ctypes.c_long
    _ole32.CoInitializeEx.argtypes = [c_void_p, wintypes.DWORD]
    _ole32.CoInitializeEx.restype = ctypes.c_long
    _ole32.CoTaskMemFree.argtypes = [c_void_p]
    _ole32.CoTaskMemFree.restype = None
    _shell32.SHCreateItemFromParsingName.argtypes = [
        c_wchar_p, c_void_p, POINTER(GUID), POINTER(c_void_p)
    ]
    _shell32.SHCreateItemFromParsingName.restype = ctypes.c_long


def _guid(text: str) -> GUID:
    value = GUID()
    if _ole32.CLSIDFromString(c_wchar_p(text), byref(value)) != 0:
        raise FolderPickerUnavailable(f"GUID 解析失败：{text}")
    return value


def _call(ptr: c_void_p, index: int, restype, *argtypes):
    """按 vtable 下标取方法并封装成可调用的 ctypes 函数。"""
    table = ctypes.cast(ptr, POINTER(POINTER(c_void_p)))[0]
    proto = ctypes.WINFUNCTYPE(restype, c_void_p, *argtypes)
    return proto(table[index])


def _release(ptr: c_void_p) -> None:
    if not ptr:
        return
    try:
        _call(ptr, 2, ctypes.c_ulong)(ptr)      # IUnknown::Release
    except Exception:                            # noqa: BLE001
        pass


def _shell_item(path: str) -> c_void_p | None:
    """把文件系统路径转成 IShellItem，失败返回 None。"""
    iid = _guid(_IID_SHELL_ITEM)
    item = c_void_p()
    hr = _shell32.SHCreateItemFromParsingName(
        c_wchar_p(path), None, byref(iid), byref(item))
    if hr != 0 or not item:
        return None
    return item


def _pick_blocking(title: str, initial: str | None, owner: int,
                   folder: bool = True,
                   filters: list[tuple[str, str]] | None = None,
                   saving: bool = False) -> str | None:
    """在当前（STA）线程弹出原生选择窗口，取消返回 None。

    folder=True 选文件夹（FOS_PICKFOLDERS）；False 选文件（FOS_FILEMUSTEXIST）；
    saving=True 用 IFileSaveDialog 另存为（文件可不存在，默认文件名取 initial）。
    filters 为 [(类型名, 通配符), ...]，仅选文件 / 保存时有效。
    """
    clsid = _guid(_CLSID_FILE_SAVE_DIALOG if saving else _CLSID_FILE_OPEN_DIALOG)
    iid = _guid(_IID_FILE_SAVE_DIALOG if saving else _IID_FILE_OPEN_DIALOG)
    dialog = c_void_p()
    hr = _ole32.CoCreateInstance(
        byref(clsid), None, CLSCTX_INPROC_SERVER, byref(iid), byref(dialog))
    if hr != 0 or not dialog:
        raise FolderPickerUnavailable(
            f"CoCreateInstance 失败：0x{hr & 0xFFFFFFFF:08X}")

    try:
        # 保存对话框不能用 PATHMUSTEXIST / FILEMUSTEXIST（文件还不存在）
        if saving:
            wanted = FOS_FORCEFILESYSTEM | FOS_NOCHANGEDIR | FOS_OVERWRITEPROMPT
        else:
            wanted = FOS_FORCEFILESYSTEM | FOS_PATHMUSTEXIST | FOS_NOCHANGEDIR
            wanted |= FOS_PICKFOLDERS if folder else FOS_FILEMUSTEXIST
        options = wintypes.DWORD(0)
        get_options = _call(dialog, 10, ctypes.c_long, POINTER(wintypes.DWORD))
        if get_options(dialog, byref(options)) == 0:
            set_options = _call(dialog, 9, ctypes.c_long, wintypes.DWORD)
            set_options(dialog, options.value | wanted)
        else:
            set_options = _call(dialog, 9, ctypes.c_long, wintypes.DWORD)
            set_options(dialog, wanted)

        if title:
            _call(dialog, 17, ctypes.c_long, c_wchar_p)(dialog, title)

        # 文件类型下拉：license.dat (*.dat) / 所有文件
        if not folder and filters:
            specs = (COMDLG_FILTERSPEC * len(filters))(*[
                COMDLG_FILTERSPEC(c_wchar_p(name), c_wchar_p(spec))
                for name, spec in filters
            ])
            _call(dialog, 4, ctypes.c_long, wintypes.UINT,
                  POINTER(COMDLG_FILTERSPEC))(dialog, len(filters), specs)
            _call(dialog, 5, ctypes.c_long, wintypes.UINT)(dialog, 1)

        if initial:
            base = initial if os.path.isdir(initial) else os.path.dirname(initial)
            if base and os.path.isdir(base):
                item = _shell_item(base)
                if item:
                    try:
                        _call(dialog, 12, ctypes.c_long, c_void_p)(dialog, item)
                    finally:
                        _release(item)
            # 保存模式：把 initial 的文件名部分设为默认文件名
            if saving and not os.path.isdir(initial):
                leaf = os.path.basename(initial)
                if leaf:
                    _call(dialog, 15, ctypes.c_long, c_wchar_p)(dialog, leaf)

        hwnd = wintypes.HWND(int(owner or 0))
        hr = _call(dialog, 3, ctypes.c_long, wintypes.HWND)(dialog, hwnd) & 0xFFFFFFFF
        if hr == HRESULT_CANCELLED:      # 用户点了取消 / 关掉窗口
            return None
        if hr != 0:
            raise FolderPickerUnavailable(
                f"文件对话框打开失败：0x{hr:08X}")

        result = c_void_p()
        get_result = _call(dialog, 20, ctypes.c_long, POINTER(c_void_p))
        if get_result(dialog, byref(result)) != 0 or not result:
            raise FolderPickerUnavailable("取不到选中的路径")
        try:
            name = c_wchar_p()
            get_name = _call(result, 5, ctypes.c_long, wintypes.DWORD,
                             POINTER(c_wchar_p))
            if get_name(result, SIGDN_FILESYSPATH, byref(name)) != 0:
                raise FolderPickerUnavailable("选中的路径不是本地文件")
            path = name.value or ""
            try:
                _ole32.CoTaskMemFree(ctypes.cast(name, c_void_p))
            except Exception:            # noqa: BLE001
                pass
            return path or None
        finally:
            _release(result)
    finally:
        _release(dialog)


def _wait_done(done: threading.Event) -> None:
    """等 STA 线程把对话框关掉；有 Qt 事件循环时抽事件，别让界面假死。

    busy-wait 会占住 GUI 线程、不处理任何消息，5 秒后 Windows 就给窗口挂上
    「(未响应)」——这正是 V53.4 里「点导入就挂起」的观感。改用
    QEventLoop(ExcludeUserInputEvents)：重绘 / 定时器照走，用户输入被挡住，
    不会重复点出第二个框，原生对话框（另一个线程）照样收得到点击。
    """
    try:
        from PySide6.QtCore import (
            QCoreApplication, QEventLoop, QThread, QTimer,
        )
    except Exception:                        # noqa: BLE001 —— 无 Qt 时退回死等
        QCoreApplication = None              # type: ignore[assignment]
    app = QCoreApplication.instance() if QCoreApplication is not None else None
    # 只有在 Qt 主线程里才敢抽事件；别的线程没有事件循环，照旧等着
    if app is None or app.thread() is not QThread.currentThread():
        while not done.wait(0.05):
            pass
        return

    loop = QEventLoop()
    timer = QTimer()
    timer.setInterval(40)

    def _poll() -> None:
        if done.is_set():
            loop.quit()

    timer.timeout.connect(_poll)
    timer.start()
    try:
        loop.exec(QEventLoop.ExcludeUserInputEvents)
    finally:
        timer.stop()


def _own_dialog_hwnd() -> int:
    """找本进程里正在显示的原生对话框窗口（Class #32770）。"""
    user32 = ctypes.windll.user32
    pid = os.getpid()
    found: list[int] = []
    proc_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    def _cb(hwnd: int, _lparam: int) -> bool:
        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        owner_pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(hwnd, byref(owner_pid))
        if (cls.value == "#32770" and owner_pid.value == pid
                and user32.IsWindowVisible(hwnd)):
            found.append(hwnd)
        return True

    user32.EnumWindows(proc_type(_cb), 0)
    return found[0] if found else 0


def _bring_to_front(timeout: float = 5.0) -> None:
    """MTA 兜底路径下，原生框没有 owner，主动提到最前免得被本程序窗口挡住。"""
    import time

    user32 = ctypes.windll.user32
    deadline = time.time() + timeout
    while time.time() < deadline:
        hwnd = _own_dialog_hwnd()
        if hwnd:
            user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0002 | 0x0001)  # TOPMOST
            user32.SetForegroundWindow(hwnd)
            return
        time.sleep(0.05)


def _run(title: str, initial: str | None, owner: int, folder: bool,
         filters: list[tuple[str, str]] | None,
         saving: bool = False) -> str | None:
    """统一处理 COM 套间：主线程 STA 就地弹窗，MTA 则换临时 STA 线程。"""
    if not _IS_WIN:
        raise FolderPickerUnavailable("仅支持 Windows")

    hr = _ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED) & 0xFFFFFFFF
    if hr in (0, 1):                     # S_OK / S_FALSE：当前线程是 STA
        return _pick_blocking(title, initial, owner, folder, filters, saving)
    if hr != RPC_E_CHANGED_MODE:
        raise FolderPickerUnavailable(f"CoInitializeEx 失败：0x{hr:08X}")

    # 主线程是 MTA（SnapTool 的现实情况：soundcard 在 import 时就把 GUI 线程
    # 定成了 MTA，而套间类型一旦确定无法再改）。原生 Shell 对话框只能在干净
    # 的 STA 线程里弹，且：
    #   · owner 必须传 0（跨线程 owner 会让 Show 立刻失败、框都不弹）；
    #   · 主线程必须继续抽事件（否则对话框不出现、Show 也不返回）；
    #   · 弹出来之后再把它提到最前，否则可能落在程序窗口后面。
    box: dict[str, object] = {}
    done = threading.Event()

    def _worker() -> None:
        try:
            code = _ole32.OleInitialize(None) & 0xFFFFFFFF
            if code not in (0, 1):
                raise FolderPickerUnavailable(
                    f"STA 线程初始化失败：0x{code:08X}")
            box["path"] = _pick_blocking(title, initial, 0, folder, filters,
                                         saving)
        except Exception as exc:         # noqa: BLE001
            box["error"] = exc
        finally:
            done.set()

    threading.Thread(target=_worker, daemon=True,
                     name="snaptool-file-picker").start()
    threading.Thread(target=_bring_to_front, daemon=True,
                     name="snaptool-file-picker-front").start()
    _wait_done(done)
    if "error" in box:
        raise box["error"]               # type: ignore[misc]
    return box.get("path")               # type: ignore[return-value]


def available() -> bool:
    """检测当前环境能否创建原生 IFileOpenDialog（只创建不弹窗）。"""
    if not _IS_WIN:
        return False
    try:
        hr = _ole32.CoInitializeEx(None, COINIT_APARTMENTTHREADED) & 0xFFFFFFFF
        if hr not in (0, 1, RPC_E_CHANGED_MODE):
            return False
        clsid = _guid(_CLSID_FILE_OPEN_DIALOG)
        iid = _guid(_IID_FILE_OPEN_DIALOG)
        dialog = c_void_p()
        rc = _ole32.CoCreateInstance(
            byref(clsid), None, CLSCTX_INPROC_SERVER, byref(iid), byref(dialog))
        if rc != 0 or not dialog:
            return False
        _release(dialog)
        return True
    except Exception:                    # noqa: BLE001
        return False


def pick_folder(title: str, initial: str | None = None, owner: int = 0) -> str | None:
    """弹出 Windows 原生「选择文件夹」窗口。

    :param title: 窗口标题。
    :param initial: 初始目录，不存在则忽略。
    :param owner: 归属窗口句柄，0 表示无归属（主窗口隐藏时用）。
    :returns: 选中的绝对路径；用户取消返回 None。
    :raises FolderPickerUnavailable: 当前线程 / 环境用不了原生对话框。
    """
    return _run(title, initial, owner, folder=True, filters=None)


def pick_file(title: str, initial: str | None = None, owner: int = 0,
              filters: list[tuple[str, str]] | None = None) -> str | None:
    """弹出 Windows 原生「打开文件」窗口（V53.4）。

    :param title: 窗口标题。
    :param initial: 初始目录或文件名，不存在则忽略。
    :param owner: 归属窗口句柄，0 表示无归属。
    :param filters: [(类型名, 通配符), ...]，例如 [("license.dat", "*.dat")]。
    :returns: 选中的绝对路径；用户取消返回 None。
    :raises FolderPickerUnavailable: 当前线程 / 环境用不了原生对话框。
    """
    return _run(title, initial, owner, folder=False, filters=filters)


def pick_save_file(title: str, initial: str | None = None, owner: int = 0,
                   filters: list[tuple[str, str]] | None = None) -> str | None:
    """弹出 Windows 原生「另存为」窗口（VA54.3）。

    用 IFileSaveDialog 替代 QFileDialog.getSaveFileName——后者在该打包环境
    里会卡住界面（与导入 license.dat 同源问题）。复用与 pick_file 相同的
    COM 套间 / STA 线程 / 事件循环机制，只是换保存对话框的 CLSID/IID，
    且不要求目标文件已存在。

    :param title: 窗口标题。
    :param initial: 默认完整路径（目录 + 文件名），不存在也不会报错。
    :param owner: 归属窗口句柄，0 表示无归属。
    :param filters: [(类型名, 通配符), ...]，例如 [("PNG 图片", "*.png")]。
    :returns: 用户选中的保存路径；取消返回 None。
    :raises FolderPickerUnavailable: 当前环境用不了原生对话框。
    """
    return _run(title, initial, owner, folder=False, filters=filters,
                saving=True)

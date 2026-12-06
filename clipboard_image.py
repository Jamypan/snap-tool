# -*- coding: utf-8 -*-
"""剪贴板写图（V52.6）。

旧实现直接调用 QClipboard.setImage()，并用 except: pass 把失败吞掉：
一旦剪贴板被别的程序短暂占用、或 Qt 的图片写入没成功，系统剪贴板里
留下的还是用户之前复制的文本，界面却提示「已复制到剪贴板」，粘贴出来
自然还是文字。

本模块的做法：
1. 优先用 Win32 原生 API：OpenClipboard → EmptyClipboard → SetClipboardData
   (CF_DIB)。EmptyClipboard 会明确清掉旧文本，CF_DIB 是 Windows 上通用
   的位图格式，Word / 微信 / 浏览器 / 画图都能识别。
2. 写完后用 GetClipboardData(CF_DIB) 校验，确认系统里真的有图。
3. 失败重试；仍失败才回退 Qt setImage，并如实返回成功与否。
"""
from __future__ import annotations

import ctypes
import sys
import time
from ctypes import wintypes

from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

CF_DIB = 8
CF_DIBV5 = 17                  # 带 alpha 掩码的 DIB，粘贴到 PS / 微信等保留透明
CF_TEXT = 1
CF_UNICODETEXT = 13
GMEM_MOVEABLE = 0x0002
BI_RGB = 0
BI_BITFIELDS = 3
LCS_WINDOWS_COLOR_SPACE = 0x57696E20   # 'Win '
LCS_GM_IMAGES = 4


def _setup_win32():
    """为 Win32 API 声明正确的参数与返回类型。

    V52.6 首次发布时遗漏了这一步：ctypes 默认把函数返回值当作 32 位 int，
    在 64 位 Python 里 HGLOBAL/HANDLE 这类指针会被截断，GlobalLock 拿到错误
    地址、SetClipboardData 失败，原生写图形同虚设，剪贴板里仍是旧文本。
    这里显式把返回句柄的函数声明为 c_void_p，保证 64 位地址完整。
    """
    if sys.platform != "win32":
        return None, None
    u32 = ctypes.windll.user32
    k32 = ctypes.windll.kernel32
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    u32.OpenClipboard.restype = wintypes.BOOL
    u32.CloseClipboard.argtypes = []
    u32.CloseClipboard.restype = wintypes.BOOL
    u32.EmptyClipboard.argtypes = []
    u32.EmptyClipboard.restype = wintypes.BOOL
    u32.SetClipboardData.argtypes = [wintypes.UINT, ctypes.c_void_p]
    u32.SetClipboardData.restype = ctypes.c_void_p
    u32.GetClipboardData.argtypes = [wintypes.UINT]
    u32.GetClipboardData.restype = ctypes.c_void_p
    u32.EnumClipboardFormats.argtypes = [wintypes.UINT]
    u32.EnumClipboardFormats.restype = wintypes.UINT
    u32.RegisterClipboardFormatW.argtypes = [wintypes.LPCWSTR]
    u32.RegisterClipboardFormatW.restype = wintypes.UINT
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalAlloc.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [ctypes.c_void_p]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalUnlock.argtypes = [ctypes.c_void_p]
    k32.GlobalUnlock.restype = wintypes.BOOL
    k32.GlobalFree.argtypes = [ctypes.c_void_p]
    k32.GlobalFree.restype = ctypes.c_void_p
    return u32, k32


_user32, _kernel32 = _setup_win32()


class _BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class _CIEXYZ(ctypes.Structure):
    _fields_ = [
        ("ciexyzX", wintypes.DWORD),
        ("ciexyzY", wintypes.DWORD),
        ("ciexyzZ", wintypes.DWORD),
    ]


class _CIEXYZTRIPLE(ctypes.Structure):
    _fields_ = [
        ("ciexyzRed", _CIEXYZ),
        ("ciexyzGreen", _CIEXYZ),
        ("ciexyzBlue", _CIEXYZ),
    ]


class _BITMAPV5HEADER(ctypes.Structure):
    """BITMAPV5HEADER：比 BITMAPINFOHEADER 多出四个通道掩码。

    VA54.3 修正：抠图结果粘到别的软件透明变黑，根因是旧代码只写
    CF_DIB + BI_RGB——这个格式没有 alpha 掩码，粘贴目标把 32 位 DIB
    的第 4 个字节当“未使用”，透明像素就显示成黑色。CF_DIBV5 用
    BI_BITFIELDS + bV5AlphaMask=0xFF000000 明确告诉对方第四通道是 alpha。
    """
    _fields_ = _BITMAPINFOHEADER._fields_ + [
        ("bV5RedMask", wintypes.DWORD),
        ("bV5GreenMask", wintypes.DWORD),
        ("bV5BlueMask", wintypes.DWORD),
        ("bV5AlphaMask", wintypes.DWORD),
        ("bV5CSType", wintypes.DWORD),
        ("bV5Endpoints", _CIEXYZTRIPLE),
        ("bV5GammaRed", wintypes.DWORD),
        ("bV5GammaGreen", wintypes.DWORD),
        ("bV5GammaBlue", wintypes.DWORD),
        ("bV5Intent", wintypes.DWORD),
        ("bV5ProfileData", wintypes.DWORD),
        ("bV5ProfileSize", wintypes.DWORD),
        ("bV5Reserved", wintypes.DWORD),
    ]


def _dib_from_qimage(img: QImage) -> bytes | None:
    """QImage → 32 位自下而上 DIB 字节串（含 BITMAPINFOHEADER）。"""
    try:
        src = (
            img
            if img.format() == QImage.Format_ARGB32
            else img.convertToFormat(QImage.Format_ARGB32)
        )
        w, h = src.width(), src.height()
        if w <= 0 or h <= 0:
            return None
        bpl = src.bytesPerLine()
        raw = bytes(src.constBits())
        if len(raw) < bpl * h:
            return None
        # DIB 的正高度表示自下而上，所以按行倒序写入
        pixels = b"".join(raw[y * bpl:(y + 1) * bpl] for y in range(h - 1, -1, -1))
        header = _BITMAPINFOHEADER(
            ctypes.sizeof(_BITMAPINFOHEADER), w, h, 1, 32, BI_RGB,
            len(pixels), 0, 0, 0, 0,
        )
        return bytes(header) + pixels
    except Exception:  # noqa: BLE001
        return None


def _dibv5_from_qimage(img: QImage) -> bytes | None:
    """QImage → 带 alpha 掩码的 CF_DIBV5 字节串（VA54.3）。

    用 BITMAPV5HEADER + BI_BITFIELDS，四个掩码分别给 R/G/B/A。QImage 的
    Format_ARGB32 底层字节序在小端机器上就是 B,G,R,A，与掩码一致，
    直接倒序逐行拷贝即可；alpha 字节原样保留，透明区不会被涂黑。
    """
    try:
        src = (img if img.format() == QImage.Format_ARGB32
               else img.convertToFormat(QImage.Format_ARGB32))
        w, h = src.width(), src.height()
        if w <= 0 or h <= 0:
            return None
        bpl = src.bytesPerLine()
        raw = bytes(src.constBits())
        if len(raw) < bpl * h:
            return None
        pixels = b"".join(raw[y * bpl:(y + 1) * bpl] for y in range(h - 1, -1, -1))
        hdr = _BITMAPV5HEADER(
            ctypes.sizeof(_BITMAPV5HEADER), w, h, 1, 32, BI_BITFIELDS,
            len(pixels), 0, 0, 0, 0,
            0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000,
            LCS_WINDOWS_COLOR_SPACE, _CIEXYZTRIPLE(), 0, 0, 0,
            LCS_GM_IMAGES, 0, 0, 0,
        )
        return bytes(hdr) + pixels
    except Exception:  # noqa: BLE001
        return None


def _png_from_qimage(img: QImage) -> bytes | None:
    """QImage → PNG 字节串：部分软件（Office / 浏览器）优先读 PNG 剪贴板格式。"""
    try:
        from PySide6.QtCore import QBuffer, QByteArray, QIODevice
        ba = QByteArray()
        buf = QBuffer(ba)
        if not buf.open(QIODevice.WriteOnly):
            return None
        ok = img.save(buf, "PNG")
        buf.close()
        return bytes(ba) if ok and len(ba) else None
    except Exception:  # noqa: BLE001
        return None


def _open_clipboard(user32, tries: int = 8) -> bool:
    """剪贴板可能被别的程序短暂占用，短间隔重试。"""
    for _ in range(max(1, tries)):
        if user32.OpenClipboard(None):
            return True
        time.sleep(0.02)
    return False


def _set_clipboard_bytes(user32, kernel32, fmt: int, data: bytes) -> bool:
    """把一段字节写进已打开的剪贴板的某个格式；成功后句柄归系统。

    必须在 OpenClipboard / EmptyClipboard 之后、CloseClipboard 之前调用。
    """
    hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(data))
    if not hmem:
        return False
    ptr = kernel32.GlobalLock(hmem)
    if not ptr:
        kernel32.GlobalFree(hmem)
        return False
    try:
        ctypes.memmove(ptr, data, len(data))
    finally:
        kernel32.GlobalUnlock(hmem)
    if not user32.SetClipboardData(fmt, hmem):
        kernel32.GlobalFree(hmem)
        return False
    return True                      # 成功后不能 GlobalFree，内存归系统


def _native_put(dib: bytes, dibv5: bytes | None = None,
                png: bytes | None = None) -> bool:
    """清空剪贴板并写入位图；CF_DIBV5/PNG 有值时一并写入以保留透明。

    VA54.3：dib（CF_DIB）保留做兼容，dibv5 带 alpha 掩码、png 是真透明，
    三种格式同时提供，让不同粘贴目标各取所需。只要有一种写成功就算成功。
    """
    user32, kernel32 = _user32, _kernel32
    if user32 is None or kernel32 is None:
        return False
    if not _open_clipboard(user32):
        return False
    try:
        if not user32.EmptyClipboard():
            return False
        ok = False
        # 先写带 alpha 的格式，再写兼容格式；后者失败不影响透明格式
        if dibv5:
            ok = _set_clipboard_bytes(user32, kernel32, CF_DIBV5, dibv5) or ok
        if png:
            fmt = user32.RegisterClipboardFormatW("PNG")
            if fmt:
                ok = _set_clipboard_bytes(user32, kernel32, fmt, png) or ok
        if dib:
            ok = _set_clipboard_bytes(user32, kernel32, CF_DIB, dib) or ok
        return ok
    finally:
        user32.CloseClipboard()


def _native_has_image() -> bool:
    """校验系统剪贴板里确实有位图，而不是只剩旧文本。"""
    user32 = _user32
    if user32 is None:
        return False
    if not _open_clipboard(user32, tries=3):
        return False
    try:
        return bool(user32.GetClipboardData(CF_DIBV5)
                    or user32.GetClipboardData(CF_DIB))
    except Exception:  # noqa: BLE001
        return False
    finally:
        user32.CloseClipboard()


def _native_text_formats() -> list[int]:
    """列出剪贴板里的文本格式；正常写图后应为空。"""
    user32 = _user32
    if user32 is None or not _open_clipboard(user32, tries=3):
        return []
    found: list[int] = []
    try:
        fmt = 0
        while True:
            fmt = user32.EnumClipboardFormats(fmt)
            if not fmt:
                break
            if fmt in (CF_TEXT, CF_UNICODETEXT, 7):  # 7 = CF_OEMTEXT
                found.append(fmt)
    except Exception:  # noqa: BLE001
        pass
    finally:
        user32.CloseClipboard()
    return found


# ---------------------------------------------------------------- 写文本
# V53.2 修订：部分环境下 Qt 的 clipboard().setText() 写不进系统剪贴板
# （与 V52.6 图片写入是同类问题），复制机器码后粘贴仍是旧内容。
# 这里提供与 put_image 同一套路的 put_text：Win32 CF_UNICODETEXT 优先、
# 写完回读校验、失败重试，最后才回退 Qt，并把真实结果返回给调用方。


def _native_put_text(text: str) -> bool:
    """用 Win32 API 清空剪贴板并写入 CF_UNICODETEXT。"""
    user32, kernel32 = _user32, _kernel32
    if user32 is None or kernel32 is None:
        return False
    raw = text.encode("utf-16-le") + b"\x00\x00"
    if not _open_clipboard(user32):
        return False
    hmem = None
    try:
        if not user32.EmptyClipboard():
            return False
        hmem = kernel32.GlobalAlloc(GMEM_MOVEABLE, len(raw))
        if not hmem:
            return False
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            kernel32.GlobalFree(hmem)
            hmem = None
            return False
        try:
            ctypes.memmove(ptr, raw, len(raw))
        finally:
            kernel32.GlobalUnlock(hmem)
        if not user32.SetClipboardData(CF_UNICODETEXT, hmem):
            kernel32.GlobalFree(hmem)
            hmem = None
            return False
        hmem = None  # 成功后内存归系统所有
        return True
    finally:
        if hmem is not None:
            try:
                kernel32.GlobalFree(hmem)
            except Exception:  # noqa: BLE001
                pass
        user32.CloseClipboard()


def _native_get_text() -> str | None:
    """回读系统剪贴板里的 CF_UNICODETEXT；没有或读失败返回 None。"""
    user32, kernel32 = _user32, _kernel32
    if user32 is None or kernel32 is None:
        return None
    if not _open_clipboard(user32, tries=3):
        return None
    hmem = None
    try:
        hmem = user32.GetClipboardData(CF_UNICODETEXT)
        if not hmem:
            return None
        ptr = kernel32.GlobalLock(hmem)
        if not ptr:
            return None
        try:
            return ctypes.wstring_at(ptr)
        finally:
            kernel32.GlobalUnlock(hmem)
    except Exception:  # noqa: BLE001
        return None
    finally:
        user32.CloseClipboard()


def put_text(text: str) -> bool:
    """把文本写入系统剪贴板，写完回读校验；成功返回 True。

    顺序：Win32 CF_UNICODETEXT（重试 3 次）→ Qt setText 兜底。
    两条路都失败时返回 False，调用方应如实提示用户手动复制。
    """
    if not text:
        return False

    # 离屏自测没有真实系统剪贴板，直接走 Qt 兜底
    use_native = sys.platform == "win32"
    try:
        app = QApplication.instance()
        if app is not None and app.platformName() == "offscreen":
            use_native = False
    except Exception:  # noqa: BLE001
        pass

    if use_native:
        for _ in range(3):
            try:
                if _native_put_text(text):
                    back = _native_get_text()
                    if back is not None and back == text:
                        return True
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.04)

    # 原生路径不可用时的兜底：Qt 自身写入，并回读确认
    try:
        clip = QApplication.clipboard()
        clip.clear()
        clip.setText(text)
        return clip.text() == text
    except Exception:  # noqa: BLE001
        return False


def put_image(img: QImage) -> bool:
    """把图片写入系统剪贴板并替换掉原有文本；成功返回 True。"""
    if img is None or img.isNull():
        return False

    # 离屏自测没有真实系统剪贴板，直接走 Qt 回退，避免碰到用户剪贴板
    use_native = sys.platform == "win32"
    try:
        app = QApplication.instance()
        if app is not None and app.platformName() == "offscreen":
            use_native = False
    except Exception:  # noqa: BLE001
        pass

    dib = _dib_from_qimage(img) if use_native else None
    dibv5 = _dibv5_from_qimage(img) if use_native else None
    png = _png_from_qimage(img) if use_native else None
    if dib or dibv5:
        for _ in range(3):
            try:
                if (_native_put(dib, dibv5, png) and _native_has_image()):
                    # 图片在位且旧文本已清除才算真正成功
                    if not _native_text_formats():
                        return True
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.04)

    # 原生路径不可用时的兜底：Qt 自身写入，并回读确认
    try:
        clip = QApplication.clipboard()
        clip.clear()
        clip.setImage(img)
        return not clip.image().isNull()
    except Exception:  # noqa: BLE001
        return False

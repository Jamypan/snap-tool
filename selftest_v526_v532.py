# -*- coding: utf-8 -*-
"""v52.6~v53.2：剪贴板、授权、关于窗口。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v526_clipboard_copy、test_v526_clipboard_native_ptr、test_v53_license、test_v531_invite_and_daily_free、test_machine_code_stability、test_invite_tool_date_picker、test_v532_about_license_tabs
"""
from __future__ import annotations

from selftest_common import (
    os, sys, QRect, Qt, QImage, record,
    tabs_current, read_source,
)




def test_v526_clipboard_copy() -> None:
    """Stage BB：V52.6 截图复制明确清掉旧文本、写入图片并校验。"""
    from pathlib import Path

    import clipboard_image
    import i18n_data
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication

    print("\n--- Stage BB: V52.6 剪贴板复制 ---")

    # BB1 统一走原生写图模块：清空旧内容 + 校验 + 回退
    src = Path(__file__).with_name("clipboard_image.py").read_text(encoding="utf-8")
    ok_bb1 = (
        "EmptyClipboard()" in src
        and "SetClipboardData(fmt, hmem)" in src
        and "GetClipboardData(CF_DIBV5)" in src
        and "def put_image" in src
        and "clip.setImage(img)" in src
    )
    record("BB1 写图模块含清旧内容/校验/回退", ok_bb1, f"len={len(src)}")

    # BB2 QImage → DIB 头正确（32bpp、自下而上、长度对齐）
    img = QImage(6, 4, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    img.setPixelColor(0, 0, QColor(10, 20, 30, 255))
    img.setPixelColor(0, 3, QColor(40, 50, 60, 255))
    dib = clipboard_image._dib_from_qimage(img)
    hdr = clipboard_image._BITMAPINFOHEADER.from_buffer_copy(dib[:40])
    ok_bb2 = (
        hdr.biWidth == 6 and hdr.biHeight == 4
        and hdr.biBitCount == 32 and hdr.biCompression == 0
        and len(dib) == 40 + 6 * 4 * 4
    )
    record("BB2 DIB 头与像素长度正确", ok_bb2,
           f"w={hdr.biWidth} h={hdr.biHeight} bpp={hdr.biBitCount} len={len(dib)}")

    # BB3 DIB 像素自下而上，BGRA 字节序正确
    first = bytes(dib[40:44])
    ok_bb3 = first == bytes((60, 50, 40, 255))
    record("BB3 DIB 像素自下而上且 BGRA 正确", ok_bb3, f"first={list(first)}")

    # BB4 原生路径失败时回退 Qt，且旧文本被清掉、图片可读回
    app = QApplication.instance() or QApplication(sys.argv)
    clip = app.clipboard()
    old_put, old_has = clipboard_image._native_put, clipboard_image._native_has_image
    ok_put, text_after = False, ""
    try:
        clipboard_image._native_put = lambda _dib, _dibv5=None, _png=None: False
        clipboard_image._native_has_image = lambda: False
        clip.setText("旧文本")
        ok_put = clipboard_image.put_image(img)
        text_after, img_after = clip.text(), clip.image()
        ok_bb4 = (
            ok_put and text_after == ""
            and img_after.size() == img.size()
            and img_after.pixelColor(0, 0) == img.pixelColor(0, 0)
        )
    finally:
        clipboard_image._native_put = old_put
        clipboard_image._native_has_image = old_has
        clip.clear()
    record("BB4 复制图片后旧文本被清除", ok_bb4,
           f"ok={ok_put} text={text_after!r}")

    # BB5 主程序 / 贴图窗口不再直接 setImage，全部走统一入口
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    pin_src = Path(__file__).with_name("pinwindow.py").read_text(encoding="utf-8")
    ok_bb5 = (
        "from clipboard_image import put_image as clipboard_put_image" in snap_src
        and "QApplication.clipboard().setImage" not in snap_src
        and "QApplication.clipboard().setImage" not in pin_src
        and snap_src.count("clipboard_put_image(") >= 3
        and "clipboard_put_image(self._base)" in pin_src
    )
    record("BB5 所有图片复制入口统一", ok_bb5,
           f"snap调用={snap_src.count('clipboard_put_image(')}")

    # BB6 复制失败不再静默：明确提示 + 警告图标
    ok_bb6 = (
        't("复制失败，请重试")' in snap_src
        and "QSystemTrayIcon.Warning" in snap_src
    )
    record("BB6 复制失败有明确提示", ok_bb6)

    # BB7 八语言都有失败提示词条
    row = i18n_data._ROWS.get("复制失败，请重试", ())
    record("BB7 八语言失败提示词条齐全", len(row) == 8 and all(row), f"n={len(row)}")

    # BB8 VA54.3 抠图透明：DIBV5 头带 alpha 掩码，透明像素 alpha 原样保留
    dibv5 = clipboard_image._dibv5_from_qimage(img)
    hv5 = clipboard_image._BITMAPV5HEADER.from_buffer_copy(dibv5[:124])
    ok_bb8 = (
        hv5.biSize == 124
        and hv5.biBitCount == 32
        and hv5.biCompression == clipboard_image.BI_BITFIELDS
        and hv5.bV5RedMask == 0x00FF0000
        and hv5.bV5GreenMask == 0x0000FF00
        and hv5.bV5BlueMask == 0x000000FF
        and hv5.bV5AlphaMask == 0xFF000000
        and len(dibv5) == 124 + 6 * 4 * 4
    )
    record("BB8 DIBV5 带 alpha 掩码（透明不再变黑）", ok_bb8,
           f"size={hv5.biSize} alphaMask=0x{hv5.bV5AlphaMask:08X} len={len(dibv5)}")

    # BB9 DIBV5 像素里的 alpha 字节没被改成 255（透明点仍是 0）
    # img 只有 (0,0) 和 (0,3) 是不透明，其余全透明；DIBV5 自下而上，
    # 第一行像素对应图像 y=3 行，(0,3) 是 (40,50,60,255) BGRA
    first_px = bytes(dibv5[124:128])
    transparent_px = bytes(dibv5[128:132])
    ok_bb9 = (first_px == bytes((60, 50, 40, 255))
              and transparent_px[3] == 0)
    record("BB9 DIBV5 透明像素 alpha 保留为 0", ok_bb9,
           f"first={list(first_px)} transparent={list(transparent_px)}")

    # BB10 PNG 格式带真透明，且 put_image 会同时写三种格式
    png = clipboard_image._png_from_qimage(img)
    png_ok = (png is not None and png[:8] == b"\x89PNG\r\n\x1a\n")
    call_ok = ("_dibv5_from_qimage" in src
               and "_png_from_qimage" in src
               and "_native_put(dib, dibv5, png)" in src)
    record("BB10 PNG 透明格式与三格式同时写入", png_ok and call_ok,
           f"png={len(png) if png else 0} call={call_ok}")

    # BB8 八语言帮助都说明「复制图片会清掉旧文本」
    import i18n
    import i18n_docs
    bad = [code for code in i18n_data.LANGS
           if i18n.LANG.translate("剪贴板复制说明", lang=code) not in i18n_docs.help_html(code)]
    record("BB8 八语言帮助含剪贴板说明", not bad, f"缺失={bad}")


def test_v526_clipboard_native_ptr() -> None:
    """Stage BC：原生写图的 Win64 句柄必须显式声明为指针，否则剪贴板写不进去。"""
    from pathlib import Path

    src = Path(__file__).with_name("clipboard_image.py").read_text(encoding="utf-8")
    print("\n--- Stage BC: V52.6 剪贴板 Win64 句柄修复 ---")

    # BC1 返回句柄的 Win32 API 必须声明为 c_void_p（64 位不被截断）
    ok_bc1 = (
        "k32.GlobalAlloc.restype = ctypes.c_void_p" in src
        and "k32.GlobalLock.restype = ctypes.c_void_p" in src
        and "u32.SetClipboardData.restype = ctypes.c_void_p" in src
        and "u32.GetClipboardData.restype = ctypes.c_void_p" in src
        and "k32.GlobalFree.restype = ctypes.c_void_p" in src
    )
    record("BC1 句柄类 API 声明为 c_void_p", ok_bc1)

    # BC2 所有用到的 API 都声明了 argtypes（避免默认 32 位传参）
    api_names = ["OpenClipboard", "CloseClipboard", "EmptyClipboard",
                 "SetClipboardData", "GetClipboardData", "EnumClipboardFormats",
                 "GlobalAlloc", "GlobalLock", "GlobalUnlock", "GlobalFree"]
    ok_bc2 = all(name + ".argtypes" in src for name in api_names)
    record("BC2 所有 Win32 API 声明 argtypes", ok_bc2,
           f"缺失={[n for n in api_names if n + '.argtypes' not in src]}")

    # BC3 _native_put / _native_has_image 使用配置好的句柄而非临时 windll
    ok_bc3 = (
        "user32, kernel32 = _user32, _kernel32" in src
        and "user32 = _user32" in src
        and "_user32, _kernel32 = _setup_win32()" in src
        and "ctypes.windll.user32" not in src.split("def _native_put")[1]
    )
    record("BC3 原生函数复用已配置句柄", ok_bc3)

    # BC4 写图成功后校验：既有位图，又无文本格式残留
    ok_bc4 = (
        "def _native_text_formats()" in src
        and "if not _native_text_formats():" in src
        and "_native_put(dib, dibv5, png) and _native_has_image()" in src
    )
    record("BC4 写图后校验位图且无文本残留", ok_bc4)


def test_v53_license() -> None:
    """Stage BD：V53 离线授权（机器码 / 激活码 / 邀请码 / 闸门）。"""
    import json
    import tempfile
    from pathlib import Path

    import license_core as L
    import lic_ui

    print("\n--- Stage BD: V53 离线授权 ---")

    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        # 用固定机器码做确定性测试，避免依赖真机硬件
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(None)

        # BD1 机器码格式化
        mc = L.machine_code()
        ok_bd1 = mc == "0123-4567-89AB-CDEF"
        record("BD1 机器码格式化正确", ok_bd1, mc)

        # BD2 激活码绑定机器 + 正确兑换
        code = L.make_activation_code(mc)
        kind, data = L.parse_code(code)
        ok_bd2 = kind == "PERM" and data.get("machine") == "0123456789abcdef"
        record("BD2 激活码绑定本机机器", ok_bd2, code)

        ok, reason = L.activate(code)
        ok_bd3 = ok and reason == "ok" and L.is_pro() and L.license_status() == "permanent"
        record("BD3 兑换后授权生效", ok_bd3, f"{ok}/{reason}")

        # BD4 机器码不符被拒
        wrong = L.make_activation_code("ffffffffffffffff")
        ok_bd4 = L.activate(wrong)[1] == "machine_mismatch"
        record("BD4 异机激活码被拒", ok_bd4)

        # BD5 篡改 license.dat 后授权失效
        p = L.license_path()
        d = json.loads(p.read_text(encoding="utf-8"))
        d["type"] = "PERM2"
        p.write_text(json.dumps(d), encoding="utf-8")
        ok_bd5 = not L.is_pro()
        record("BD5 篡改授权文件后失效", ok_bd5)

        # BD6 邀请码：未过期可兑换，过期被拒
        inv_ok = L.make_invite_code("20991231235959")
        ok, reason = L.activate(inv_ok)
        ok_bd6a = ok and L.is_pro()
        inv_exp = L.make_invite_code("20261128235959")
        ok2, reason2 = L.activate(inv_exp)
        ok_bd6 = ok_bd6a and not ok2 and reason2 == "invite_expired"
        record("BD6 邀请码未过期可兑/过期拒绝", ok_bd6, f"{reason}/{reason2}")

        # BD7 导入篡改的 license.dat 应被拒（签名不符）
        bad_file = Path(td) / "bad_license.dat"
        bad_file.write_text(json.dumps({
            "v": 1, "type": "PERM", "machine": "0123456789abcdef",
            "time": "x", "source": "code", "sig": "0000",
        }), encoding="utf-8")
        ok_bd7 = L.import_license_file(str(bad_file))[1] == "invalid_code"
        record("BD7 篡改文件导入被拒", ok_bd7)

        # BD8 未授权时每日免费 n 次，用完弹窗拦截；已授权放行
        L.set_pro_override(False)
        import lic_gate
        lic_gate._dialog = None
        limit = L.DAILY_FREE_USES
        allowed = [lic_gate.require_pro() for _ in range(limit)]
        ok_bd8 = all(allowed) and lic_gate.require_pro() is False
        record("BD8 未授权每日免费 n 次后拦截", ok_bd8, f"n={limit}")
        L.set_pro_override(True)
        ok_bd8b = lic_gate.require_pro() is True
        record("BD8b 已授权闸门放行", ok_bd8b)
        lic_gate._dialog = None

        # BD9 升级窗口两态可构造
        dlg = lic_ui.UpgradeDialog()
        ok_bd9 = "升级" in dlg.windowTitle() and dlg._input is not None
        record("BD9 升级窗口可构造", ok_bd9)

        # BD10 授权入口已并入「关于」（V53.2）
        ui_src = Path(Path(__file__).with_name("snapui.py")).read_text(
            encoding="utf-8")
        ok_bd10 = ('"upgrade", "key", "授权与升级"' not in ui_src
                   and '"about", "smile", "关于"' in ui_src
                   and "版本信息 · 授权与升级 · 联系邮箱" in ui_src)
        record("BD10 授权入口并入关于行", ok_bd10)
    finally:
        L.set_pro_override(True)  # 还原，后续测试照常
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v531_invite_and_daily_free() -> None:
    """Stage BE：V53.1 邀请码截止 2027 + 录屏进高级功能 + 每日免费次数。"""
    import json
    import tempfile
    from datetime import datetime, timedelta
    from pathlib import Path

    import i18n_data as D
    import lic_gate
    import lic_ui
    import license_core as L

    print("\n--- Stage BE: V53.1 邀请码 / 每日免费 / 录屏 ---")

    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(None)

        # BE1 默认截止时间（当前时间30天后，动态计算，不写死日期）
        from datetime import datetime as _dt, timedelta as _td
        _now_bj = _dt.utcnow() + _td(hours=8)
        _expect = (_now_bj.replace(hour=0, minute=0, second=0, microsecond=0)
                   + _td(days=30)).strftime("%Y%m%d%H%M%S")
        ok_be1 = L.INVITE_DEADLINE == _expect
        record("BE1 邀请码默认截止为当前时间30天后", ok_be1,
               f"{L.INVITE_DEADLINE} vs {_expect}")

        # BE2 默认邀请码可解析且未过期
        code = L.make_invite_code()
        kind, data = L.parse_code(code)
        ok_be2 = (kind == "INV"
                  and data.get("deadline") == L.INVITE_DEADLINE
                  and not L._deadline_passed(data["deadline"]))
        record("BE2 默认邀请码有效未过期", ok_be2, code)

        # BE3 每日免费次数：全局共享，用完拦截
        L.set_pro_override(False)
        lic_gate._dialog = None
        n = L.DAILY_FREE_USES
        seq = [lic_gate.require_pro() for _ in range(n + 1)]
        ok_be3 = all(seq[:n]) and seq[n] is False
        record("BE3 每日 n 次后拦截", ok_be3, f"n={n}")

        # BE4 跨日清零
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        p = L.usage_path()
        rec = {"date": yesterday, "count": n,
               "sig": L._sign("USAGE." + yesterday + "|" + str(n))}
        p.write_text(json.dumps(rec), encoding="utf-8")
        lic_gate._dialog = None
        ok_be4 = lic_gate.require_pro() is True
        record("BE4 跨日自动清零", ok_be4)

        # BE5 篡改 usage.json 视为无效，重新放行
        today = datetime.now().strftime("%Y-%m-%d")
        p.write_text(json.dumps({
            "date": today, "count": n, "sig": "0" * 16}), encoding="utf-8")
        lic_gate._dialog = None
        ok_be5 = lic_gate.require_pro() is True
        record("BE5 篡改计数文件不生效", ok_be5)

        # BE6 已授权不消耗次数
        p.unlink(missing_ok=True)
        L.set_pro_override(True)
        before = L.daily_free_left()
        ok_call = True
        for _ in range(n + 2):
            ok_call = lic_gate.require_pro() and ok_call
        after = L.daily_free_left()
        ok_be6 = ok_call and before == after == n
        record("BE6 已授权跳过计数", ok_be6, f"{before}->{after}")

        # BE7 录屏已接入闸门 + PRO_FEATURES 含录屏
        snap_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        start_record = snap_src.split(
            "    def start_record(self, mode=None)", 1)[1].split(
            "\n    def ", 1)[0]
        ok_be7 = ("require_pro(" in start_record
                  and "录屏" in lic_ui.PRO_FEATURES)
        record("BE7 录屏已列入高级功能闸门", ok_be7)

        # BE8 8 语言文案同步
        bad = [k for k, row in D._ROWS.items()
               if len(row) != 8 or not all(row)]
        helper = D._ROWS.get("授权说明", ())
        marks = ("录屏", "錄影", "recording", "録画", "녹화",
                 "enregistrement", "aufnahme", "grabación")
        ok_be8 = (not bad
                  and all(any(m in s.lower() for m in marks) for s in helper)
                  and all("{n}" in s for s in
                          D._ROWS.get("今日还可免费使用 {n} 次", ())))
        record("BE8 八语言文案含录屏与免费次数", ok_be8,
               f"异常词条={bad[:3]}")
    finally:
        L.set_pro_override(True)
        lic_gate._dialog = None
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_machine_code_stability() -> None:
    """Stage BH：机器码不随外接盘插拔漂移（V53.1 修复）。"""
    import hashlib
    import tempfile

    import license_core as L

    print("\n--- Stage BH: 机器码稳定性（插拔外接盘不漂移）---")

    old_ids = L._hardware_ids
    old_digests = L._MACHINE_DIGESTS
    old_digest = L._MACHINE_DIGEST
    L._MACHINE_DIGEST = None
    board = "/6NS3062/CN1296358Q00BB/"
    usb_serial = "201703310007F"
    ssd_serial = "S41NNW0K816378H"
    try:
        def fake(board_value: str, disks: list[str]) -> dict:
            return {
                "board": board_value,
                "uuid": "4C4C4544-0048-3410-8048-B6C04F4B4E31",
                "cpuid": "BFEBFBFF000906EA",
                "guid": "5f2e3a1c-1234-4abc-9def-0123456789ab",
                "disks": list(disks),
            }

        # 插着外接盘：旧版取 First 1 会拿到 USB 盘；拔掉后拿到内置 SSD
        with_usb = fake(board, [usb_serial, ssd_serial])
        without_usb = fake(board, [ssd_serial])

        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        m_usb = L.machine_digest()

        L._hardware_ids = lambda: without_usb
        L._MACHINE_DIGESTS = None
        m_ssd = L.machine_digest()

        ok_bh1 = m_usb == m_ssd and bool(m_usb)
        record("BH1 插拔外接盘后主机器码不变", ok_bh1, f"{m_usb} / {m_ssd}")

        # BH2 旧算法（主板 + 第一块盘）算出的两个码都必须在候选里
        def dg(s: str) -> str:
            return hashlib.sha256(s.encode()).hexdigest()[:16]

        old_usb = dg(f"B={board};D={usb_serial}")
        old_ssd = dg(f"B={board};D={ssd_serial}")
        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        cands = L.machine_digests()
        ok_bh2 = old_usb in cands and old_ssd in cands
        record("BH2 旧算法码仍在候选列表（老用户不失效）", ok_bh2,
               f"{len(cands)} 个候选")

        # BH3 主板序列号是 OEM 占位值时，主码仍稳定且非空
        L._hardware_ids = lambda: fake("To be filled by O.E.M.", [usb_serial, ssd_serial])
        L._MACHINE_DIGESTS = None
        m_bad_1 = L.machine_digest()
        L._hardware_ids = lambda: fake("To be filled by O.E.M.", [ssd_serial])
        L._MACHINE_DIGESTS = None
        m_bad_2 = L.machine_digest()
        ok_bh3 = m_bad_1 == m_bad_2 and bool(m_bad_1)
        record("BH3 主板序列号无效时主码仍稳定", ok_bh3, f"{m_bad_1} / {m_bad_2}")

        # BH4 machine_matches 接受任一候选、拒绝无关摘要
        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        ok_bh4 = (L.machine_matches(old_ssd)
                  and not L.machine_matches("0123456789abcdef"))
        record("BH4 machine_matches 接受候选、拒绝无关码", ok_bh4, old_ssd)

        # BH5 已激活时展示码沿用 license.dat 里的绑定码
        old_home = os.environ.get("SNAPTOOL_HOME")
        td = tempfile.mkdtemp()
        os.environ["SNAPTOOL_HOME"] = td
        try:
            L._hardware_ids = lambda: with_usb
            L._MACHINE_DIGESTS = None
            L.save_license({
                "v": L.LICENSE_VERSION, "type": "PERM", "machine": old_ssd,
                "time": "2026-12-07 00:00:00", "source": "code",
            })
            shown = L.display_machine_code().replace("-", "").lower()
            ok_bh5 = shown == old_ssd
            record("BH5 已激活时展示码沿用绑定码", ok_bh5, shown)
        finally:
            if old_home is None:
                os.environ.pop("SNAPTOOL_HOME", None)
            else:
                os.environ["SNAPTOOL_HOME"] = old_home
    finally:
        L._hardware_ids = old_ids
        L._MACHINE_DIGESTS = old_digests
        L._MACHINE_DIGEST = old_digest


def test_invite_tool_date_picker() -> None:
    """Stage BG：签发工具邀请码第三步——日期选择器 + 高级手输。"""
    from datetime import datetime, timedelta

    import license_core as L
    from license_tool_gui import IssueTool, _fmt_deadline, _shift_months

    print("\n--- Stage BG: 签发工具邀请码日期选择 ---")
    tool = IssueTool()
    try:
        # BG1 选择器默认显示 INVITE_DEADLINE
        shown = tool._inv_date.dateTime().toString("yyyyMMddHHmmss")
        bg1 = shown == L.INVITE_DEADLINE
        record("BG1 选择器默认显示邀请码截止时间", bg1,
               f"{shown} / {L.INVITE_DEADLINE}")

        # BG2 快捷按钮 +30 天生效（允许 2 分钟误差）
        tool._set_invite_offset(days=30)
        got = tool._inv_date.dateTime().toString("yyyyMMddHHmmss")
        expect = (datetime.now() + timedelta(days=30)).strftime("%Y%m%d%H%M%S")
        diff = abs((datetime.strptime(got, "%Y%m%d%H%M%S")
                    - datetime.strptime(expect, "%Y%m%d%H%M%S")).total_seconds())
        bg2 = diff <= 120 and not tool._inv_manual.text()
        record("BG2 +30 天快捷按钮生效并清空手输", bg2,
               f"{got} vs {expect}, 差 {int(diff)}s")

        # BG3 高级手输优先；过期日期红字警告但仍可生成
        past = "20200101000000"
        tool._inv_manual.setText(past)
        deadline, err = tool._inv_deadline()
        tool._update_inv_hint()
        bg3a = (deadline == past and not err
                and tool._inv_msg.objectName() == "bad"
                and "已过期" in tool._inv_msg.text())
        tool._gen_invite()
        code = tool._inv_out.text()
        kind, data = L.parse_code(code)
        bg3 = (bg3a and kind == "INV" and data.get("deadline") == past
               and tool._inv_msg.objectName() == "bad")
        record("BG3 手输优先且过期红字警告仍可生成", bg3,
               f"提示={tool._inv_msg.text()}")

        # BG4 非法手输被拒，不生成邀请码
        tool._inv_manual.setText("20201301000000")
        tool._gen_invite()
        bg4 = not tool._inv_out.text() and tool._inv_msg.objectName() == "bad"
        record("BG4 非法手输被拒绝且不生成码", bg4, tool._inv_msg.text())
    finally:
        tool.hide()


def test_v532_about_license_tabs() -> None:
    """Stage BF：V53.2 关于窗口整合授权（状态条 + 双 Tab + 原地激活）。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QTabWidget, QWidget

    import i18n_data as D
    import license_core as L
    import lic_ui
    from i18n import LANG
    from snapui import APP_VERSION, AboutDialog, shared_about_dialog

    print("\n--- Stage BF: V53.2 关于窗口整合授权 ---")
    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(False)

        dlg = AboutDialog(None, None)
        dlg.show()
        tabs = dlg.findChild(QTabWidget, "aboutTabs")

        # BF1 双 Tab 结构
        bf1 = (tabs is not None and tabs.count() == 2
               and tabs.tabText(0) == "软件信息"
               and tabs.tabText(1) == "授权与升级"
               and tabs.currentIndex() == 0)
        record("BF1 关于窗口含软件信息/授权与升级双 Tab", bf1,
               f"tabs={[tabs.tabText(i) for i in range(tabs.count())] if tabs else []}")

        # BF2 顶部状态条常显未激活 + 今日免费次数；按钮直达授权页
        st = dlg._status_text.text()
        bf2 = ("专业版未激活" in st and "今日还可免费使用 3 次" in st
               and dlg._status_btn.text() == "去升级"
               and dlg._status.isVisible())
        record("BF2 状态条常显未激活与免费次数", bf2, st)
        dlg._status_btn.click()
        bf2b = tabs.currentWidget() is dlg._license
        record("BF2b 去升级一键切到授权 Tab", bf2b)

        # BF3 授权页 9 项功能 + 三步流程
        panel = dlg._license
        bf3 = (len(lic_ui.PRO_FEATURES) == 9
               and len(panel._feat_labels) == 9
               and all("🔒" in x.text() for x in panel._feat_labels)
               and not panel._free_steps.isHidden()
               and panel._pro_step.isHidden()
               and panel._input is not None)
        record("BF3 授权页含 9 项功能与三步激活", bf3,
               f"功能数={len(panel._feat_labels)}")

        # BF4 激活后原地更新：状态条变绿、功能打勾、输入框换绑定机器码
        L.set_pro_override(True)
        dlg.refresh_license_state()
        pro_st = dlg._status_text.text()
        bf4 = ("已解锁专业版" in pro_st and "9 项高级功能全部可用" in pro_st
               and dlg._status_btn.text() == "授权详情"
               and all("✓" in x.text() for x in panel._feat_labels)
               and panel._free_steps.isHidden()
               and not panel._pro_step.isHidden()
               and "绑定机器码：0123-4567-89AB-CDEF" in panel._bound.text())
        record("BF4 激活后状态条与授权页原地更新", bf4, pro_st)
        dlg.hide()

        # BF5 面板激活成功发信号，外层状态条立即跟着变
        L.set_pro_override(False)
        dlg.refresh_license_state()
        fired = []
        panel.license_changed.connect(lambda: fired.append(1))
        L.set_pro_override(True)  # 模拟 activate() 已在 _finish 之外写入授权
        panel._finish(True, "ok")
        bf5 = bool(fired) and "已解锁专业版" in dlg._status_text.text()
        record("BF5 面板激活成功即刷新外层状态条", bf5,
               f"signal={len(fired)}")

        # BF6 入口统一：托盘/面板的授权入口复用同一个关于窗，不再弹独立升级窗
        import snap as snapmod
        holder = snapmod.App.__new__(snapmod.App)
        holder.main_window = QWidget()
        holder._about_box = None
        snapmod.App.show_upgrade(holder)
        box = holder._about_box
        bf6 = (isinstance(box, AboutDialog)
               and box is shared_about_dialog()
               and tabs_current(box) == 1
               and getattr(holder, "_upgrade_box", None) is None)
        record("BF6 授权入口统一走关于窗授权 Tab", bf6,
               f"同一实例={box is shared_about_dialog()}")
        snapmod.App.show_about(holder)
        bf6b = tabs_current(holder._about_box) == 0
        record("BF6b 关于入口仍默认落在软件信息 Tab", bf6b)
        holder._about_box.hide()

        # BF7 闸门超限后打开的是关于窗，不是旧独立弹窗
        gate_src = Path(Path(__file__).with_name("lic_gate.py")).read_text(
            encoding="utf-8")
        snap_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        show_upgrade_src = snap_src.split(
            "    def show_upgrade(self)", 1)[1].split("\n    def ", 1)[0]
        bf7 = ("shared_about_dialog" in gate_src
               and "show_license()" in gate_src
               and "UpgradeDialog" not in show_upgrade_src)
        record("BF7 闸门与授权入口不再弹独立升级窗", bf7)

        # BF8 新文案 8 语言齐全
        new_keys = (
            "软件信息", "去升级", "授权详情",
            "专业版包含 9 项高级功能", "专业版功能 · 已全部解锁",
            "已解锁专业版 · 永久授权 · 无需联网 · 9 项高级功能全部可用",
            "旋转 / 镜像", "透明色与填充透明度", "画布视图放缩",
            "绑定机器码：{code}",
            "基础功能一直免费 · 永久授权 · 一机一码 · 本机重装不限次数",
        )
        bad = [k for k in new_keys
               if len(D._ROWS.get(k, ())) != 8
               or not all(D._ROWS[k])]
        bf8 = not bad
        record("BF8 新增界面文案 8 语言齐全", bf8, f"缺失={bad}")

        # BF9 英文切换后 Tab / 状态条跟着变
        LANG.set_preference("en", persist=False)
        en_tabs = [box._tabs.tabText(i) for i in range(box._tabs.count())]
        L.set_pro_override(True)
        dlg.retranslate_ui()
        bf9 = ("Software Info" in en_tabs
               and "License details" in dlg._status_btn.text())
        record("BF9 切换英文后 Tab 与状态条同步刷新", bf9,
               f"tabs={en_tabs} btn={dlg._status_btn.text()}")
        LANG.set_preference("zh_CN", persist=False)

        # BF10 主面板 / 托盘都不再单列授权入口，只留「关于」
        ui_src = Path(Path(__file__).with_name("snapui.py")).read_text(
            encoding="utf-8")
        app_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        sub = D._ROWS.get("版本信息 · 授权与升级 · 联系邮箱", ())
        bf10 = ('"upgrade", "key", "授权与升级"' not in ui_src
                and 'act_upgrade' not in app_src
                and '"_tray_actions["upgrade"]"' not in app_src
                and len(sub) == 8 and all(sub))
        record("BF10 面板与托盘仅保留关于入口", bf10,
               f"副标题语种={len(sub)}")

        # BF11 文本复制走 put_text（Win32 CF_UNICODETEXT 优先 + 校验回退）
        from clipboard_image import put_text as _put_text
        lic_src = Path(Path(__file__).with_name("lic_ui.py")).read_text(
            encoding="utf-8")
        tool_src = Path(Path(__file__).with_name("license_tool_gui.py")).read_text(
            encoding="utf-8")
        from PySide6.QtWidgets import QApplication
        mark = "SNAPTOOL-CLIP-BF11"
        ok_put = _put_text(mark)
        back = QApplication.clipboard().text()
        bf11 = ("def put_text" in Path(
                    Path(__file__).with_name("clipboard_image.py")).read_text(
                    encoding="utf-8")
                and "clipboard_image import put_text" in lic_src
                and "put_text(code)" in lic_src
                and "clipboard_image import put_text" in tool_src
                and ok_put and back == mark)
        record("BF11 文本复制统一走 put_text 且可回读", bf11,
               f"写入={ok_put} 回读一致={back == mark}")

        # BF12 v53.3 窗口录屏：set_record_mode(mode="window") 须进入 picking 态
        editor_src = read_source("snapeditor.py")
        snap_src2 = app_src
        from snapeditor import Overlay
        ov = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov.resize(200, 120)
        ov.set_record_mode(True, lambda p: QRect(10, 10, 80, 60), mode="window")
        ok_win = (ov.record_mode and ov.capture_mode == "window"
                  and ov._mode == "picking" and ov._window_picker is not None)
        # 模拟单击拾取路径的判定分支：record_mode 下点击悬停窗口直接发信号
        got: list[QRect] = []
        ov.record_selected.connect(lambda r: got.append(QRect(r)))
        ov._hover_rect = QRect(10, 10, 80, 60)
        # 直接复用 keyPressEvent 的回车路径验证拾取→录制信号
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtCore import QEvent
        ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.KeyboardModifier.NoModifier)
        ov.keyPressEvent(ev)
        ok_win = ok_win and len(got) == 1 and got[0] == QRect(10, 10, 80, 60)
        # 框选录屏仍保持拖动态
        ov2 = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov2.resize(200, 120)
        ov2.set_record_mode(True, lambda p: QRect(10, 10, 80, 60), mode="rect")
        ok_rect = (ov2.record_mode and ov2.capture_mode == "rect"
                   and ov2._mode == "idle")
        # 无 picker 的 window 录屏退回框选（兼容路径）
        ov3 = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov3.resize(200, 120)
        ov3.set_record_mode(True, None, mode="window")
        ok_fb = (ov3.record_mode and ov3.capture_mode == "rect"
                 and ov3._mode == "idle")
        # snap.py 把录屏方式传进遮罩
        ok_pass = ("mode=mode" in snap_src2
                   and "set_record_mode(" in editor_src
                   and 'mode: str = "rect"' in editor_src)
        bf12 = ok_win and ok_rect and ok_fb and ok_pass
        record("BF12 窗口录屏进入拾取态且框选不受影响", bf12,
               f"窗口={ok_win} 框选={ok_rect} 退回={ok_fb} 传参={ok_pass}")

        # BF13 v53.4 导入 license.dat 改走 COM 原生选文件，Qt 只做非原生兜底
        fp_src = Path(Path(__file__).with_name("folder_picker.py")).read_text(
            encoding="utf-8")
        lic_src2 = Path(Path(__file__).with_name("lic_ui.py")).read_text(
            encoding="utf-8")
        import folder_picker as _fp
        ok_fp_file = (callable(getattr(_fp, "pick_file", None))
                      and "def pick_file" in fp_src
                      and "FOS_FILEMUSTEXIST" in fp_src
                      and "COMDLG_FILTERSPEC" in fp_src)
        # 导入按钮走 pick_file，Qt 兜底为实例对话框且显式禁用原生
        ok_lic = ("pick_file(" in lic_src2
                  and "DontUseNativeDialog" in lic_src2
                  and "QFileDialog(self" in lic_src2)
        ok_no_native = ("dlg.setOption(QFileDialog.DontUseNativeDialog, True)"
                        in lic_src2)
        ok_avail = _fp.available()
        bf13 = ok_fp_file and ok_lic and ok_no_native and ok_avail
        record("BF13 导入授权走 COM 选文件（Qt 仅非原生兜底）", bf13,
               f"pick_file={ok_fp_file} 接入={ok_lic} 禁用原生={ok_no_native} "
               f"COM可用={ok_avail}")

        # BF14 v53.5 「导入 license.dat 挂起」：主线程套间 + 取消语义 + 不冻界面
        # (1) MTA 兜底：工作线程用 OleInitialize，且 owner 必须传 0
        ok_worker = ("_ole32.OleInitialize(None)" in fp_src
                     and "_pick_blocking(title, initial, 0, folder, filters," in fp_src
                     and "_bring_to_front" in fp_src
                     and "SetForegroundWindow" in fp_src)
        # (2) 取消与失败分开：只有 ERROR_CANCELLED 返回 None，其它抛异常
        ok_cancel = ("HRESULT_CANCELLED" in fp_src
                     and "return None" in fp_src
                     and "raise FolderPickerUnavailable" in fp_src
                     and "文件对话框打开失败" in fp_src)
        # (3) MTA 兜底路径不再 busy-wait：改用 QEventLoop 抽事件
        ok_pump = ("QEventLoop" in fp_src
                   and "ExcludeUserInputEvents" in fp_src
                   and fp_src.count("while not done.wait(0.05)") == 1)
        # (4) 取消后不再弹第二个框：行为验证（patch 掉原生选择 → 空串）
        from lic_ui import LicensePanel
        panel = LicensePanel()
        panel.show()
        called = {"qt": 0}
        orig_pick = _fp.pick_file
        orig_qt = panel._pick_license_file_qt

        def _fake_pick(*_a, **_k):
            return None                     # 用户在原生框里点了取消

        def _boom():
            called["qt"] += 1
            return "SHOULD-NOT-BE-USED"

        _fp.pick_file = _fake_pick
        panel._pick_license_file_qt = _boom
        try:
            panel._import_file()
            ok_no_second = (called["qt"] == 0
                            and panel._result.text() == ""
                            and panel._import_b.isEnabled())
        finally:
            _fp.pick_file = orig_pick
            panel._pick_license_file_qt = orig_qt
            panel.deleteLater()
        # (5) 防重入：_picking 置位时再点直接返回
        ok_guard = ("self._picking = False" in lic_src2
                    and "if self._picking:" in lic_src2)
        bf14 = (ok_worker and ok_cancel and ok_pump
                and ok_no_second and ok_guard)
        record("BF14 选文件不再挂起（取消不重弹 · 等待不冻界面）", bf14,
               f"工作线程={ok_worker} 取消语义={ok_cancel} 抽事件={ok_pump} "
               f"不二次弹框={ok_no_second} 防重入={ok_guard}")
    finally:
        L.set_pro_override(True)
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home

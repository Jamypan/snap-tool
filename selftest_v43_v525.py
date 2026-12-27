# -*- coding: utf-8 -*-
"""v43~v52.5：确认条、长截图、帮助、原生对话框。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v43_confirm_order_and_ok_under_cursor、test_v44_no_angle_toolbar_and_pro_marks、test_v45_flat_top_buttons_and_zoom_fit、test_v46_scroll_stitch_robustness、test_v47_default_split_rows、test_v48_about_cleanup、test_v51_long_capture_restore_scroll、test_v511_version_in_about、test_v521_recording_settings、test_v522_shot_start_and_dir_dialog、test_v523_help_browser_and_native_dialog、test_v524_native_folder_picker、test_v525_cursor_and_open_folder
"""
from __future__ import annotations

from selftest_common import (
    sys, QApplication, record, read_source,
)




def test_v43_confirm_order_and_ok_under_cursor() -> None:
    """Stage AO：v43 确认条「确定/复制/钉在桌面/取消」+ 确定按钮对准鼠标。"""
    import sys
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from snapeditor import Overlay

    print("\n--- Stage AO: v43 确认条顺序 / 确定对准鼠标 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    base = QImage(900, 600, QImage.Format_RGB32)
    base.fill(QColor("#ffffff"))

    ov = Overlay(base, dpr=1.0)
    ov.resize(900, 600)
    ov._apply_selection(QRect(150, 120, 500, 300), near=QPoint(430, 260))
    app.processEvents()

    # AO1 按钮顺序 = 确定/复制/钉在桌面/✕，取字不再出现
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    ok_ao1 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and not ov.toolbar._actions["取字"].isVisible()
    )
    record("AO1 确认条顺序确定/复制/钉图/取消且无取字", ok_ao1,
           f"order={order} 取字vis={ov.toolbar._actions['取字'].isVisible()}")

    # AO2 「确定」是带文字的深色主按钮，且排在最左
    conf = ov.toolbar._actions["确定"]
    ok_ao2 = (
        order[0] == "确定"
        and conf.text() == "确定"
        and conf.property("kind") == "primary"
        and conf.width() > conf.height()
    )
    record("AO2 确定是带文字深色主按钮且排最左", ok_ao2,
           f"first={order[0]} text={conf.text()!r} kind={conf.property('kind')}")

    # AO3 确定按钮水平中心对准鼠标 x，整条在鼠标下方 14px
    g = ov.toolbar.geometry()
    left = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = g.x() + left + conf.sizeHint().width() / 2
    ok_ao3 = conf_cx == 430 and g.y() == 274
    record("AO3 确定按钮中心对准鼠标且条在鼠标下方", ok_ao3,
           f"bar=({g.x()},{g.y()}) 确定中心x={conf_cx:.0f} 期望(430,274)")

    # AO4 再次无参重定位不漂移
    ov.sel = QRect(400, 400, 200, 120)
    ov._place_toolbar()
    g2 = ov.toolbar.geometry()
    ok_ao4 = (g2 == g)
    record("AO4 确认条不随选区漂移", ok_ao4,
           f"before=({g.x()},{g.y()}) after=({g2.x()},{g2.y()})")

    # AO5 鼠标贴右下角 → 收缩可见、不翻到左上
    ov2 = Overlay(base, dpr=1.0)
    ov2.resize(900, 600)
    ov2._apply_selection(QRect(700, 480, 180, 100), near=QPoint(895, 595))
    g3 = ov2.toolbar.geometry()
    ok_ao5 = (
        0 <= g3.x() and 0 <= g3.y()
        and g3.x() + g3.width() <= 900
        and g3.y() + g3.height() <= 600
        and g3.x() > 450 and g3.y() > 300
    )
    record("AO5 鼠标贴右下角时贴边收缩不镜像", ok_ao5,
           f"geom=({g3.x()},{g3.y()},{g3.width()},{g3.height()})")

    ov.hide(); ov.deleteLater()
    ov2.hide(); ov2.deleteLater()
    app.processEvents()


def test_v44_no_angle_toolbar_and_pro_marks() -> None:
    """Stage AP：v44 旋转角度工具条彻底移除 + 4 项高级功能金色 PRO 标识。"""
    import sys
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QPoint, QRect

    from snapeditor import StylePanel, Shape, Overlay
    from snap_editor import EditorWindow
    from snapui import MainWindow, make_icon
    from hotkeys import Hotkey

    print("\n--- Stage AP: v44 移除角度工具条 / PRO 高级功能标识 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    # AP1 样式面板不再有任何角度控件（根因：_angle_box 无 parent → 独立系统窗）
    sp = StylePanel(None, show_pen_arrows=True)
    angle_attrs = [a for a in dir(sp) if "angle" in a.lower()]
    src_sd = read_source("snapeditor.py")
    ok_ap1 = (
        not angle_attrs
        and "_angle_box = QWidget()" not in src_sd
    )
    record("AP1 样式面板无角度控件（无独立小窗）", ok_ap1,
           f"angle_attrs={angle_attrs}")

    # AP2 旋转功能本身仍可用（菜单 90° 步进 + 旋转柄命中）
    img = QImage(400, 300, QImage.Format_RGB32)
    img.fill(QColor("white"))
    ed = EditorWindow(img, [], None)
    cv = ed.canvas
    sh = Shape(kind="rect", rect=QRect(60, 60, 100, 60))
    cv.shapes.append(sh)
    cv._selected = sh
    cv._on_select_changed()
    stepped = cv.rotate_selected(90)
    hit_handle = cv._hit_rotate_handle(cv._rotate_handle_pos())
    ok_ap2 = stepped and abs(sh.angle - 90.0) < 0.01 and hit_handle
    record("AP2 旋转功能仍可用（无角度条也能转）", ok_ap2,
           f"angle={sh.angle} handle={hit_handle}")

    # AP3 编辑器顶栏：钉在桌面 / 取字是金色 PRO；复制黑底、保存普通
    pin = ed._top_buttons["pin"]
    ocr = ed._top_buttons["ocr"]
    copy = ed._top_buttons["copy"]
    save = ed._top_buttons["save"]
    ok_ap3 = (
        pin.property("pro") is True and "#e8a33d" in pin.styleSheet()
        and ocr.property("pro") is True and "#e8a33d" in ocr.styleSheet()
        and not copy.property("pro") and "#1c1c1e" in copy.styleSheet()
        and not save.property("pro")
    )
    record("AP3 顶栏钉图/取字金色PRO，复制黑底不变", ok_ap3,
           f"pin={pin.property('pro')} ocr={ocr.property('pro')}")

    # AP4 图像变换下拉：左右/上下镜像 PRO；顺旋/逆旋保持基础
    tf = [ed._actions[f"transform{i}"] for i in range(4)]
    ok_ap4 = (
        tf[0].property("pro") is not True and tf[1].property("pro") is not True
        and tf[2].property("pro") is True and tf[3].property("pro") is True
        and "PRO" in tf[2].text() and "PRO" in tf[3].text()
        and "PRO" not in tf[0].text() and "PRO" not in tf[1].text()
    )
    record("AP4 镜像2项PRO，顺旋逆旋仍基础", ok_ap4,
           f"texts={[a.text() for a in tf]}")

    # AP5 遮罩工具条：4 项高级功能按钮 kind=pro，复制仍 primary
    tb = Overlay(img, dpr=1.0).toolbar
    pro_keys = ("左右", "上下", "长截图", "取字", "钉在桌面")
    ok_ap5 = (
        all(tb._actions[k].property("kind") == "pro" for k in pro_keys)
        and tb._actions["复制"].property("kind") != "pro"
        and "QPushButton[kind=\"pro\"]" in src_sd
    )
    record("AP5 遮罩工具条5项PRO，复制非PRO", ok_ap5,
           f"pro_kinds={[tb._actions[k].property('kind') for k in pro_keys]} "
           f"copy={tb._actions['复制'].property('kind')!r}")

    # AP6 主窗口命令面板：长截图/OCR/贴出剪贴板 3 行 PRO，其他行普通
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tempfile.gettempdir()))
    p = mw._panel
    ok_ap6 = (
        p._rows["long_capture"].is_pro()
        and p._rows["ocr"].is_pro()
        and p._rows["pin_clipboard"].is_pro()
        and not p._rows["about"].is_pro()
    )
    record("AP6 命令面板3行PRO，其它行普通", ok_ap6,
           f"long={p._rows['long_capture'].is_pro()} about={p._rows['about'].is_pro()}")

    for w in (ed, mw, sp):
        w.hide(); w.deleteLater()
    app.processEvents()


def test_v45_flat_top_buttons_and_zoom_fit() -> None:
    """Stage AQ：v45 顶部「图像变换 / 缩放」下拉改成同款独立按钮 + 修好适应窗口。"""
    import sys
    from pathlib import Path

    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QEvent

    from snap_editor import EditorWindow

    print("\n--- Stage AQ: v45 顶部按钮平铺 / 适应窗口重绘 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_ed = read_source("snap_editor.py")
    src_sd = read_source("snapeditor.py")

    img = QImage(1800, 1100, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.resize(1140, 760)
    ed.show()
    app.processEvents()

    # AQ1 布局顺序：三组共 13 个按钮（VA55.0 最前加「打开」），组间 2 条分隔线
    lay = ed._top_dock.layout()
    order, seps = [], 0
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if w is None:
            continue
        hit = [k for k, b in ed._top_buttons.items() if b is w]
        if hit:
            order.append(hit[0])
        else:
            seps += 1
    expect = ["open", "copy", "save", "pin", "ocr", "cw", "ccw",
              "flip_h", "flip_v", "zoom_in", "zoom_out", "zoom_actual", "zoom_fit"]
    ok_aq1 = order == expect and seps == 2
    record("AQ1 顶部13个按钮按三组平铺 + 2条分隔线", ok_aq1,
           f"order={order} seps={seps}")

    # AQ2 全部同款 38×38 纯图标；下拉按钮与两个下拉菜单方法已删除
    ok_aq2 = (
        all(b.width() == 38 and b.height() == 38 and not b.text()
            and not b.icon().isNull() and b.parent() is ed._top_dock
            for b in ed._top_buttons.values())
        and not hasattr(ed, "btn_transform") and not hasattr(ed, "zoom_pill")
        and "def _show_transform_menu" not in src_ed
        and "def _show_view_menu" not in src_ed
    )
    record("AQ2 12按钮大小/风格一致，下拉已移除", ok_aq2,
           f"sizes={sorted({(b.width(), b.height()) for b in ed._top_buttons.values()})}")

    # AQ3 左右/上下镜像金色 PRO；顺旋/逆旋/放缩四键保持基础
    pro = {k: ed._top_buttons[k].property("pro") for k in expect}
    ok_aq3 = (
        pro == {"open": False, "copy": False, "save": False, "pin": True,
                "ocr": True, "cw": False, "ccw": False, "flip_h": True,
                "flip_v": True, "zoom_in": False, "zoom_out": False,
                "zoom_actual": False, "zoom_fit": False}
        and "#e8a33d" in ed._top_buttons["flip_h"].styleSheet()
        and "#e8a33d" in ed._top_buttons["flip_v"].styleSheet()
    )
    record("AQ3 镜像2键金色PRO，旋转/放缩非PRO", ok_aq3, f"pro={pro}")

    # AQ4 「适应窗口」命令真的触发重绘（v45 前算完新比例不 update，画面不动）
    cv = ed.canvas
    counter = {"n": 0}

    class _Watch(QWidget):
        def eventFilter(self, obj, ev):  # noqa: N802
            if ev.type() == QEvent.Paint:
                counter["n"] += 1
            return False

    watch = _Watch()
    cv.installEventFilter(watch)
    cv.zoom_in()
    app.processEvents()
    counter["n"] = 0
    ed._top_buttons["zoom_fit"].click()
    app.processEvents()
    ok_aq4 = counter["n"] > 0 and abs(cv.view_scale - cv._fit_scale) < 1e-6
    record("AQ4 适应窗口命令触发重绘且回到整图装下", ok_aq4,
           f"paints={counter['n']} scale={cv.view_scale:.3f} fit={cv._fit_scale:.3f}")

    # AQ5 先「实际大小 1:1」再「适应窗口」也能收回来（整图完整可见、不溢出）
    cv.zoom_actual()
    app.processEvents()
    big = cv.view_scale
    ed._top_buttons["zoom_fit"].click()
    app.processEvents()
    fits = (
        cv.view_scale < big
        and cv.off_x >= 0 and cv.off_y >= 0
        and cv.off_x + cv.base.width() * cv.view_scale <= cv.width() + 1
        and cv.off_y + cv.base.height() * cv.view_scale <= cv.height() + 1
    )
    record("AQ5 实际大小后适应窗口整图完整可见", fits,
           f"actual={big:.2f} fit={cv.view_scale:.2f} off=({cv.off_x:.0f},{cv.off_y:.0f})")

    # AQ6 镜像图标三角跟随墨色（旧代码写死近白 → 金底上只剩一条虚线）
    def _ink(btn) -> int:
        pm = btn.grab().toImage()
        return sum(1 for y in range(pm.height()) for x in range(pm.width())
                   if pm.pixelColor(x, y).alpha() > 0
                   and pm.pixelColor(x, y).red() < 200)

    ink_h, ink_v = _ink(ed._top_buttons["flip_h"]), _ink(ed._top_buttons["flip_v"])
    ok_aq6 = ink_h >= 45 and ink_v >= 45 and "QColor(245, 247, 250, alpha)" not in src_sd
    record("AQ6 镜像图标在金底上可见（墨色跟随）", ok_aq6,
           f"ink=({ink_h},{ink_v})")

    ed.hide()
    ed.deleteLater()
    app.processEvents()


def test_v46_scroll_stitch_robustness() -> None:
    """Stage AR  v46：网页长截图抗中断。

    用户反馈「截网页还是会经常中断」。根因（用仿真定位）：
      · 模板取自帧中部（第 86~206 行），要重叠 >= 206 行才可能匹配 —— 520px
        高的窗口单帧最多滚约 314px，而浏览器一滚常是 300~400px，一过线必失配；
      · new_start（重叠行数）被当成「新增行数」用，「重叠很少＝滚过头」于是被
        误判成「几乎没动」，连续 3 帧就假报「到底」；
      · 失配后继续往下滚，漏掉的内容越滚越远，永远补不回；
      · 网页 sticky 顶栏压在模板上，导致整段对不上。
    """
    import numpy as np
    from PIL import Image

    import snapback as sb

    app = QApplication.instance()

    rng = np.random.default_rng(11)
    # 尺寸按真实窗口取（约 900×520 的客户区），小窗口下模板会矮到几行、
    # 列带也窄，属于另一种边界，不是这次要覆盖的场景。
    H, W, PAGE = 520, 900, 2600
    base = rng.integers(0, 255, (PAGE, W)).astype(np.float32)
    page = (base * 0.5 + np.roll(base, 1, axis=1) * 0.25
            + np.roll(base, -1, axis=1) * 0.25)
    for y in range(0, PAGE, 70):
        page[y + 6:y + 30, 60:W - 60] *= 0.25
    page = np.clip(page, 0, 255).astype(np.uint8)

    def run(*, step_px: int = 80, swallow=(), popup=(), fixed_header: int = 0,
            per_frame: int = 0):
        """用假抓屏 / 假滚轮驱动真实 stitch_scroll，回读拼接质量。"""
        state = {"pos": 0, "n": 0}

        def fake_grab(_rect):
            state["n"] += 1
            f = page[state["pos"]: state["pos"] + H].copy()
            if fixed_header:
                f[:fixed_header] = page[:fixed_header]
            if state["n"] in popup:
                f[:] = 30
            return Image.fromarray(np.stack([f] * 3, -1))

        def fake_wheel(n):
            if state["n"] in swallow:      # 滚轮被吞：焦点进了 iframe 之类
                return
            # per_frame 模拟 scroll-snap：无论滚几格都吸附整整一屏
            delta = per_frame or abs(n) * step_px
            state["pos"] = min(PAGE - H, state["pos"] + delta)

        names = ("grab_region", "_send_mouse_wheel", "get_cursor_pos",
                 "set_cursor_pos", "find_floating_overlays", "is_key_pressed")
        orig = {n: getattr(sb, n) for n in names}
        sb.grab_region, sb._send_mouse_wheel = fake_grab, fake_wheel
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: None
        sb.find_floating_overlays = lambda r: []
        sb.is_key_pressed = lambda vk: False
        try:
            img, st = sb.stitch_scroll(
                sb.ScreenRect(0, 0, W, H), settle_seconds=0, retry_settle=0,
                hide_overlays=False, bottom_guard=0, max_frames=120,
            )
        finally:
            for n, v in orig.items():
                setattr(sb, n, v)
        arr = np.array(img)
        if fixed_header:                   # 长图顶部保留一次 sticky 顶栏
            arr = arr[fixed_header:]
        ref = page[fixed_header: fixed_header + arr.shape[0]]
        n = min(arr.shape[0], ref.shape[0])
        diff = float(np.abs(arr[:n].astype(int)
                            - np.stack([ref[:n]] * 3, -1).astype(int)).mean())
        return arr.shape[0], st, diff

    # AR1 逐行差改 75 分位：平坦页面上 1~2 行错位也能分出来
    page3 = np.stack([page] * 3, -1)
    acc1, fr1 = page3[:600].copy(), page3[380:780].copy()
    d_ok = sb.overlap_row_diff(acc1, fr1, 380)
    d_off = sb.overlap_row_diff(acc1, fr1, 378)
    top1, _ = sb.find_vertical_overlap(acc1, fr1, search_rows=700)
    ok_ar1 = d_ok <= 0.5 and d_off > d_ok and top1 == 380
    record("AR1 逐行差用 p75，2 行错位可辨且定位精确", ok_ar1,
           f"diff(380)={d_ok:.2f} diff(378)={d_off:.2f} top={top1}")

    # AR2 多模板带：单帧滚 500px（重叠只剩 100 行）仍能定位；旧参数必失手
    acc2, fr2 = page3[:700].copy(), page3[600:1120].copy()
    rows2 = min(72, max(40, H // 10))
    offs2 = [0, int(0.12 * (H - rows2)), int(0.25 * (H - rows2))]
    top2, sc2 = sb.find_vertical_overlap(
        acc2, fr2, search_rows=700, template_rows=rows2,
        template_offset=0, template_offsets=offs2,
    )
    top_old, _sc_old = sb.find_vertical_overlap(
        acc2, fr2, search_rows=700, template_rows=100, template_offset=67,
    )
    ok_ar2 = top2 == 600 and sc2 > 0.9 and top_old != 600
    record("AR2 多模板带可容忍半屏以上滚动（旧单模板失效）", ok_ar2,
           f"新 top={top2} score={sc2:.3f}；旧 top={top_old}")

    # AR3 每帧滚整整一屏（零重叠）不再假报「到底」，整页还原
    h3, st3, diff3 = run(per_frame=H)         # 每帧吸附整整一屏：零重叠
    ok_ar3 = h3 == PAGE and diff3 < 0.5 and st3["stop_reason"] == "reached-bottom"
    record("AR3 整屏步进（零重叠）不中断且整页还原", ok_ar3,
           f"高={h3}/{PAGE} 差={diff3:.3f} 结束={st3['stop_reason']} "
           f"降级={st3['degraded']}")

    # AR4 大步长（接近一整屏）也能连续拼接
    h4, st4, diff4 = run(step_px=100)         # 每帧 300px，重叠只剩 220
    ok_ar4 = h4 == PAGE and diff4 < 0.5
    record("AR4 大步长连续拼接无错位", ok_ar4,
           f"高={h4}/{PAGE} 差={diff4:.3f} 过头={st4['overshoots']}")

    # AR5 滚轮被吞几帧后恢复：不判到底、不加降级
    h5, st5, diff5 = run(step_px=80, swallow={5, 6, 7})
    ok_ar5 = h5 == PAGE and diff5 < 0.5 and st5["degraded"] == 0
    record("AR5 滚轮连续被吞后自动恢复", ok_ar5,
           f"高={h5}/{PAGE} 差={diff5:.3f} 重试={st5['retries']} 降级={st5['degraded']}")

    # AR6 中途整屏弹窗：原地重抓而不是继续往下滚，长图不缺内容
    h6, st6, diff6 = run(step_px=80, popup={6})
    ok_ar6 = h6 == PAGE and diff6 < 0.5 and st6["degraded"] == 0
    record("AR6 中途整屏弹窗后不丢内容", ok_ar6,
           f"高={h6}/{PAGE} 差={diff6:.3f} 重试={st6['retries']}")

    # AR7 固定顶栏检测：只量真正不动的行，页面没滚动时不误判
    prev7, cur7 = page[:400].copy(), page[100:500].copy()
    cur7[:80] = prev7[:80]
    fixed7 = sb.detect_top_fixed(prev7, cur7)
    still7 = sb.detect_top_fixed(prev7, prev7.copy())
    h8, st8, diff8 = run(step_px=80, fixed_header=80)
    ok_ar7 = (
        fixed7 == 80 and still7 == 0
        # 长图 = 顶栏一次(80) + 内容(PAGE-80)；比对时已去掉顶栏那 80 行
        and st8["fixed_top"] == 80 and h8 == PAGE - 80 and diff8 < 0.5
    )
    record("AR7 固定顶栏高度检测 + 只保留一次", ok_ar7,
           f"detect={fixed7} still={still7} 内容={h8}/{PAGE - 80} 差={diff8:.3f}")

    # AR8 源码标记，防止后续改回旧实现
    from pathlib import Path as _Path
    src_sb = _Path("snapback.py").read_text(encoding="utf-8")
    ok_ar8 = (
        "np.percentile(rows, 75)" in src_sb
        and "template_offsets" in src_sb
        and "detect_top_fixed" in src_sb
        and 'stats["degraded"]' in src_sb
        and "new_start > content_h + 2" in src_sb
    )
    record("AR8 抗中断实现标记齐全", ok_ar8, f"marks={ok_ar8}")


def test_v47_default_split_rows() -> None:
    """Stage AS：v47 命令面板「左启动 / 右定默认」拆分（设计稿 J）。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import QApplication

    import i18n
    from hotkeys import CAPTURE_MODES, Hotkey
    from snapui import MainWindow, make_icon
    from ui_theme import PICK_W

    print("\n--- Stage AS: v47 默认方式拆分行 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_ui = Path(__file__).with_name("snapui.py").read_text(encoding="utf-8")

    tmp = TemporaryDirectory(prefix="snaptool-as-")
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()
    panel = mw._panel

    # AS1 三种方式各切成左右两块：整行仍是按钮，行尾多出 78px 窄条
    ok_as1 = (
        set(panel._pickers) == set(CAPTURE_MODES)
        and all(pk.width() == PICK_W and pk.height() == 44
                and pk.parent() is panel._rows[f"mode_{m}"]
                for m, pk in panel._pickers.items())
        # 窄条贴在行尾：右侧只留 12px 内边距
        and all(pk.geometry().right() == panel._rows[f"mode_{m}"].width() - 13
                for m, pk in panel._pickers.items())
    )
    record("AS1 三行各拆成整行 + 78px 行尾窄条", ok_as1,
           f"宽={[pk.width() for pk in panel._pickers.values()]}")

    # AS2 左半边只截图（不改默认），右半边只定默认（不截图）
    caps: list = []
    modes: list = []
    mw.capture_requested.connect(lambda m: caps.append(m))
    mw.mode_changed.connect(lambda m: modes.append(m))
    panel._rows["mode_window"].click()
    left_only = caps == ["window"] and not modes and mw._mode == "rect"
    panel._pickers["window"].click()
    right_only = caps == ["window"] and modes == ["window"] and mw._mode == "window"
    record("AS2 左侧立刻截图 / 右侧只设默认", left_only and right_only,
           f"caps={caps} modes={modes} mode={mw._mode}")

    # AS3 同一时刻只有一行高亮 + 只有它那条窄条是选中态
    hl = [m for m in CAPTURE_MODES if panel._rows[f"mode_{m}"]._highlight]
    sel = [m for m, pk in panel._pickers.items() if pk.is_selected()]
    panel._pickers["fullscreen"].click()
    app.processEvents()
    hl2 = [m for m in CAPTURE_MODES if panel._rows[f"mode_{m}"]._highlight]
    sel2 = [m for m, pk in panel._pickers.items() if pk.is_selected()]
    ok_as3 = (hl == ["window"] and sel == ["window"]
              and hl2 == ["fullscreen"] and sel2 == ["fullscreen"])
    record("AS3 高亮与选中态独占且一起移动", ok_as3,
           f"{hl}/{sel} -> {hl2}/{sel2}")

    # AS4 左列 7 行（VA55.0 加「打开图片」）、右列 6 行；滚动长截图不分栏，右侧只留箭头
    left_keys = ("mode_rect", "mode_window", "mode_fullscreen", "long_capture",
                 "open_image", "ocr", "pin_clipboard")
    right_keys = ("hotkey", "pin_hotkey", "language", "pen_smooth",
                  "help_help", "about")
    gone = [k for k in ("dir", "default_mode", "help_cli", "upgrade")
            if k in panel._rows]
    long_row = panel._rows["long_capture"]
    ok_as4 = (
        all(k in panel._rows for k in left_keys + right_keys)
        and len(panel._rows) == 13 and not gone
        and long_row.picker() is None
        and not long_row.key_label.isHidden()
        and not long_row.key_label.pixmap().isNull()
    )
    record("AS4 左7右6行、删掉3行、长截图只留箭头", ok_as4,
           f"rows={len(panel._rows)} gone={gone} arrow={not long_row.key_label.pixmap().isNull()}")

    # AS5 「默认方式」列标题正对下方窄条（中心对齐）
    lbl = panel._lbl_pick
    dxs = []
    for m, pk in panel._pickers.items():
        cx_pk = pk.mapTo(mw, QPoint(0, 0)).x() + pk.width() / 2
        cx_lb = lbl.mapTo(mw, QPoint(0, 0)).x() + lbl.width() / 2
        dxs.append(abs(cx_pk - cx_lb))
    ok_as5 = max(dxs) <= 2 and lbl.width() == PICK_W and lbl.text() == "默认方式"
    record("AS5 「默认方式」列标题与窄条对齐", ok_as5,
           f"偏差={max(dxs):.1f} 标题={lbl.text()!r}")

    # AS6 换语言不撑破：面板宽度夹在 600~700，说明文字用省略号而不是硬切
    widths = {}
    for code in ("zh_CN", "en", "ja", "de"):
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        panel.retranslate_ui()          # 显式刷新，不依赖信号时序
        app.processEvents()
        widths[code] = panel.card.minimumWidth()
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    panel.retranslate_ui()
    from ui_theme import ElideLabel
    src_ui_theme = Path(__file__).with_name("ui_theme.py").read_text(encoding="utf-8")
    ok_as6 = (
        all(560 <= w <= 700 for w in widths.values())   # 有下限也有上限，不撑破屏幕
        and isinstance(panel._rows["long_capture"].desc_label, ElideLabel)
        and "ElideRight" in src_ui_theme
    )
    record("AS6 多语言面板宽度受控 + 说明文字省略", ok_as6, f"宽度={widths}")

    # AS7 面板里不再有“默认截图模式”“打开保存目录”“命令行参数”三行
    dead_text = ("默认截图模式", "打开保存目录", "命令行参数")
    titles = [r.title_label.text() for r in panel._rows.values()]
    ok_as7 = (not [x for x in titles if x in dead_text]
              and not {"dir", "default_mode", "help_cli"} & set(panel._rows))
    record("AS7 面板不再出现被移除的三行", ok_as7,
           f"残留标题={[x for x in titles if x in dead_text]}")

    mw.close()
    mw.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v48_about_cleanup() -> None:
    """Stage AT  「关于」去掉技术栈 / 第三方许可，改由随包文本文件承载。"""
    from pathlib import Path

    import i18n
    from i18n_docs import about_html

    # AT1 关于正文（8 语言）不再出现技术栈与许可证字样
    banned = (
        "技术栈", "技術棧", "技術:", "기술:", "Built with", "Technologies :",
        "Technik:", "Tecnología:",
        "第三方组件许可", "Third-party license", "第三方ライセンス",
        "서드파티 라이선스", "Licences tierces", "Drittanbieter-Lizenzen",
        "Licencias de terceros",
        "LGPL", "Apache-2.0", "ONNX Runtime", "PySide6",
    )
    bad = []
    for code in i18n.LANGS:
        html = about_html(code)
        hit = [w for w in banned if w in html]
        if hit:
            bad.append(f"{code}:{hit[:2]}")
    record("AT1 关于 8 语言不再含技术栈/许可", not bad, f"命中={bad[:2]}")

    # AT2 许可声明改由随包文本文件承载，关键组件与条款齐全
    lic = Path(__file__).with_name("THIRD-PARTY-LICENSES.txt")
    txt = lic.read_text(encoding="utf-8") if lic.is_file() else ""
    need = ("Python 3.13", "PySide6", "LGPL-3.0", "RapidOCR", "OpenCV",
            "Apache-2.0", "ONNX Runtime", "MIT", "_internal/")
    missing = [w for w in need if w not in txt]
    ok_at2 = lic.is_file() and len(txt) > 1200 and not missing
    # LGPL 合规要点：说明动态链接、可自行替换库文件
    ok_at2 = ok_at2 and ("可自行替换" in txt or "replace" in txt)
    record("AT2 随包许可文件齐全（含 LGPL 可替换说明）", ok_at2,
           f"缺失={missing} 字节={len(txt)}")

    # AT3 打包配置把它收进发行版，并在发行目录根部再放一份
    spec = Path(__file__).with_name("SnapTool.spec").read_text(encoding="utf-8")
    ok_at3 = ("('THIRD-PARTY-LICENSES.txt', '.')" in spec
              and "DISTPATH" in spec
              and "THIRD-PARTY-LICENSES.txt', _dst" in spec)
    record("AT3 打包配置随包分发许可文件", ok_at3,
           f"datas={'THIRD-PARTY-LICENSES.txt' in spec}")


def test_v51_long_capture_restore_scroll() -> None:
    """Stage AU  恢复 v48 滚动 + 去掉确定按钮 + 提示结束方式 + 保留标注。"""
    from pathlib import Path

    import numpy as np
    import snapback as sb
    from PIL import Image

    import snap as snapmod

    app = QApplication.instance() or QApplication(sys.argv)

    # AU1 控制条无确定按钮，提示写明三种结束方式
    bar = snapmod.BusyBar()
    no_btn = (not hasattr(bar, "finish_btn")
              and not hasattr(bar, "finish_clicked"))
    hint = bar.hint.text()
    hint_ok = ("右键" in hint and "Esc" in hint and "滚到底" in hint)
    record("AU1 控制条无确定键且提示三种结束方式", no_btn and hint_ok,
           f"no_btn={no_btn} hint={hint}")

    # AU2 恢复 v48：拼接时每帧锁定光标、结束写回起点
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}
    calls: dict = {"wheels": 0, "cursor": 0, "pos": []}
    try:
        frame = np.full((60, 60, 3), 120, dtype=np.uint8)
        sb.grab_region = lambda _r: Image.fromarray(frame)
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        sb._send_mouse_wheel = lambda n: calls.__setitem__(
            "wheels", calls["wheels"] + 1)
        sb.get_cursor_pos = lambda: (9999, 9999)
        def fake_set(x, y):
            calls["cursor"] += 1
            calls["pos"].append((x, y))
        sb.set_cursor_pos = fake_set
        _, st = sb.stitch_scroll(
            sb.ScreenRect(100, 200, 600, 400), settle_seconds=0,
            max_frames=3, hide_overlays=False, bottom_guard=0,
        )
        # 每帧滚轮前锁到选区右侧滚动条 (x≈690)；结束写回起点 (9999,9999)
        locked = [p for p in calls["pos"] if p != (9999, 9999)]
        ok_au2 = (calls["wheels"] >= 1 and len(locked) >= calls["wheels"]
                  and st["cursor_restored"]
                  and calls["pos"][-1] == (9999, 9999)
                  and all(680 <= p[0] <= 695 for p in locked))
    finally:
        for n, v in orig.items():
            setattr(sb, n, v)
    record("AU2 恢复每帧锁定光标到滚动条、结束写回起点", ok_au2,
           f"wheels={calls['wheels']} locked={len(locked)} "
           f"first={calls['pos'][:2]} last={calls['pos'][-1:]}")

    # AU3 源码接线：v49/v50 的"不抢光标 + 跟鼠标走"痕迹全部清除
    src_snap = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    src_back = Path(__file__).with_name("snapback.py").read_text(encoding="utf-8")
    ok_au3 = (
        "self._open_editor(qimg, [])" in src_snap        # 保留标注
        and "PreviewWindow(qimg" not in src_snap
        and "place_bar_outside(" in src_snap
        and "place_bar_near_cursor" not in src_snap
        and "bar_exclude_rect" not in src_snap
        and "finish_clicked" not in src_snap
        and "finish_btn" not in src_snap
        and "set_cursor_pos(cx, cy)" in src_back          # 恢复滚动核心
        and "set_cursor_pos(*saved_cursor)" in src_back
        and "cursor_parked" not in src_back
        and "def cursor_in_exclude(" not in src_back
    )
    record("AU3 恢复 v48 滚动核心、清除跟鼠标走痕迹、保留标注", ok_au3,
           f"scroll_core={'set_cursor_pos(cx, cy)' in src_back} "
           f"editor={'self._open_editor(qimg, [])' in src_snap}")

    # AU4 右键 / Esc 结束仍有效（ScrollControl 语义不变）
    st = {"r": False, "pos": (9999, 9999)}
    sb.get_cursor_pos = lambda: st["pos"]
    orig_left = sb.is_key_pressed
    sb.is_key_pressed = lambda vk: bool(st["r"]) and vk == sb.VK_RBUTTON
    try:
        c = sb.ScrollControl()
        c.poll()
        st["r"] = True
        c.poll()
        ok_au4 = c.should_stop() and c.stop_reason == "user-right-click"
    finally:
        sb.is_key_pressed = orig_left
    record("AU4 右键结束仍有效", ok_au4, f"reason={c.stop_reason}")


def test_v511_version_in_about() -> None:
    """Stage AV  「关于」窗口显示软件版本号（8 语言）。"""
    from i18n import LANGS, placeholders
    from i18n_docs import about_html
    from snapui import ABOUT_HTML, APP_VERSION

    record("AV1 版本号常量为 VA56.1", APP_VERSION == "VA56.1", APP_VERSION)
    record("AV2 简中关于正文含版本号",
           f"版本：{APP_VERSION}" in ABOUT_HTML, APP_VERSION)

    bad = [code for code in LANGS if APP_VERSION not in about_html(code)]
    record("AV3 八语言关于正文均含版本号", not bad, f"缺失={bad}")

    row = __import__("i18n_data")._ROWS.get("版本：{version}", ())
    same = len(row) == len(LANGS) and len({frozenset(placeholders(x)) for x in row}) == 1
    record("AV4 版本号标签 8 语言占位符一致", same, f"占位符行数={len(row)}")


def test_v521_recording_settings() -> None:
    """Stage AW：V52.1 录屏热键可改 / GIF 导出 / 取消弹窗 / 头部隐藏。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    import recording_settings as rs
    from hotkeys import Hotkey, HotkeyDialog
    from recording_ui import RecordPanel
    from snapui import MainWindow, make_icon

    print("\n--- Stage AW: V52.1 录屏设置升级 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-aw-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        # AW1 录屏热键默认 F9、可持久化、非法值回退
        hk = rs.load_rec_hotkey()
        ok_aw1 = (hk.mods == 0 and hk.vk == 0x78 and hk.label() == "F9")
        custom = Hotkey(0x0002, 0x52)  # Ctrl+R
        rs.save_rec_hotkey(custom)
        ok_aw1 = ok_aw1 and rs.load_rec_hotkey() == custom
        record("AW1 录屏热键默认 F9 且可持久化", ok_aw1,
               f"default={hk.label()} saved={rs.load_rec_hotkey().label()}")

        # AW2 Export format 默认 MP4、GIF 可持久化、非法值回退
        fmt = rs.load_export_format()
        rs.save_export_format("GIF")
        ok_aw2 = (fmt == "MP4" and rs.load_export_format() == "GIF")
        record("AW2 导出格式默认 MP4 且 GIF 可持久化", ok_aw2,
               f"default={fmt} saved={rs.load_export_format()}")

        # AW3 改键对话框允许 F1~F12 单键（录屏热键 F9 场景）
        dlg = HotkeyDialog(Hotkey(0, 0x78), None, allow_bare=True)
        ok_aw3 = dlg._valid(Hotkey(0, 0x78)) and dlg._valid(Hotkey(0, 0x70))
        dlg2 = HotkeyDialog(Hotkey(0, 0x78), None)
        ok_aw3 = ok_aw3 and not dlg2._valid(Hotkey(0, 0x78))
        record("AW3 改键框 allow_bare 才允许 F 单键", ok_aw3,
               f"bare={dlg._valid(Hotkey(0,0x78))} strict={dlg2._valid(Hotkey(0,0x78))}")

        # AW4 GIF 转换函数存在且可被导入（真实转码另做端到端验证）
        from recorder.video import convert_mp4_to_gif
        ok_aw4 = callable(convert_mp4_to_gif)
        record("AW4 GIF 转换函数可用", ok_aw4, f"callable={ok_aw4}")

        # AW5 录屏面板有导出格式行、热键行可点发信号、头部隐藏
        rp = RecordPanel()
        hits: list = []
        rp.hotkey_requested.connect(lambda: hits.append("hk"))
        rp._rows["hotkey"].click()
        ok_aw5 = (
            hasattr(rp, "_row_format")
            and rp._row_format.current_text() in ("MP4", "GIF")
            and bool(hits)
            and rp._title.isHidden()
        )
        record("AW5 录屏面板新行与头部隐藏", ok_aw5,
               f"fmt={rp._row_format.current_text() if hasattr(rp,'_row_format') else None} hits={hits}")

        # AW6 主窗口截图页头部隐藏但控件保留（兼容自测/托盘）
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
        ok_aw6 = (
            mw._panel._logo.isHidden()
            and mw._panel._title.isHidden()
            and mw._panel._btn_quit.isHidden()
            and hasattr(mw, "record_hotkey_requested")
        )
        record("AW6 两页头部隐藏且控件保留", ok_aw6,
               f"logo_hidden={mw._panel._logo.isHidden()} has_sig={hasattr(mw,'record_hotkey_requested')}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v522_shot_start_and_dir_dialog() -> None:
    """Stage AX：V52.2 截图页「开始截图」按钮 + 保存位置对话框防卡死。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication
    from hotkeys import Hotkey
    from snapui import MainWindow, make_icon

    print("\n--- Stage AX: V52.2 开始截图按钮 / 保存位置防卡死 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-ax-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        mw = MainWindow(make_icon(), Hotkey(), "window", Path(tmp.name))
        btn = getattr(mw._panel, "_btn_start_shot", None)

        # AX1 截图页底部按钮存在、文案带热键、高度与录屏按钮一致
        ok_ax1 = (
            btn is not None
            and not btn.isHidden()
            and "开始截图" in btn.text()
            and Hotkey().label() in btn.text()
            and btn.height() == mw._record_panel._btn_start.height()
        )
        record("AX1 截图页底部「开始截图」按钮就绪", ok_ax1,
               f"text={btn.text() if btn else None}")

        # AX2 点击按当前默认方式发截图信号
        hits: list[str] = []
        mw.capture_requested.connect(lambda m: hits.append(m))
        btn.click()
        ok_ax2 = hits == ["window"]
        record("AX2 开始截图按默认方式触发", ok_ax2, f"hits={hits}")

        # AX3 截图热键变化后按钮文案同步
        hk = Hotkey(0x0002, 0x52)  # Ctrl + R
        mw.set_hotkey(hk)
        ok_ax3 = hk.label() in btn.text()
        record("AX3 截图热键改动同步按钮文案", ok_ax3, f"text={btn.text()}")

        # AX4 保存位置对话框有目录容错与异常兜底（V52.3 起原生优先、MTA 回退）
        src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
        start = src.find("def _choose_record_dir")
        end = src.find("\n    def ", start + 10)
        body = src[start:end] if start >= 0 else ""
        ok_ax4 = (
            "ShowDirsOnly" in body
            and "os.path.isdir" in body
            and "except Exception" in body
            and 'None, t("选择录屏保存位置")' in body
        )
        record("AX4 保存位置对话框有容错与异常兜底", ok_ax4,
               f"body_len={len(body)}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v523_help_browser_and_native_dialog() -> None:
    """Stage AY：V52.3 说明改用浏览器打开 + 保存位置优先原生对话框。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    import i18n_docs
    from snapui import MainWindow  # noqa: F401 —— 确保 UI 模块可导入

    print("\n--- Stage AY: V52.3 浏览器帮助 / 原生保存位置 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-ay-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        # AY1 浏览器版帮助 HTML 结构完整
        html = i18n_docs.help_page_html("help")
        ok_ay1 = (
            'charset="utf-8"' in html
            and "viewport" in html
            and "<title>" in html
            and "<h2>" in html
            and html.count("<h2>") >= 11
        )
        record("AY1 浏览器版帮助含 charset/title/正文", ok_ay1,
               f"len={len(html)} h2={html.count('<h2>')}")

        # AY2 7 种非简中语言都能生成浏览器版
        bad = [c for c in ("zh_TW", "en", "ja", "ko", "fr", "de", "es")
               if "<title>" not in i18n_docs.help_page_html("help", c)]
        record("AY2 七语言帮助均可生成浏览器版", not bad, f"缺失={bad}")

        # AY3 落盘为 UTF-8 且内容完整（模拟 _open_help_in_browser 写文件）
        path = Path(tmp.name) / "help" / "help.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        text = path.read_text(encoding="utf-8")
        ok_ay3 = ('charset="utf-8"' in text and "<h2>" in text and text == html)
        record("AY3 帮助 HTML 落盘 UTF-8 可读", ok_ay3,
               f"bytes={path.stat().st_size}")

        # AY4 使用说明走浏览器、不再弹内置窗口
        src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
        ok_ay4 = (
            "def _open_help_in_browser" in src
            and "QDesktopServices.openUrl" in src
            and "self._open_help_in_browser(topic" in src
            and "self._help_window = HelpWindow()" not in src
        )
        record("AY4 使用说明改用浏览器打开", ok_ay4, f"ok={ok_ay4}")

        # AY5 保存位置改为 COM 原生 IFileOpenDialog（V52.4），Qt 只做兜底
        start = src.find("def _choose_record_dir")
        end = src.find("\n    def ", start + 10)
        body = src[start:end] if start >= 0 else ""
        ok_ay5 = (
            "from folder_picker import pick_folder" in body
            and 'pick_folder(t("选择录屏保存位置")' in body
            and "DontUseNativeDialog" in body          # 仅兜底分支
            and "os.path.isdir" in body
        )
        record("AY5 保存位置优先原生 COM 对话框", ok_ay5,
               f"body_len={len(body)}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v524_native_folder_picker() -> None:
    """Stage AZ：V52.4 保存位置改用 COM IFileOpenDialog 现代选择文件夹窗口。"""
    from pathlib import Path

    import folder_picker

    print("\n--- Stage AZ: V52.4 原生选择文件夹（IFileOpenDialog） ---")

    # AZ1 模块导出 pick_folder / available
    ok_az1 = (
        callable(getattr(folder_picker, "pick_folder", None))
        and callable(getattr(folder_picker, "available", None))
    )
    record("AZ1 folder_picker 提供 pick_folder/available", ok_az1, "ok" if ok_az1 else "缺失")

    # AZ2 关键常量与 CLSID 正确（FOS_PICKFOLDERS 才只选文件夹）
    ok_az2 = (
        folder_picker.FOS_PICKFOLDERS == 0x20
        and folder_picker.FOS_FORCEFILESYSTEM == 0x40
        and folder_picker.SIGDN_FILESYSPATH == 0x80058000
        and folder_picker._CLSID_FILE_OPEN_DIALOG.upper()
        == "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
        and folder_picker._IID_FILE_OPEN_DIALOG.upper()
        == "{D57C7288-D4AD-4768-BE02-9D969532D960}"
    )
    record("AZ2 FOS_PICKFOLDERS 与 CLSID/IID 正确", ok_az2, "ok" if ok_az2 else "常量不符")

    # AZ3 原生对话框对象可创建（只创建不弹窗）
    ok_az3 = folder_picker.available()
    record("AZ3 原生 IFileOpenDialog 可创建", ok_az3, "available" if ok_az3 else "不可用")

    # AZ4 纯 ctypes 实现，不引入 comtypes / pywin32 依赖
    mod_src = Path(__file__).with_name("folder_picker.py").read_text(encoding="utf-8")
    ok_az4 = (
        "import comtypes" not in mod_src
        and "import win32com" not in mod_src
        and "ctypes" in mod_src
        and "FOS_PICKFOLDERS" in mod_src
        and "RPC_E_CHANGED_MODE" in mod_src
    )
    record("AZ4 纯 ctypes 实现且带 MTA 兜底", ok_az4, f"len={len(mod_src)}")

    # AZ5 主程序接入原生选择器，旧探针移除
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok_az5 = (
        "_native_shell_dialog_safe" not in snap_src
        and "from folder_picker import pick_folder" in snap_src
        and "main_window.isVisible()" in snap_src
    )
    record("AZ5 主程序接入原生选择器并移除旧探针", ok_az5, "ok" if ok_az5 else "未接入")


def test_v525_cursor_and_open_folder() -> None:
    """Stage BA：V52.5 鼠标指针真正画进视频 + 录屏页「打开文件夹」。"""
    from pathlib import Path

    import numpy as np
    from PySide6.QtWidgets import QApplication

    import cursor_overlay
    import i18n
    import i18n_docs
    from recording_ui import RecordPanel

    print("\n--- Stage BA: V52.5 鼠标指针 / 打开文件夹 ---")

    # BA1 录制核心接收 show_cursor 并逐帧叠加
    v_src = (Path(__file__).with_name("recorder") / "video.py").read_text(encoding="utf-8")
    ok_ba1 = (
        "show_cursor: bool = False" in v_src
        and "from cursor_overlay import overlay_cursor" in v_src
        and "if self.show_cursor:" in v_src
        and "overlay_cursor(" in v_src
    )
    record("BA1 录制核心支持 show_cursor 并叠加", ok_ba1, f"len={len(v_src)}")

    # BA2 面板开关真的传给了录制核心
    f_src = Path(__file__).with_name("recording_flow.py").read_text(encoding="utf-8")
    ok_ba2 = 'show_cursor=bool(settings.get("cursor", False))' in f_src
    record("BA2 面板鼠标开关传入录制线程", ok_ba2, "ok" if ok_ba2 else "未传参")

    # BA3 注入假光标验证 RGBA 合成（不依赖真实鼠标位置）
    original = cursor_overlay.load_cursor
    total = 0
    try:
        patch = np.zeros((4, 4, 4), dtype=np.uint8)
        patch[:, :, :3] = 255
        patch[:, :, 3] = 255
        cursor_overlay.load_cursor = lambda: (10, 10, 0, 0, patch)
        frame = np.zeros((40, 40, 3), dtype=np.uint8)
        out = cursor_overlay.overlay_cursor(frame, 0, 0, 40, 40)
        total = int(out.sum())
        ok_ba3 = out is frame and total > 0 and int(out[10:14, 10:14].sum()) > 0
    finally:
        cursor_overlay.load_cursor = original
    record("BA3 光标像素合成到视频帧", ok_ba3, f"sum={total}")

    # BA4 录屏页有「打开文件夹」入口，主程序接了信号
    app = QApplication.instance() or QApplication(sys.argv)
    panel = RecordPanel()
    ui_src = Path(__file__).with_name("recording_ui.py").read_text(encoding="utf-8")
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok_ba4 = (
        "dir_open_requested = Signal()" in ui_src
        and "open_dir" in panel._rows
        and "dir_open_requested.connect(self._open_record_dir)" in snap_src
        and "def _open_record_dir" in snap_src
        and "QDesktopServices.openUrl" in snap_src
    )
    record("BA4 打开文件夹入口已接入", ok_ba4, f"rows={len(panel._rows)}")

    # BA5 八语言帮助都提到「打开文件夹」
    keywords = {
        "zh_CN": "打开文件夹", "zh_TW": "開啟資料夾", "en": "Open Folder",
        "ja": "フォルダーを開く", "ko": "폴더 열기", "fr": "Ouvrir le dossier",
        "de": "Ordner öffnen", "es": "Abrir carpeta",
    }
    bad = [code for code, word in keywords.items()
           if word not in i18n_docs.help_html(code)]
    record("BA5 八语言帮助含打开文件夹说明", not bad, f"缺失={bad}")

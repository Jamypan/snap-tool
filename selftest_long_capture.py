# -*- coding: utf-8 -*-
"""长截图与 v19/v20 质量回归。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_long_capture、test_long_capture_v17、test_mosaic_style_panel、test_v19_features、test_v20_long_capture_quality
"""
from __future__ import annotations

from selftest_common import (
    sys, QEvent, QPoint, QRect, Qt, QColor,
    QImage, QMouseEvent, QPainter, QApplication, Overlay, Shape,
    Canvas, EditorWindow, record, make_image,
)




def test_long_capture() -> None:
    """Stage P  独立「滚动长截图」命令：入口 → 框选 → 确定 → 直接拼接。"""
    import inspect
    import re
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import snap as snapmod
    from PySide6.QtWidgets import QApplication, QPushButton

    from hotkeys import Hotkey
    from i18n_docs import about_html, help_html
    from snapui import ABOUT_HTML, HELP_HTML, MainWindow, make_icon

    app = QApplication.instance() or QApplication(sys.argv)

    # P1 主窗口信号 / 菜单动作 / 按钮都在，且点击真能发出信号
    with TemporaryDirectory(prefix="snaptool-p-") as tmp:
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp))
        fired: list = []
        mw.long_capture_requested.connect(lambda: fired.append(1))
        has_signal = hasattr(mw, "long_capture_requested")
        a_long = mw._actions.get("long_capture")
        b_long = mw.findChild(QPushButton, "long")
        has_menu = a_long is not None and "滚动" in a_long.text()
        has_btn = b_long is not None and "滚动" in b_long.text()
        if a_long is not None:
            a_long.trigger()
        if b_long is not None:
            b_long.click()
        ok_p1 = has_signal and has_menu and has_btn and len(fired) == 2
        record("P1 主窗口信号/菜单/按钮三处入口齐备且可用", ok_p1,
               f"signal={has_signal} menu={has_menu} btn={has_btn} fired={len(fired)}")

        # P2 切换 8 种语言，按钮与菜单文案即时刷新且英文无中文残留
        bad_lang, cjk_bad = [], []
        for code in i18n.LANGS:
            i18n.LANG.set_preference(code, persist=False)
            app.processEvents()
            btn_text = b_long.text() if b_long is not None else ""
            menu_text = a_long.text() if a_long is not None else ""
            if not (btn_text and menu_text and menu_text in btn_text):
                bad_lang.append(code)
            if code == "en" and re.search(r"[\u4e00-\u9fff]", btn_text + menu_text):
                cjk_bad.append(btn_text)
        ok_p2 = not bad_lang and not cjk_bad
        record("P2 8 语言按钮/菜单即时刷新且英文无残留", ok_p2,
               f"异常语言={bad_lang} 英文残留={cjk_bad[:1]}")
        i18n.LANG.set_preference("zh_CN", persist=False)
        app.processEvents()
        mw.close()

    # P3 Overlay.set_long_mode：强制 rect、清窗口探测、切「确定」提示
    base = make_image(400, 200)
    ov = Overlay(base, dpr=2.0)
    ov.resize(200, 100)
    ov.set_capture_mode("window", lambda p: None)
    ov.set_long_mode(True)
    tip_key = ov.toolbar._tip_keys.get("action:确定")
    ok_p3 = (
        ov.long_mode and ov.capture_mode == "rect"
        and ov._window_picker is None and ov._mode == "idle"
        and tip_key == "开始滚动拼接 (Enter)"
        and ov.toolbar._actions["确定"].toolTip()
        == i18n.LANG.translate("开始滚动拼接 (Enter)")
    )
    record("P3 set_long_mode 强制 rect 并切换确定提示", ok_p3,
           f"mode={ov.capture_mode} tip_key={tip_key}")
    ov.close()

    # P4 长截图模式 _confirm：发 long_shot（逻辑坐标），不发 to_editor
    ov2 = Overlay(base, dpr=2.0)
    ov2.resize(200, 100)
    ov2.set_long_mode(True)
    ov2.sel = QRect(30, 20, 60, 40)
    ov2._mode = "editing"
    got_long, got_editor = [], []
    ov2.long_shot.connect(lambda r: got_long.append(QRect(r)))
    ov2.to_editor.connect(lambda b, sh: got_editor.append(1))
    ov2._confirm()
    ok_p4 = (
        len(got_long) == 1 and not got_editor
        and got_long[0] == QRect(30, 20, 60, 40)
    )
    record("P4 长截图确定发 long_shot 且逻辑坐标不变", ok_p4,
           f"long={len(got_long)} rect={got_long[0] if got_long else None} editor={len(got_editor)}")

    # 过小的选区不应触发拼接
    ov2b = Overlay(base, dpr=2.0)
    ov2b.resize(200, 100)
    ov2b.set_long_mode(True)
    ov2b.sel = QRect(10, 10, 3, 3)
    tiny: list = []
    ov2b.long_shot.connect(lambda r: tiny.append(1))
    ov2b._confirm()
    record("P4b 过小选区不启动拼接", not tiny, f"emitted={len(tiny)}")
    ov2.close(); ov2b.close()

    # P5 普通模式仍走 to_editor（回归）
    ov3 = Overlay(base, dpr=2.0)
    ov3.resize(200, 100)
    ov3.sel = QRect(30, 20, 60, 40)
    ov3._mode = "editing"
    norm_long, norm_editor = [], []
    ov3.long_shot.connect(lambda r: norm_long.append(1))
    ov3.to_editor.connect(lambda b, sh: norm_editor.append(b))
    ov3._confirm()
    ok_p5 = len(norm_editor) == 1 and not norm_long and norm_editor[0].size() == QRect(60, 40, 120, 80).size()
    record("P5 普通截图仍进编辑器（不回归）", ok_p5,
           f"editor={len(norm_editor)} long={len(norm_long)}")
    ov3.close()

    # P6 语言切换后「确定」提示仍用长截图 key
    ov4 = Overlay(base, dpr=2.0)
    ov4.set_long_mode(True)
    i18n.LANG.set_preference("en", persist=False)
    app.processEvents()
    en_tip = ov4.toolbar._actions["确定"].toolTip()
    ok_p6 = en_tip == "Start stitching (Enter)"
    record("P6 语言切换后确定提示仍按长截图文案", ok_p6, f"en={en_tip!r}")
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    ov4.close()

    # P7 局部逻辑选区 → 屏幕物理矩形（原点可为负、DPR 可为分数）
    r1 = snapmod.overlay_rect_to_screen(QRect(30, 20, 60, 40), QPoint(0, 0), 2.0)
    r2 = snapmod.overlay_rect_to_screen(QRect(30, 20, 60, 40), QPoint(-1920, 100), 1.5)
    ok_p7 = (
        (r1.x, r1.y, r1.w, r1.h) == (60, 40, 120, 80)
        and (r2.x, r2.y, r2.w, r2.h) == (-2835, 180, 90, 60)
    )
    record("P7 坐标换算含虚拟屏原点与 DPR", ok_p7,
           f"r1={(r1.x, r1.y, r1.w, r1.h)} r2={(r2.x, r2.y, r2.w, r2.h)}")

    # P8 start_long_capture 走 window + long_mode；busy / overlay 时不再启动
    holder = snapmod.App.__new__(snapmod.App)
    holder.overlay = None
    holder.busy = None
    calls: list = []
    holder._begin_capture = lambda mode, long_mode: calls.append((mode, long_mode))
    holder.start_long_capture()
    holder.overlay = object()
    holder.start_long_capture()
    holder.overlay = None
    holder.busy = object()
    holder.start_long_capture()
    ok_p8 = calls == [("window", True)]
    record("P8 start_long_capture 走 window+长截图且忙时不重入", ok_p8,
           f"calls={calls}")

    # P9 拼接期间不恢复自有窗口，结束后恢复
    holder2 = snapmod.App.__new__(snapmod.App)
    holder2._ocr_busy = True
    holder2.overlay = None
    restored: list = []
    holder2._restore_own_windows = lambda: restored.append(1)
    holder2._close_overlay(restore=False)
    no_restore = (not restored) and (holder2._ocr_busy is False)
    holder2._close_overlay()
    ok_p9 = no_restore and len(restored) == 1
    record("P9 拼接期间保持隐藏、结束统一恢复", ok_p9,
           f"no_restore={no_restore} restored={len(restored)}")

    # P10 App 已连接主窗口信号 / 托盘动作 / 语言刷新覆盖
    src_init = inspect.getsource(snapmod.App.__init__)
    src_retr = inspect.getsource(snapmod.App._retranslate_tray)
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    ok_p10 = (
        "long_capture_requested.connect(self.start_long_capture)" in src_init
        and 'self._tray_actions["long_capture"]' in src_init
        and '("long_capture", "滚动长截图…")' in src_retr
        and "_close_overlay(restore=False)" in src_long
        and "_restore_own_windows()" in src_long
        and "overlay_rect_to_screen(logical_rect, origin, dpr)" in src_long
    )
    record("P10 信号/托盘/坐标/窗口恢复均已接线", ok_p10,
           f"init={src_init.count('long_capture')} retr={src_retr.count('long_capture')}")

    # P11 关于 8 语言简介 + 邮箱，且无旧简介
    old_words = ("模仿微信", "与微信无关", "不涉及任何逆向")
    bad_about = []
    for code in i18n.LANGS:
        html = about_html(code)
        if ("mailto:283096251@qq.com" not in html
                or any(w in html for w in old_words)
                or "滚动" not in html and "Scroll" not in html and "スクロール" not in html
                and "스크롤" not in html and "défilante" not in html
                and "Scroll-" not in html and "Captura larga" not in html
                and "捲動" not in html):
            bad_about.append(code)
    ok_p11 = (
        "一个自制功能强大的Windows桌面截图软件。" in ABOUT_HTML
        and not bad_about
        and not any(w in ABOUT_HTML for w in old_words)
    )
    record("P11 关于 8 语言简介已替换且邮箱保留", ok_p11,
           f"异常语言={bad_about}")

    # P12 帮助 8 语言均为 11 节，且不再描述旧的工具条入口
    bad_help = []
    for code in i18n.LANGS:
        html = help_html(code)
        if (html.count("<h2>") != 12       # v34 贴图 + v52 录屏 + v53 授权
                or "9." not in html
                or "工具条「长截图」" in html):
            bad_help.append(code)
    ok_p12 = HELP_HTML.count("<h2>") == 12 and not bad_help
    record("P12 帮助 8 语言均含独立长截图章节且无旧入口", ok_p12,
           f"异常语言={bad_help} zh_h2={HELP_HTML.count('<h2>')}")

    # P13 集成：_begin_capture 真的给新建的 Overlay 打开长截图模式。
    # 用假抓屏 / 假虚拟屏 / 假托盘，避免依赖真实桌面与系统托盘。
    from unittest.mock import MagicMock

    from PIL import Image

    holder3 = snapmod.App.__new__(snapmod.App)
    holder3.app = app
    holder3.tray = MagicMock()
    holder3.overlay = None
    holder3.busy = None
    holder3.preview = None
    holder3.editor = None
    holder3._help_window = None
    holder3._about_box = None
    holder3._workers = []
    holder3._hidden_windows = []
    holder3._ocr_busy = False
    holder3.save_dir = Path(".")
    holder3._hide_own_windows = lambda: None
    holder3._hide_visible_own_windows = lambda: None
    holder3._restore_own_windows = lambda: None
    holder3.main_window = MagicMock()

    orig_grab = snapmod.snapback.grab_all_screens
    orig_vscreen = snapmod.snapback.virtual_screen
    snapmod.snapback.grab_all_screens = lambda: Image.new("RGB", (200, 100), (30, 60, 90))
    snapmod.snapback.virtual_screen = lambda: snapmod.snapback.ScreenRect(-100, -20, 200, 100)
    try:
        holder3._begin_capture("window", True)
        ov_p13 = holder3.overlay
        ok_p13 = (
            ov_p13 is not None and ov_p13.long_mode
            and ov_p13.capture_mode == "window"
            and ov_p13._window_picker is not None
            and ov_p13._mode == "picking"
            and ov_p13.toolbar._tip_keys.get("action:确定") == "开始滚动拼接 (Enter)"
            and holder3._capture_origin is not None
        )
        record("P13 _begin_capture 长截图模式端到端生效（窗口探测）", ok_p13,
               f"overlay={ov_p13 is not None} long_mode={getattr(ov_p13, 'long_mode', None)} "
               f"mode={getattr(ov_p13, 'capture_mode', None)} "
               f"origin={getattr(holder3, '_capture_origin', None)}")
    finally:
        snapmod.snapback.grab_all_screens = orig_grab
        snapmod.snapback.virtual_screen = orig_vscreen
        if holder3.overlay is not None:
            holder3.overlay.close()
            holder3.overlay = None

    # 恢复语言偏好，避免影响后续 / 真实配置
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()


def test_long_capture_v17() -> None:
    """Stage Q  选窗口式滚动长截图：左键暂停/继续、右键或打勾结束、到底自动结束。"""
    import time
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import snap as snapmod
    import numpy as np
    from PIL import Image
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QKeyEvent, QMouseEvent
    from PySide6.QtWidgets import QApplication, QPushButton

    from hotkeys import Hotkey
    from i18n_docs import help_html
    from snapui import HELP_HTML, MainWindow, make_icon

    app = QApplication.instance() or QApplication(sys.argv)
    sb = snapmod.snapback

    def press(widget, button, x=50, y=50) -> None:
        ev = QMouseEvent(
            QEvent.MouseButtonPress, QPointF(x, y), QPointF(x, y),
            button, button, Qt.NoModifier,
        )
        widget.mousePressEvent(ev)

    # ---------------- Q1~Q6  ScrollControl 按键边沿与暂停语义 ----------------
    orig_key, orig_pos = sb.is_key_pressed, sb.get_cursor_pos
    state = {"l": False, "r": False, "pos": (9999, 9999)}
    sb.is_key_pressed = lambda vk: state["l"] if vk == sb.VK_LBUTTON else state["r"]
    sb.get_cursor_pos = lambda: state["pos"]
    try:
        c = sb.ScrollControl()
        c.poll()                      # 建立基线
        state["l"] = True; c.poll()  # 上升沿 → 暂停
        paused1 = c.paused
        c.poll()                      # 按住不放，不重复切换
        paused2 = c.paused
        state["l"] = False; c.poll()
        state["l"] = True; c.poll()  # 再按 → 继续
        paused3 = c.paused
        record("Q1 左键按下沿切换暂停/继续且按住不重复触发",
               paused1 and paused2 and not paused3,
               f"pause={paused1} hold={paused2} resume={not paused3}")

        c2 = sb.ScrollControl()
        c2.poll()
        state["r"] = True; c2.poll()
        record("Q2 右键按下沿结束且原因正确",
               c2.should_stop() and c2.stop_reason == "user-right-click",
               f"reason={c2.stop_reason}")
        state["r"] = False

        c3 = sb.ScrollControl()
        c3.request_stop("user-right-click")
        c3.request_stop("other")
        record("Q3 右键结束且 request_stop 幂等",
               c3.should_stop() and c3.stop_reason == "user-right-click",
               f"reason={c3.stop_reason}")

        c4 = sb.ScrollControl(exclude_rect=sb.ScreenRect(0, 0, 100, 100))
        state["pos"], state["l"], state["r"] = (50, 50), False, False
        c4.poll()
        state["l"] = True; c4.poll(); state["l"] = False; c4.poll()
        state["r"] = True; c4.poll(); state["r"] = False
        filtered = (not c4.paused) and (not c4.should_stop())
        state["pos"] = (300, 300)
        state["l"] = True; c4.poll(); state["l"] = False
        record("Q4 点在控制条上不触发暂停/结束，移出后正常生效",
               filtered and c4.paused, f"filtered={filtered} after={c4.paused}")

        state["l"], state["r"], state["pos"] = True, False, (9999, 9999)
        c5 = sb.ScrollControl()
        c5.poll()                     # baseline = 左键仍按住
        ignored = not c5.paused
        state["l"] = False; c5.poll()
        state["l"] = True; c5.poll()
        record("Q5 选窗口时仍按住的左键被忽略，下一次点击才暂停",
               ignored and c5.paused, f"baseline_ignored={ignored} next={c5.paused}")
        state["l"] = False

        c6 = sb.ScrollControl()
        t0 = time.monotonic(); c6.wait_while_paused(); quick = time.monotonic() - t0 < 0.1
        c6._paused = True
        c6.request_stop("user-confirm")
        t0 = time.monotonic(); c6.wait_while_paused(); quick2 = time.monotonic() - t0 < 0.1
        record("Q6 wait_while_paused 未暂停 / 已结束时立即返回", quick and quick2,
               f"quick={quick} stopped={quick2}")
    finally:
        sb.is_key_pressed, sb.get_cursor_pos = orig_key, orig_pos

    # ---------------- Q7~Q8  stitch_scroll 集成（假抓屏 / 假滚轮） ----------------
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}
    frame = np.full((40, 60, 3), 180, dtype=np.uint8)
    holder = {"grabs": 0, "wheels": 0, "before": 0, "after": 0, "paused_grabs": []}
    ctrl = sb.ScrollControl()
    changes: list = []
    ctrl.set_on_change(lambda: changes.append(ctrl.snapshot()))
    ticks = {"n": 0}
    # 每次 poll 读两次按键（左、右）；首轮还额外读两次建立基线
    seq = [
        (False, False),  # baseline
        (True, False),   # 左键按下 → 暂停
        (True, False),   # 按住
        (False, False),  # 松开
        (True, False),   # 再按 → 继续
        (False, False),
        (False, True),   # 右键 → 结束
    ]

    def scripted_key(vk: int) -> bool:
        ticks["n"] += 1
        idx = min((ticks["n"] - 1) // 2, len(seq) - 1)
        return seq[idx][0] if vk == sb.VK_LBUTTON else seq[idx][1]

    def fake_grab(_rect):
        holder["grabs"] += 1
        holder["paused_grabs"].append(ctrl.paused)
        return Image.fromarray(frame)

    def bump_before(): holder["before"] += 1
    def bump_after(): holder["after"] += 1

    try:
        sb.grab_region = fake_grab
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        sb._send_mouse_wheel = lambda n: holder.__setitem__("wheels", holder["wheels"] + 1)
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: None
        sb.is_key_pressed = scripted_key
        img, stats = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 40),
            settle_seconds=0,
            control=ctrl,
            on_before_grab=bump_before,
            on_after_grab=bump_after,
            hide_overlays=False, bottom_guard=0,
        )
        had_pause = any(s[0] and not s[1] for s in changes)   # 真正进入过暂停
        had_resume = any(not s[0] and not s[1] for s in changes)
        ok_q7 = (
            not any(holder["paused_grabs"])       # 抓帧时绝不处于暂停
            and had_pause and had_resume           # 左键暂停 / 再点继续
            and ctrl.should_stop()
            and stats["stop_reason"] == "user-right-click"
            and stats["frames"] == holder["grabs"] >= 1   # 结束后没有多抓一帧
            and holder["wheels"] <= holder["grabs"]
            and holder["before"] == holder["after"] == holder["grabs"]
            and img.height >= 40
        )
        record("Q7 暂停期间不抓帧、左键继续、右键结束且隐藏钩子成对调用", ok_q7,
               f"grabs={holder['grabs']} wheels={holder['wheels']} "
               f"before={holder['before']} after={holder['after']} "
               f"pause={had_pause} resume={had_resume} "
               f"reason={stats['stop_reason']} paused_grabs={holder['paused_grabs']}")

        # Q8 滚到底：新增行连续 3 帧都几乎为 0 才判到底（v19 抗误判）
        holder.update(grabs=0, wheels=0, before=0, after=0)
        sb.find_vertical_overlap = lambda a, b, **kw: (max(0, a.shape[0] - 10), 0.99)
        img2, stats2 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 40),
            settle_seconds=0,
            on_before_grab=bump_before,
            on_after_grab=bump_after,
            hide_overlays=False, bottom_guard=0,
        )
        ok_q8 = (
            stats2["stop_reason"] == "reached-bottom"
            and holder["grabs"] == 5          # 首帧 + 3 帧确认 + 1 次大步长复核
            and holder["before"] == holder["after"] == 5
            and img2.height == 40
            and stats2["retries"] == 3
        )
        record("Q8 滚到底自动结束且抓帧钩子成对调用", ok_q8,
               f"reason={stats2['stop_reason']} grabs={holder['grabs']} "
               f"hooks={holder['before']}/{holder['after']}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)
        sb.is_key_pressed = orig_key

    # ---------------- Q9~Q10  控制条几何 ----------------
    screen = QRect(0, 0, 1920, 1080)
    sel = QRect(300, 200, 800, 600)
    pos = snapmod.place_bar_outside(sel, screen, 510, 72)
    ok_place = (
        pos is not None and screen.contains(pos) and not pos.intersects(sel)
    )
    full = snapmod.place_bar_outside(QRect(0, 0, 1920, 1080), screen, 510, 72) is None
    neg_screen = QRect(-1920, 0, 3840, 1080)
    neg_sel = QRect(-1800, 100, 1600, 800)
    pos2 = snapmod.place_bar_outside(neg_sel, neg_screen, 510, 72)
    ok_neg = pos2 is not None and neg_screen.contains(pos2) and not pos2.intersects(neg_sel)
    record("Q9 控制条避开窗口、全屏返回 None、负原点多显示器可用",
           ok_place and full and ok_neg,
           f"normal={ok_place} fullscreen_no_place={full} negative_origin={ok_neg}")

    bar_q = snapmod.BusyBar()
    bar_q.move(100, 50)
    br = snapmod.bar_screen_rect(bar_q, 2.0)
    ok_q10 = (br.x, br.y, br.w, br.h) == (200, 100, 800, 144)
    record("Q10 bar_screen_rect 按 DPR 换算物理矩形", ok_q10,
           f"{(br.x, br.y, br.w, br.h)}")

    # ---------------- Q11~Q12  Overlay 选窗口即启动 ----------------
    base = make_image(400, 200)
    picker = lambda p: (QRect(20, 20, 120, 80), "测试窗口")
    ov_q = Overlay(base, dpr=1.0)
    ov_q.resize(400, 200)
    ov_q.set_long_mode(True, picker)
    mode_ok = (
        ov_q.long_mode and ov_q.capture_mode == "window"
        and ov_q._mode == "picking" and ov_q._window_picker is not None
    )
    got_q, got_editor_q = [], []
    ov_q.long_shot.connect(lambda r: got_q.append(QRect(r)))
    ov_q.to_editor.connect(lambda b, sh: got_editor_q.append(1))
    press(ov_q, Qt.LeftButton, 50, 50)
    ok_q11 = (
        mode_ok and len(got_q) == 1 and got_q[0] == QRect(20, 20, 120, 80)
        and not got_editor_q and ov_q.sel is None and ov_q._mode == "picking"
    )
    record("Q11 单击窗口直接发 long_shot 且不进编辑态", ok_q11,
           f"mode={ov_q.capture_mode} long={len(got_q)} "
           f"rect={got_q[0] if got_q else None} editor={len(got_editor_q)}")

    ov_q2 = Overlay(base, dpr=1.0)
    ov_q2.resize(400, 200)
    ov_q2.set_long_mode(True, picker)
    ov_q2._hover_rect = QRect(30, 30, 100, 70)
    enter_got, cancelled = [], []
    ov_q2.long_shot.connect(lambda r: enter_got.append(QRect(r)))
    ov_q2.cancelled.connect(lambda: cancelled.append(1))
    ov_q2.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    ov_q3 = Overlay(base, dpr=1.0)
    ov_q3.resize(400, 200)
    ov_q3.set_long_mode(True, picker)
    cancelled3 = []
    ov_q3.cancelled.connect(lambda: cancelled3.append(1))
    press(ov_q3, Qt.RightButton)
    record("Q12 Enter 直接启动、右键取消",
           len(enter_got) == 1 and len(cancelled) == 0 and len(cancelled3) == 1,
           f"enter={len(enter_got)} right_cancel={len(cancelled3)}")

    # ---------------- Q13  客户区取窗口 ----------------
    holder_app = snapmod.App.__new__(snapmod.App)
    ov_pick = Overlay(base, dpr=1.0)
    ov_pick.resize(400, 200)
    ov_pick.move(-100, -20)
    holder_app.overlay = ov_pick
    orig_win = sb.window_rect_at
    sb.window_rect_at = lambda x, y: sb.WindowInfo(
        sb.ScreenRect(0, 0, 400, 300), "T", 1,
        sb.ScreenRect(10, 30, 380, 260),
    )
    try:
        full_q = holder_app._pick_window(QPoint(50, 50))
        client_q = holder_app._pick_window(QPoint(50, 50), client=True)
    finally:
        sb.window_rect_at = orig_win
    ok_q13 = (
        full_q is not None and client_q is not None
        and client_q[0] != full_q[0]
        and client_q[0].x() > full_q[0].x()
        and client_q[0].width() < full_q[0].width()
    )
    record("Q13 _pick_window(client=True) 用客户区而非完整边框", ok_q13,
           f"full={full_q[0] if full_q else None} client={client_q[0] if client_q else None}")

    # ---------------- Q14  BusyBar 控制条 ----------------
    no_btn = (not hasattr(bar_q, "finish_btn")
              and not hasattr(bar_q, "finish_clicked"))
    hint_ok = ("右键" in bar_q.hint.text() and "Esc" in bar_q.hint.text())
    bar_q.set_paused(True)
    paused_text = "暂停" in bar_q.title.text()
    bar_q.set_paused(False)
    running_text = "正在" in bar_q.title.text()
    bar_q.update_text(3, 2400)
    detail_ok = "3" in bar_q.detail.text() and "2400" in bar_q.detail.text()
    bad_lang_q = []
    for code in i18n.LANGS:
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        if not (bar_q.hint.text() and bar_q.title.text()):
            bad_lang_q.append(code)
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    record("Q14 控制条无确定键、暂停状态、帧数、8 语言即时刷新",
           no_btn and hint_ok and paused_text and running_text and detail_ok and not bad_lang_q,
           f"no_btn={no_btn} hint={hint_ok} paused={paused_text} running={running_text} "
           f"detail={detail_ok} bad_lang={bad_lang_q}")

    # ---------------- Q15  8 语言帮助 / 词条 ----------------
    keywords = ("左键", "左鍵", "left-click", "左クリック", "왼쪽 클릭",
                "clic gauche", "Linksklick", "clic izquierdo")
    stale = ("工具条「长截图」", "Drag to select", "按住鼠标左键框选",
             "按住滑鼠左鍵框選", "Faites glisser pour choisir",
             "Mit Ziehen den scrollenden", "Arrastre para elegir")
    bad_help_q = []
    for code in i18n.LANGS:
        h = help_html(code) if code != "zh_CN" else HELP_HTML
        if (h.count("<h2>") != 12          # v34 贴图 + v52 录屏 + v53 授权
                or not any(k in h for k in keywords)
                or any(s in h for s in stale)):
            bad_help_q.append(code)
    new_keys = (
        "点击窗口后自动滚动拼接成长图",
        "单击选择要截长屏的窗口，自动向下滚屏    右键 / Esc 取消",
        "已暂停 · 左键继续", "已拼 {frames} 帧 · {height}px",
        "左键暂停 / 继续 · 右键或 Esc 结束 · 滚到底自动结束",
        "已滚动到底，长截图自动结束",
    )
    keys_ok = all(len(i18n.ROWS.get(k, ())) == 8 for k in new_keys)
    record("Q15 8 语言帮助描述新流程、无旧入口且新词条齐全",
           not bad_help_q and keys_ok,
           f"bad_help={bad_help_q} keys_ok={keys_ok}")

    # ---------------- Q16  Worker 接线 ----------------
    import inspect
    w = snapmod.StitchWorker(sb.ScreenRect(0, 0, 10, 10))
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    ok_q16 = (
        isinstance(w.control, sb.ScrollControl)
        and hasattr(w, "state_changed") and w.before_grab is None
        and "set_exclude_rect" in src_long
        and "make_bar_hook" in src_long
        and "place_bar_outside" in src_long
        and "finish_clicked" not in src_long
    )
    record("Q16 Worker 带控制器且隐藏钩子已接线、无确定按钮", ok_q16,
           f"control={type(w.control).__name__} hooks={w.before_grab is None}")

    # ---------------- Q17  主窗口副标题 ----------------
    with TemporaryDirectory(prefix="snaptool-q-") as tmp:
        mw_q = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp))
        b_long_q = mw_q.findChild(QPushButton, "long")
        zh_ok = (b_long_q is not None and "滚动" in b_long_q.text()
                 and "自动滚屏" in mw_q._panel._b_long.desc_label.text())
        i18n.LANG.set_preference("en", persist=False)
        app.processEvents()
        en_ok = (b_long_q is not None and b_long_q.text() == "Scrolling Capture…"
                 and "auto-scroll" in mw_q._panel._b_long.desc_label.text())
        i18n.LANG.set_preference("zh_CN", persist=False)
        app.processEvents()
        mw_q.close()
    record("Q17 主窗口长截图入口文案（标题+副标题）随语言刷新", zh_ok and en_ok,
           f"zh={zh_ok} en={en_ok}")

    for wgt in (ov_q, ov_q2, ov_q3, ov_pick, bar_q):
        wgt.close()
        wgt.deleteLater()
    app.processEvents()


def test_mosaic_style_panel() -> None:
    """Stage R：马赛克工具 / 马赛克标注都不弹样式面板，普通标注不回归。"""
    app = QApplication.instance()
    base = make_image(400, 300)

    def shown(panel) -> bool:
        # 离屏下父窗口未必可见，isVisible() 会连带返回 False；
        # isHidden() 只反映显式 show/hide，正好用来断言「弹出意图」。
        return not panel.isHidden()

    mos = Shape(kind="mosaic", rect=QRect(20, 20, 80, 60))
    rect = Shape(kind="rect", rect=QRect(120, 20, 80, 60))

    cv = Canvas(base, [], None)
    ov = Overlay(base, dpr=1.0)
    ov.sel = QRect(10, 10, 300, 200)

    # R1 允许判定：默认允许；马赛克工具 / 选中马赛克不允许；其它标注允许
    ok_r1 = cv._style_panel_allowed() and ov._style_panel_allowed()
    cv._set_tool("mosaic")
    ov._set_tool("mosaic")
    ok_r1 &= not cv._style_panel_allowed() and not ov._style_panel_allowed()
    cv._set_tool("select")
    ov._set_tool("select")
    cv._selected = ov._selected = mos
    ok_r1 &= not cv._style_panel_allowed() and not ov._style_panel_allowed()
    cv._selected = ov._selected = rect
    ok_r1 &= cv._style_panel_allowed() and ov._style_panel_allowed()
    record("R1 马赛克工具/标注被样式面板过滤，普通标注保留", ok_r1,
           f"canvas={cv._style_panel_allowed()} overlay={ov._style_panel_allowed()}")

    # R2 窗口编辑器：画完马赛克自动选中不弹，普通标注仍自动弹出
    cv._selected = None
    cv._on_select_changed()
    cv._selected = mos
    cv._on_select_changed()
    mos_hidden = cv.style_panel.isHidden()
    cv._selected = rect
    cv._on_select_changed()
    rect_shown = shown(cv.style_panel)
    record("R2 Canvas 马赛克自动选中不弹面板、矩形仍弹出", mos_hidden and rect_shown,
           f"mosaic_hidden={mos_hidden} rect_shown={rect_shown}")

    # R3 遮罩编辑器：同样的行为
    ov._selected = mos
    ov._on_select_changed()
    ov_mos_hidden = ov.style_panel.isHidden()
    ov._selected = rect
    ov._on_select_changed()
    ov_rect_shown = shown(ov.style_panel)
    record("R3 Overlay 马赛克自动选中不弹面板、矩形仍弹出",
           ov_mos_hidden and ov_rect_shown,
           f"mosaic_hidden={ov_mos_hidden} rect_shown={ov_rect_shown}")

    # R4 切到马赛克工具立刻收起已开面板；手动打开（菜单 / 工具条）也被拦住
    before = shown(cv.style_panel) and shown(ov.style_panel)
    cv._set_tool("mosaic")
    ov._set_tool("mosaic")
    after_tool = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._toggle_style_panel()
    ov._toggle_style_panel()
    after_toggle = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._selected = ov._selected = mos
    cv._set_tool("select")
    ov._set_tool("select")
    cv._toggle_style_panel()
    ov._toggle_style_panel()
    after_sel = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    record("R4 切工具收起面板 + 手动入口也被拦截",
           before and after_tool and after_toggle and after_sel,
           f"before={before} tool={after_tool} toggle={after_toggle} selected={after_sel}")

    # R5 取字结束恢复编辑态时，不会把面板重新弹回马赛克上
    cv._selected = ov._selected = mos
    cv._hide_ocr_panel()
    ov.hide_ocr_panel()
    hidden_mos = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._selected = ov._selected = rect
    cv._hide_ocr_panel()
    ov.hide_ocr_panel()
    shown_rect = shown(cv.style_panel) and shown(ov.style_panel)
    record("R5 OCR 恢复时马赛克不弹、普通标注仍弹", hidden_mos and shown_rect,
           f"mosaic_hidden={hidden_mos} rect_shown={shown_rect}")

    cv.close()
    ov.close()
    cv.deleteLater()
    ov.deleteLater()
    app.processEvents()


def test_v19_features() -> None:
    """Stage S：长截图抗中断 / 透明色与填充 alpha / 画布视图放缩。"""
    import numpy as np
    from PIL import Image

    import i18n
    import snap as snapmod
    import snapback as sb
    from snapeditor import StylePanel, _text_edit_color, draw_shape

    app = QApplication.instance()

    # ---------------- S1~S4 / S6  拼接抗中断（假抓屏、假滚轮） ----------------
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}

    def run(finder, *, frame_h: int = 200, max_frames: int = 5):
        frame = np.full((frame_h, 60, 3), 120, dtype=np.uint8)
        h = {"grabs": 0, "wheels": 0, "cursor": 0}

        def fake_grab(_rect):
            h["grabs"] += 1
            return Image.fromarray(frame)

        sb.grab_region = fake_grab
        sb.find_vertical_overlap = finder
        sb._send_mouse_wheel = lambda n: h.__setitem__("wheels", h["wheels"] + 1)
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: h.__setitem__("cursor", h["cursor"] + 1)
        img, stats = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, frame_h),
            settle_seconds=0, max_frames=max_frames,
            hide_overlays=False, bottom_guard=0,
        )
        return img, stats, h

    try:
        # S1 单帧低新增 → 重试确认，不会立刻 reached-bottom
        c1 = {"n": 0}

        def finder1(a, b, **kw):
            c1["n"] += 1
            return (a.shape[0] - (10 if c1["n"] == 1 else 100), 0.99)

        img1, st1, h1 = run(finder1, max_frames=5)
        ok_s1 = (st1["stop_reason"] != "reached-bottom" and st1["retries"] >= 1
                 and img1.height > 200 and st1["frames"] >= 4)
        record("S1 单帧几乎没动不会误判到底", ok_s1,
               f"reason={st1['stop_reason']} retries={st1['retries']} height={img1.height}")

        # S2 匹配失败先重试再继续
        c2 = {"n": 0}

        def finder2(a, b, **kw):
            c2["n"] += 1
            if c2["n"] <= 2:
                return (0, 0.1)
            return (a.shape[0] - 100, 0.99)

        img2, st2, h2 = run(finder2, max_frames=6)
        ok_s2 = (st2["retries"] == 2 and img2.height > 200
                 and st2["stop_reason"] not in ("match-failed", "no-overlap"))
        record("S2 匹配失败重试后继续拼接", ok_s2,
               f"reason={st2['stop_reason']} retries={st2['retries']} height={img2.height}")

        # S3 匹配失败时先分清「页面没动」和「页面在动但对不上」（v46）
        #   a) 画面完全没变 → 判到底，不无限重试
        img3, st3, h3 = run(lambda a, b, **kw: (0, 0.1), max_frames=8)
        ok_s3a = st3["stop_reason"] == "reached-bottom" and st3["degraded"] == 0
        #   b) 画面一直在变（弹窗 / 视频 / 整屏吸附）→ 降级继续，绝不中断
        rng3 = np.random.default_rng(3)
        sb.grab_region = lambda _r: Image.fromarray(
            rng3.integers(0, 255, (200, 60, 3), dtype=np.uint8)
        )
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.1)
        _, st3b = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 200), settle_seconds=0, max_frames=6,
            hide_overlays=False, bottom_guard=0,
        )
        ok_s3b = (
            st3b["stop_reason"] == "max-frames"      # 跑满帧数而不是中途断掉
            and st3b["degraded"] >= 1
            and st3b["stop_reason"] not in ("match-failed", "no-overlap")
        )
        record("S3 失配时区分「没动→到底」与「在动→降级继续」",
               ok_s3a and ok_s3b,
               f"still={st3['stop_reason']} moving={st3b['stop_reason']} "
               f"degraded={st3b['degraded']}")

        # S4 一次滚过头（重叠只剩 20 行）→ 自适应减小步长
        img4, st4, h4 = run(lambda a, b, **kw: (a.shape[0] - 20, 0.99),
                            frame_h=200, max_frames=4)
        ok_s4 = abs(st4["notches"]) < 3 and st4["stop_reason"] == "max-frames"
        record("S4 自适应减小滚轮步长", ok_s4,
               f"notches={st4['notches']} reason={st4['stop_reason']}")

        # S6 v51：恢复 v48 每帧锁定光标，保证滚轮发给目标窗口
        ok_s6 = h4["cursor"] >= h4["wheels"] >= 1
        record("S6 每帧滚轮前重新锁定光标、滚轮正常发出", ok_s6,
               f"cursor={h4['cursor']} wheels={h4['wheels']}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)

    # S5 模板偏移：frame[20:60] 对应 acc[120:160]，应换算出 frame 第 0 行 = acc 第 100 行
    rng = np.random.default_rng(7)
    acc = rng.integers(0, 256, (300, 60, 3), dtype=np.uint8)
    # v20：重叠区（frame 前 200 行）必须与 canvas 尾部一致，真实拼接里
    # 这两段本来就是同一块页面内容；后半段才是本次滚动新进画面的内容。
    fr = np.vstack([acc[100:300], rng.integers(0, 256, (120, 60, 3), dtype=np.uint8)])
    top5, score5 = sb.find_vertical_overlap(
        acc, fr, search_rows=300, template_rows=40, template_offset=20
    )
    ok_s5 = abs(top5 - 100) <= 2 and score5 > 0.9
    record("S5 模板偏移换算回 frame 第 0 行", ok_s5,
           f"top={top5} score={score5:.3f}")

    # S7 控制条显示匹配分数
    bar_s = snapmod.BusyBar()
    bar_s.update_text(3, 2400, 0.93)
    ok_s7 = "0.93" in bar_s.detail.text() and "3" in bar_s.detail.text()
    record("S7 控制条显示最近匹配分数", ok_s7, bar_s.detail.text())
    bar_s.close()
    bar_s.deleteLater()

    # ---------------- S8~S11  透明色 / 填充透明度 ----------------
    def draw_rect(color: QColor) -> QColor:
        img = QImage(100, 60, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor(255, 255, 255))
        p = QPainter(img)
        s = Shape(kind="rect")
        s.rect, s.color, s.width = QRect(20, 10, 50, 30), color, 3
        draw_shape(p, s, img, 1.0)
        p.end()
        return img.pixelColor(20, 25)

    clear = draw_rect(QColor("#00000000"))
    red = draw_rect(QColor("#ff0000"))
    ok_s8 = (clear.red() == 255 and clear.green() == 255 and clear.blue() == 255
             and red.red() > 200 and red.green() < 80)
    record("S8 透明线条不产生边框像素", ok_s8,
           f"transparent=({clear.red()},{clear.green()},{clear.blue()}) "
           f"red=({red.red()},{red.green()},{red.blue()})")

    sp_s = StylePanel(show_pen_arrows=True)
    defaults_s = {
        "color": QColor("#ff0000"), "width": 3, "line_style": "solid",
        "font_size": 18, "bg_color": None,
        "pen_arrow_start": False, "pen_arrow_end": False,
    }
    sp_s.set_state(Shape(kind="text", text="x", pos=QPoint(0, 0)), defaults_s)
    hidden_text = sp_s._transparent_btn.isHidden()
    sp_s.set_state(Shape(kind="rect", rect=QRect(0, 0, 10, 10)), defaults_s)
    ok_s9 = hidden_text and not sp_s._transparent_btn.isHidden()
    record("S9 文字隐藏透明色块、封闭图形显示", ok_s9,
           f"text_hidden={hidden_text} rect_hidden={sp_s._transparent_btn.isHidden()}")

    got_s: list = []
    sp_s.style_changed.connect(lambda d: got_s.append(d))
    sp_s.set_state(Shape(kind="rect", rect=QRect(0, 0, 10, 10),
                         fill_color=QColor("#40ff0000")), defaults_s)
    back_alpha = sp_s._fill_alpha_slider.value()
    sp_s._fill_alpha_slider.setValue(80)
    emitted = got_s[-1] if got_s else {}
    ok_s10 = back_alpha == 25 and emitted.get("fill_color") == "#ccff0000"
    record("S10 填充透明度回填与修改", ok_s10,
           f"back={back_alpha} emitted={emitted}")
    sp_s.close()
    sp_s.deleteLater()

    ok_s11 = (_text_edit_color(QColor("#00000000")) == "#ffffff"
              and _text_edit_color(QColor("#ff0000")) == "#ff0000")
    record("S11 文字编辑框对透明色兜底", ok_s11,
           _text_edit_color(QColor("#00000000")))

    # ---------------- S12~S15  画布视图放缩 ----------------
    cv_s = Canvas(make_image(1600, 900), [], None)
    cv_s.resize(1000, 680)
    cv_s._fit()
    anchor = QPoint(300, 250)
    before = cv_s._to_image(anchor)
    cv_s._set_view_scale(cv_s.view_scale * 2, anchor)
    composed = cv_s.compose()
    ok_s12 = (cv_s._to_image(anchor) == before
              and composed.width() == 1600 and composed.height() == 900)
    record("S12 锚点放缩且导出保持全分辨率", ok_s12,
           f"anchor={before.x()},{before.y()} -> {cv_s._to_image(anchor).x()},"
           f"{cv_s._to_image(anchor).y()} export={composed.width()}x{composed.height()}")

    ed_s = EditorWindow(make_image(160, 90), [], None)
    acts = [ed_s._actions[f"view{i}"] for i in range(4)]  # v39：视图下拉按钮的动作
    ok_menu = (len(acts) == 4 and all(a.text() for a in acts)
               and all(not a.shortcut().isEmpty() for a in acts))
    bad_lang_s = []
    for code in i18n.LANGS:
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        if not all(a.text() for a in acts):
            bad_lang_s.append(code)
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    ok_s13 = ok_menu and not bad_lang_s and "%" in ed_s.statusBar().currentMessage()
    record("S13 视图菜单 4 项 + 快捷键 + 8 语言 + 状态栏", ok_s13,
           f"menu={ok_menu} bad_lang={bad_lang_s} status={ed_s.statusBar().currentMessage()}")

    cv_e = ed_s.canvas
    s0 = cv_e.view_scale
    cv_e.zoom_in()
    s1 = cv_e.view_scale
    cv_e.zoom_out()
    s2 = cv_e.view_scale
    cv_e.zoom_actual()
    s3 = cv_e.view_scale
    cv_e.zoom_fit()
    s4 = cv_e.view_scale
    ok_s14 = (s1 > s0 and abs(s2 - s0) < 1e-6
              and abs(s3 - 1.0) < 1e-6 and abs(s4 - s0) < 1e-6)
    record("S14 放大/缩小/1:1/适应窗口倍率正确", ok_s14,
           f"{s0:.3f} -> {s1:.3f} -> {s2:.3f} -> {s3:.3f} -> {s4:.3f}")

    cv_e.zoom_in()
    cv_e.zoom_in()
    old_off = (cv_e.off_x, cv_e.off_y)
    p0 = QPoint(400, 300)
    cv_e.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, p0, p0, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    p1 = QPoint(460, 330)
    cv_e.mouseMoveEvent(QMouseEvent(
        QEvent.MouseMove, p1, p1, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    moved = (cv_e.off_x, cv_e.off_y) != old_off
    scale_kept = abs(cv_e.view_scale - s1 * 1.25) < 1e-6
    cv_e.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, p1, p1, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    ok_s15 = moved and scale_kept and cv_e._mode == "idle"
    record("S15 中键平移不改变显示比例", ok_s15,
           f"moved={moved} scale={cv_e.view_scale:.3f} mode={cv_e._mode}")

    for w in (cv_s, ed_s):
        w.close()
        w.deleteLater()
    app.processEvents()


def test_v20_long_capture_quality() -> None:
    """Stage T：长截图画质 —— 浮层清理 / 安全光标 / 抗干扰对齐。"""
    import numpy as np
    from PIL import Image

    import snapback as sb

    capture = sb.ScreenRect(100, 100, 1200, 800)

    # ---------------- T1~T2  浮层判定与非 Windows 降级 ----------------
    ime = sb.ScreenRect(1100, 700, 160, 40)
    main_win = sb.ScreenRect(100, 100, 1200, 800)
    away = sb.ScreenRect(3000, 3000, 120, 40)
    huge = sb.ScreenRect(100, 100, 1000, 700)
    core = "Windows.UI.Core.CoreWindow"
    ok_t1 = (
        sb._is_floating_overlay(capture, ime, core, "", "textinputhost.exe", 111, 999)
        and sb._is_floating_overlay(capture, ime, "tooltips_class32", "", "chrome.exe", 112, 999)
        and sb._is_floating_overlay(capture, ime, "X", "输入法候选", "sogouimebroker.exe", 113, 999)
        and sb._is_floating_overlay(capture, ime, "WeirdClass", "", "vendor.exe", 117, 999, sb.WS_EX_TOOLWINDOW)
        and not sb._is_floating_overlay(capture, ime, "OrdinaryWindow", "note", "app.exe", 118, 999, 0)
        and not sb._is_floating_overlay(capture, main_win, "Chrome_WidgetWin_1", "Bing", "chrome.exe", 114, 999)
        and not sb._is_floating_overlay(capture, away, core, "", "textinputhost.exe", 115, 999)
        and not sb._is_floating_overlay(capture, huge, core, "", "textinputhost.exe", 116, 999)
        and not sb._is_floating_overlay(capture, ime, core, "", "textinputhost.exe", 999, 999)
    )
    record("T1 只隐藏与选区相交的小浮层，主窗口/窗口外/本进程都排除", ok_t1,
           "ime/tooltip/toolwindow hit; main/away/huge/own excluded")

    orig_u32 = sb.user32
    try:
        sb.user32 = None
        no_win = sb.find_floating_overlays(capture) == []
        sb.hide_floating_overlays([1])
        sb.restore_floating_overlays([1])
    finally:
        sb.user32 = orig_u32
    record("T2 非 Windows 环境浮层处理静默降级", no_win, f"find={no_win}")

    # ---------------- T3~T4  隐藏/恢复、底部安全行、右侧光标 ----------------
    names = (
        "grab_region", "find_vertical_overlap", "_send_mouse_wheel",
        "get_cursor_pos", "set_cursor_pos", "find_floating_overlays",
        "hide_floating_overlays", "restore_floating_overlays",
    )
    orig = {n: getattr(sb, n) for n in names}
    seen: dict = {"hide": 0, "restore": 0, "rects": [], "cursor": []}
    blank = np.full((200, 60, 3), 120, dtype=np.uint8)

    try:
        sb.find_floating_overlays = lambda r: [101, 102]
        sb.hide_floating_overlays = lambda hs: seen.__setitem__("hide", seen["hide"] + 1)
        sb.restore_floating_overlays = lambda hs: seen.__setitem__(
            "restore", seen["restore"] + 1
        )
        sb.find_vertical_overlap = lambda a, b, **kw: (max(0, a.shape[0] - 60), 0.99)
        sb._send_mouse_wheel = lambda n: None
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: seen["cursor"].append((x, y))

        def fake_grab(r):
            seen["rects"].append(r)
            return Image.fromarray(blank)

        sb.grab_region = fake_grab
        img3, st3 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=2,
            hide_overlays=True, bottom_guard=24,
        )
        ok_t3 = (
            seen["hide"] >= 3 and seen["restore"] == 1
            and st3["overlays_hidden"] == 2
            and "align_diff" in st3 and "bottom_guard" in st3
        )
        record("T3 浮层每帧压住、结束恢复且统计字段齐全", ok_t3,
               f"hide={seen['hide']} restore={seen['restore']} stats={sorted(st3)}")

        # 抓帧抛异常时也必须恢复，否则输入法工具条会一直消失
        def boom(_r):
            raise RuntimeError("grab failed")

        sb.grab_region = boom
        try:
            sb.stitch_scroll(
                sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=1,
                hide_overlays=True, bottom_guard=0,
            )
        except RuntimeError:
            pass
        ok_t4 = seen["restore"] == 2
        record("T4 抓帧异常时浮层仍被恢复", ok_t4,
               f"restore={seen['restore']}")

        sb.grab_region = fake_grab
        seen["rects"].clear()
        seen["cursor"].clear()
        img5, st5 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=2,
            hide_overlays=False, bottom_guard=24,
        )
        guarded = [r for r in seen["rects"] if r.h == 216]
        # v51：恢复 v48——滚轮前把光标锁到右侧滚动条，结束写回起点
        ok_t5 = (
            len(guarded) == len(seen["rects"]) >= 1
            and st5["bottom_guard"] == 24
            and len(seen["cursor"]) >= 1
            and st5["cursor_restored"]
        )
        record("T5 捕获区底部预留安全行、光标锁右侧滚动条",
               ok_t5, f"rects={[r.h for r in seen['rects']]} "
                      f"set_cursor_calls={len(seen['cursor'])}")

        # T11 到底补尾：正常帧都用缩短的捕获区，最后一帧用完整 rect
        # v46：用 top=0（内容完全贴在画布末尾＝这一帧没滚动）来表达「到底」；
        # 旧断言用的 a.h-10 实际是「重叠 10 行」，语义上属于「几乎滚了整屏」。
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        seen["rects"].clear()
        img11, st11 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=6,
            hide_overlays=False, bottom_guard=24,
        )
        ok_t11 = (
            st11["stop_reason"] == "reached-bottom"
            and seen["rects"][-1].h == 240
            and any(r.h == 216 for r in seen["rects"][:-1])
        )
        record("T11 滚到底后补抓完整画面，长图不缺尾", ok_t11,
               f"reason={st11['stop_reason']} rects={[r.h for r in seen['rects']]}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)

    # ---------------- T6~T9  抗浮层对齐 ----------------
    rng = np.random.default_rng(3)
    page = rng.integers(0, 256, (500, 80, 3), dtype=np.uint8)

    def make_case(with_fake_peak: bool):
        acc = page[:300].copy()
        fr = np.vstack([
            page[200:300], rng.integers(0, 256, (100, 80, 3), dtype=np.uint8)
        ])
        if with_fake_peak:
            acc[60:100] = fr[30:70].copy()   # 相关系数更高但整体错位
        # 每帧固定在屏幕右下 / 左下的浮层（输入法工具条 / URL 提示条）
        white = np.full((18, 26, 3), 255, dtype=np.uint8)
        blue = np.full((14, 50, 3), 200, dtype=np.uint8)
        fr[-18:, -26:] = white
        fr[-14:, 0:50] = blue
        acc[-18:, -26:] = white
        acc[-14:, 0:50] = blue
        return acc, fr

    acc6, fr6 = make_case(False)
    top6, score6 = sb.find_vertical_overlap(
        acc6, fr6, search_rows=300, template_rows=40, template_offset=30
    )
    record("T6 带固定浮层仍能精确对齐（top≈200）",
           abs(top6 - 200) <= 2 and score6 > 0.9,
           f"top={top6} score={score6:.3f}")

    acc7, fr7 = make_case(True)
    top7, score7 = sb.find_vertical_overlap(
        acc7, fr7, search_rows=300, template_rows=40, template_offset=30
    )
    record("T7 假相关峰值被重叠区一致性验证纠正",
           abs(top7 - 200) <= 2 and score7 > 0.9,
           f"top={top7} score={score7:.3f}")

    d_ok = sb.overlap_row_diff(acc7, fr7, 200)
    d_bad = sb.overlap_row_diff(acc7, fr7, 197)
    record("T8 重叠区行差能分辨正确对齐与 3px 错位",
           d_ok < 5 and d_bad > d_ok + 5,
           f"correct={d_ok:.1f} shifted={d_bad:.1f}")

    same = np.zeros((100, 20, 3), dtype=np.uint8)
    record("T9 到底时重叠不足 8 行不误伤匹配分数",
           sb.overlap_row_diff(same, same, 95) == 0.0,
           f"diff={sb.overlap_row_diff(same, same, 95)}")

    # ---------------- T10  版本记录 ----------------
    from pathlib import Path
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    record("T10 README 已记录 v20 画质修复", "v20" in readme and "输入法" in readme,
           f"v20={'v20' in readme} ime={'输入法' in readme}")

# -*- coding: utf-8 -*-
"""v35~v42：窗口抓图、OCR 多行、布局与顶部按钮。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v35_window_capture_accuracy、test_v36_ocr_multiline_and_cursor、test_v37_pen_arrow_joint、test_v38_layout_redesign、test_v39_menu_buttons_and_panel_window、test_v40_icon_bar_round_text_and_table_copy、test_v41_top_style_dropdown_icons_and_wrapped_cells、test_v42_confirm_at_cursor_and_top_dock
"""
from __future__ import annotations

from selftest_common import (
    QPoint, Qt, QColor, QApplication, EditorWindow, record,
    make_image, mouse_event, read_source,
)




def test_v35_window_capture_accuracy() -> None:
    print("\n--- Stage AG: v35 窗口截图准确性修复 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect
    from PySide6.QtGui import QImage, QMouseEvent
    from PIL import Image

    import snapback as sb
    import snap as snapmod
    from snapeditor import Overlay

    base = make_image(320, 240)

    # AG1 类名黑名单：正常窗口放行，菜单/提示/任务栏/桌面/输入法一律拒绝
    deny_exact = [
        sb.is_pickable_window_class(c)
        for c in ("#32768", "tooltips_class32", "Shell_TrayWnd",
                  "Progman", "WorkerW")
    ]
    deny_sub = [
        sb.is_pickable_window_class(c)
        for c in ("IMEUI", "SogouIME", "CandidateList", "输入法窗口")
    ]
    ok_ag1 = (
        sb.is_pickable_window_class("Chrome_WidgetWin_1")
        and sb.is_pickable_window_class("")
        and not any(deny_exact) and not any(deny_sub)
    )
    record("AG1 窗口类名黑名单过滤", ok_ag1,
           f"allow={sb.is_pickable_window_class('Chrome_WidgetWin_1')} "
           f"deny_exact={deny_exact} deny_sub={deny_sub}")

    # AG2 Z 序优先：最前面的大窗口胜过被点中的小窗口（旧逻辑会选小的）
    big_top = sb.WindowInfo(sb.ScreenRect(0, 0, 1000, 800), "Top", 1, z=0)
    small_bottom = sb.WindowInfo(sb.ScreenRect(100, 100, 200, 200), "Bottom", 2, z=5)
    picked = sb.pick_top_window([big_top, small_bottom])
    ok_ag2 = picked is big_top and sb.pick_top_window([]) is None
    record("AG2 窗口选择改为 Z 序优先（不再取最小面积）", ok_ag2,
           f"picked={picked.title if picked else None}")

    # AG3 WindowInfo.dpr：DPI → 缩放比
    ok_ag3 = (
        abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=96).dpr - 1.0) < 1e-9
        and abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=144).dpr - 1.5) < 1e-9
        and abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=0).dpr - 1.0) < 1e-9
    )
    record("AG3 WindowInfo.dpr 换算（含损坏回退）", ok_ag3, "96->1.0 144->1.5 0->1.0")

    # AG4 Win32 辅助函数在无有效句柄 / 无显示器信息时安全降级
    ok_ag4 = (
        sb.foreground_window(0) is False
        and isinstance(sb.monitor_physical_rects(), list)
    )
    record("AG4 foreground_window / 显示器枚举安全降级", ok_ag4,
           f"fg0={sb.foreground_window(0)} monitors={sb.monitor_physical_rects()}")

    # AG5 混合 DPI 纯换算：主屏 150%、副屏物理原点偏移、无显示器信息回退
    mons = [sb.ScreenRect(0, 0, 1920, 1080), sb.ScreenRect(1920, 0, 1024, 768)]
    p_main = snapmod.physical_from_screen(QPoint(100, 50), QRect(0, 0, 1280, 720),
                                          1.5, mons, 1.0)
    p_second = snapmod.physical_from_screen(QPoint(1300, 100), QRect(1280, 0, 683, 384),
                                            1.5, mons, 1.0)
    p_fallback = snapmod.physical_from_screen(QPoint(100, 50), QRect(0, 0, 800, 800),
                                              2.0, [], 1.0)
    ok_ag5 = p_main == (150, 75) and p_second == (1950, 150) and p_fallback == (200, 100)
    record("AG5 混合 DPI 物理坐标换算", ok_ag5,
           f"main={p_main} second={p_second} fallback={p_fallback}")

    # AG6 _pick_window 附带 hwnd，并走新的坐标换算
    holder = snapmod.App.__new__(snapmod.App)
    ov_pick = Overlay(base, dpr=1.0)
    ov_pick.resize(400, 200)
    ov_pick.move(-100, -20)
    holder.overlay = ov_pick
    orig_win = sb.window_rect_at
    sb.window_rect_at = lambda x, y: sb.WindowInfo(
        sb.ScreenRect(0, 0, 400, 300), "T", 777, sb.ScreenRect(10, 30, 380, 260)
    )
    try:
        picked = holder._pick_window(QPoint(50, 50))
    finally:
        sb.window_rect_at = orig_win
    src_pick = inspect.getsource(snapmod.App._pick_window)
    ok_ag6 = (
        picked is not None and len(picked) == 3 and picked[2] == 777
        and "global_logical_to_physical" in src_pick
    )
    record("AG6 _pick_window 返回 hwnd 且用新坐标换算", ok_ag6,
           f"len={len(picked) if picked else 0} hwnd={picked[2] if picked else None}")

    # AG7 update_base 原子替换底图与预生成图；空图拒绝
    ov_base = Overlay(base, dpr=2.0)
    fresh = make_image(80, 60)
    changed = ov_base.update_base(fresh)
    ok_ag7 = (
        changed is True and ov_base.base is fresh
        and ov_base.base_logical.width() == 40 and ov_base.base_logical.height() == 30
        and ov_base.dim_logical.width() == 40
        and ov_base.update_base(QImage()) is False
    )
    record("AG7 Overlay.update_base 原子替换底图", ok_ag7,
           f"changed={changed} logical={ov_base.base_logical.width()}x{ov_base.base_logical.height()}")

    # AG8 重抓回调：正常调用 + 未设置回调 + 异常降级（保留旧底图）
    fired: list[int] = []
    ov_rg = Overlay(base, dpr=1.0)
    ov_rg.set_window_regrab(lambda h: fired.append(h) or make_image(60, 40))
    ok_rg1 = ov_rg._regrab_for_window(999) is True and fired == [999] and ov_rg.base.width() == 60
    ov_no = Overlay(base, dpr=1.0)
    ok_rg2 = ov_no._regrab_for_window(1) is False
    ov_err = Overlay(base, dpr=1.0)

    def _boom(_h):
        raise RuntimeError("grab failed")
    ov_err.set_window_regrab(_boom)
    ok_rg3 = ov_err._regrab_for_window(1) is False and ov_err.base is base
    record("AG8 重抓回调调用与异常降级", ok_rg1 and ok_rg2 and ok_rg3,
           f"fired={fired} no_cb={ok_rg2} fallback={ok_rg3}")

    # AG9 _update_hover 保存 hwnd（新 3 元组 + 旧 2 元组兼容）
    ov_hover = Overlay(base, dpr=1.0)
    ov_hover.resize(300, 200)
    ov_hover.set_capture_mode("window", lambda p: (QRect(10, 10, 100, 80), "Title", 321))
    ov_hover._update_hover(QPoint(50, 50), force=True)
    ok_h1 = ov_hover._hover_hwnd == 321 and ov_hover._hover_rect == QRect(10, 10, 100, 80)
    ov_hover._window_picker = lambda p: (QRect(20, 20, 50, 50), "Old")
    ov_hover._update_hover(QPoint(30, 30), force=True)
    ok_h2 = ov_hover._hover_hwnd == 0 and ov_hover._hover_rect == QRect(20, 20, 50, 50)
    record("AG9 _update_hover 记录 hwnd 且兼容旧签名", ok_h1 and ok_h2,
           f"new={ov_hover._hover_hwnd} legacy_ok={ok_h2}")

    # AG10 行为级：picking 点击 → 先重抓底图 → 再进入确认态
    ov_click = Overlay(base, dpr=1.0)
    ov_click.resize(400, 300)
    ov_click.set_capture_mode("window", lambda p: (QRect(20, 20, 200, 150), "W", 555))
    click_fired: list[int] = []
    ov_click.set_window_regrab(lambda h: click_fired.append(h) or make_image(120, 90))
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(50, 50),
                     Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier)
    ov_click.mousePressEvent(ev)
    ok_ag10 = (
        click_fired == [555] and ov_click._mode == "editing"
        and ov_click.base.width() == 120
    )
    record("AG10 点击窗口先重抓再确认（所见即所得）", ok_ag10,
           f"fired={click_fired} mode={ov_click._mode} base_w={ov_click.base.width()}")

    # AG11 App._regrab_window_base 端到端（mock 抓屏 / 前置 / 遮罩）
    q = snapmod.App.__new__(snapmod.App)
    q.app = QApplication.instance()

    class _FakeOverlay:
        def __init__(self):
            self.visible = True
            self.calls: list[str] = []

        def isVisible(self):
            return self.visible

        def hide(self):
            self.visible = False
            self.calls.append("hide")

        def show(self):
            self.visible = True
            self.calls.append("show")

        def raise_(self):
            self.calls.append("raise")

        def activateWindow(self):
            self.calls.append("activate")

    fake_ov = _FakeOverlay()
    q.overlay = fake_ov
    orig_grab, orig_fg = sb.grab_all_screens, sb.foreground_window
    fg_calls: list[int] = []
    sb.grab_all_screens = lambda: Image.new("RGB", (33, 22), (10, 20, 30))
    sb.foreground_window = lambda h: fg_calls.append(h) or True
    try:
        grabbed = q._regrab_window_base(888)
    finally:
        sb.grab_all_screens, sb.foreground_window = orig_grab, orig_fg
    ok_ag11 = (
        grabbed is not None and grabbed.width() == 33
        and fg_calls == [888]
        and fake_ov.calls == ["hide", "show", "raise", "activate"]
        and fake_ov.visible is True
    )
    record("AG11 App 重抓流程：前置/隐藏/抓屏/恢复", ok_ag11,
           f"size={grabbed.width()}x{grabbed.height()} fg={fg_calls} calls={fake_ov.calls}")

    # AG12 各入口接线（静态源码检查，防回归）
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    src_mouse = inspect.getsource(Overlay.mousePressEvent)
    src_key = inspect.getsource(Overlay.keyPressEvent)
    ok_ag12 = (
        "set_window_regrab(self._regrab_window_base)" in src_begin
        and "_regrab_for_window(self._hover_hwnd)" in src_mouse
        and "_regrab_for_window(self._hover_hwnd)" in src_key
    )
    record("AG12 重抓回调四处接线", ok_ag12,
           f"begin={'set_window_regrab' in src_begin} "
           f"mouse={'_regrab_for_window' in src_mouse} key={'_regrab_for_window' in src_key}")

    # AG13 长截图不走重抓（它自行逐帧抓图）
    ov_long = Overlay(base, dpr=1.0)
    ov_long.set_long_mode(True, lambda p: QRect(0, 0, 10, 10))
    record("AG13 长截图模式不启用重抓", ov_long._window_regrab is None,
           f"regrab={ov_long._window_regrab}")

    # AG14 README 同步 v35
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ag14 = "v35" in readme and "窗口截图" in readme
    record("AG14 README 同步 v35 窗口截图修复", ok_ag14,
           f"v35={'v35' in readme} window={'窗口截图' in readme}")


# ---------------------------------------------------------------------------
# Stage AH — v36 取字跨行选择 + 编辑器光标「不画图显示箭头」
# ---------------------------------------------------------------------------
def test_v36_ocr_multiline_and_cursor() -> None:
    print("\n--- Stage AH: v36 取字跨行选择 + 光标修复 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPointF, QRect, Qt
    from PySide6.QtGui import QKeyEvent, QMouseEvent

    from snapeditor import OcrLayer, Overlay

    def raw_mouse(typ: QEvent.Type, widget, lp: QPointF) -> QMouseEvent:
        """在 widget 本地坐标系造鼠标事件（取字层/遮罩都是本地坐标）。"""
        return QMouseEvent(typ, lp, lp, Qt.LeftButton, Qt.LeftButton,
                           Qt.NoModifier)

    base = make_image(1600, 900)
    ed = EditorWindow(base, [], None)
    ed.resize(1000, 680)
    ed.show()
    cv = ed.canvas
    cv._fit()

    lines = [
        {"text": "第一行文字", "box": [100, 80, 420, 120], "score": 0.98},
        {"text": "第二行文字", "box": [100, 200, 420, 240], "score": 0.95},
        {"text": "末行", "box": [600, 700, 900, 745], "score": 0.90},
    ]
    cv.show_ocr_lines(lines, "rapidocr")
    lay = cv.ocr_layer
    blocks = lay._ordered_blocks()
    ok_ah1 = (
        len(blocks) == 3
        and blocks[0].geometry().top() <= blocks[1].geometry().top()
        <= blocks[2].geometry().top()
    )
    record("AH1 行块按阅读顺序排列", ok_ah1,
           f"tops={[b.geometry().top() for b in blocks]}")

    # AH2 行块鼠标/焦点穿透，拖选统一由层接管
    ok_ah2 = (
        all(bool(b.testAttribute(Qt.WA_TransparentForMouseEvents)) for b in blocks)
        and all(b.focusPolicy() == Qt.NoFocus for b in blocks)
        and lay.focusPolicy() == Qt.StrongFocus
        and lay.cursor().shape() == Qt.IBeamCursor
    )
    record("AH2 行块鼠标穿透、层接管拖选", ok_ah2,
           f"transparent={[bool(b.testAttribute(Qt.WA_TransparentForMouseEvents)) for b in blocks]} "
           f"layer_cursor={lay.cursor().shape()}")

    # AH3 跨行拖选：按下→拖到第三行文字末端，三行都被选中，文本按行拼接
    # （取点贴文字：离屏/回退字体下块可能比文字宽，中心点会落在文字外）
    p0 = QPointF(blocks[0].geometry().left() + 6,
                 blocks[0].geometry().center().y())
    p2 = QPointF(blocks[2].geometry().right() - 4,
                 blocks[2].geometry().center().y())
    lay.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, lay, p0))
    lay.mouseMoveEvent(raw_mouse(QEvent.Type.MouseMove, lay, p2))
    sel_counts = [len(b.extraSelections()) for b in blocks]
    txt = lay._selection_text()
    ok_ah3 = (
        all(c == 1 for c in sel_counts)
        and txt == "第一行文字\n第二行文字\n末行"
    )
    record("AH3 跨行拖选高亮并按行拼接", ok_ah3,
           f"sel_counts={sel_counts} txt={txt!r}")

    # AH4 复制选区：内容进剪贴板并触发收起反馈
    lay.copy_selection()
    clip = QApplication.clipboard().text()
    ok_ah4 = clip == "第一行文字\n第二行文字\n末行" and lay._closing
    record("AH4 复制跨行选区到剪贴板", ok_ah4, f"clip={clip!r} closing={lay._closing}")

    # AH5 反向拖选（从下往上）与部分选区顺序无关
    cv.show_ocr_lines(lines, "rapidocr")
    lay2 = cv.ocr_layer
    b = lay2._ordered_blocks()
    lay2.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, lay2,
                                   QPointF(b[2].geometry().right() - 4,
                                           b[2].geometry().center().y())))
    lay2.mouseMoveEvent(raw_mouse(QEvent.Type.MouseMove, lay2,
                                  QPointF(b[0].geometry().left() + 6,
                                          b[0].geometry().center().y())))
    ok_ah5 = lay2._selection_text() == "第一行文字\n第二行文字\n末行"
    record("AH5 反向拖选结果一致", ok_ah5, f"txt={lay2._selection_text()!r}")

    # AH6 Ctrl+A 全选
    lay2.select_all()
    ok_ah6 = len(lay2._selection_text().splitlines()) == 3 and all(
        len(e.extraSelections()) == 1 for e in lay2._blocks
    )
    record("AH6 Ctrl+A 全选", ok_ah6, f"txt={lay2._selection_text()!r}")

    # AH7 双击选词：只选中所在行
    cv.show_ocr_lines(lines, "rapidocr")
    lay3 = cv.ocr_layer
    b3 = lay3._ordered_blocks()
    dbl = QMouseEvent(QEvent.Type.MouseButtonDblClick,
                      QPointF(b3[1].geometry().center()),
                      QPointF(b3[1].geometry().center()),
                      Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    lay3.mouseDoubleClickEvent(dbl)
    mid_sels = b3[1].extraSelections()
    mid_sel = len(mid_sels) == 1
    others_clear = len(b3[0].extraSelections()) == 0 and len(b3[2].extraSelections()) == 0
    word_txt = mid_sels[0].cursor.selectedText() if mid_sel else ""
    ok_ah7 = mid_sel and others_clear and len(word_txt) > 0
    record("AH7 双击选词（仅所在行高亮）", ok_ah7, f"word={word_txt!r}")

    # AH8 空白处定位：取竖直方向最近的行块（Word 式隔空选行）
    gap_pt = QPointF((b3[0].geometry().left() + b3[1].geometry().left()) // 2 + 10,
                     (b3[0].geometry().bottom() + b3[1].geometry().top()) // 2)
    loc = lay3._locate(gap_pt.toPoint())
    ok_ah8 = loc is not None and loc[0] in (b3[0], b3[1])
    record("AH8 行间空白定位到最近行块", ok_ah8,
           f"nearest={'第一行' if loc and loc[0] is b3[0] else '第二行'}")

    # AH9 层级按键：Esc 关闭 / Ctrl+A 全选（焦点在层上）
    cv.show_ocr_lines(lines, "rapidocr")
    lay4 = cv.ocr_layer
    lay4.select_all()
    lay4.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_A,
                                 Qt.ControlModifier))
    ok_ah9a = all(len(e.extraSelections()) == 1 for e in lay4._blocks)
    lay4.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape,
                                 Qt.NoModifier))
    ok_ah9b = not cv._ocr_active()
    record("AH9 层内 Ctrl+A 全选 / Esc 关闭", ok_ah9a and ok_ah9b,
           f"ctrl_a={ok_ah9a} esc={ok_ah9b}")

    # AH10 画布光标：初始与悬停都是箭头，绘制按下时十字，松开回箭头
    ok_ah10a = cv.cursor().shape() == Qt.ArrowCursor
    cv._tool = "arrow"
    cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, QPoint(300, 300)))
    ok_ah10b = cv.cursor().shape() == Qt.ArrowCursor
    cv.mousePressEvent(mouse_event(QEvent.Type.MouseButtonPress, cv,
                                   QPoint(100, 100)))
    ok_ah10c = cv.cursor().shape() == Qt.CrossCursor and cv._mode == "drawing"
    cv.mouseReleaseEvent(mouse_event(QEvent.Type.MouseButtonRelease, cv,
                                     QPoint(400, 300)))
    ok_ah10d = cv.cursor().shape() == Qt.ArrowCursor
    record("AH10 画布：绘制时“+”，不画图箭头",
           ok_ah10a and ok_ah10b and ok_ah10c and ok_ah10d,
           f"init={ok_ah10a} hover={ok_ah10b} drawing={ok_ah10c} released={ok_ah10d}")

    # AH11 选择工具悬停空区域也用箭头（不再显示十字）
    cv._tool = "select"
    cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, QPoint(500, 500)))
    ok_ah11 = cv.cursor().shape() == Qt.ArrowCursor
    record("AH11 选择工具空区域箭头", ok_ah11, f"cursor={cv.cursor().shape()}")

    # AH12 遮罩：绘图工具悬停箭头、按下十字、松开箭头；无选区框选仍十字
    ov = Overlay(base, dpr=1.0)
    ov.resize(400, 300)
    ov._ready = True
    ov.sel = QRect(30, 30, 260, 200)
    ov._mode = "editing"
    ov._confirm_mode = False
    ov._set_tool("arrow")
    ok_ah12a = ov.cursor().shape() == Qt.ArrowCursor
    ov.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, ov,
                                 QPointF(80, 80)))
    ok_ah12b = ov.cursor().shape() == Qt.CrossCursor and ov._mode == "drawing"
    ov.mouseReleaseEvent(raw_mouse(QEvent.Type.MouseButtonRelease, ov,
                                   QPointF(200, 160)))
    ok_ah12c = ov.cursor().shape() == Qt.ArrowCursor
    ov._set_tool("select")
    ok_ah12d = ov.cursor().shape() == Qt.SizeAllCursor  # 有选区的选择态
    record("AH12 遮罩：绘图箭头/绘制十字/松开箭头/框选仍十字",
           ok_ah12a and ok_ah12b and ok_ah12c and ok_ah12d,
           f"set={ok_ah12a} draw={ok_ah12b} rel={ok_ah12c} select={ok_ah12d}")

    # AH13 提示文案更新为跨行说法
    from i18n import t as _t
    import snapeditor as se_mod
    src = inspect.getsource(se_mod.OcrLayer.copy_selection)
    ok_ah13 = "可跨行" in src and "某一行" not in src
    record("AH13 复制提示文案更新（可跨行）", ok_ah13,
           f"hint={_t('请先用鼠标拖选文字（可跨行），或点「复制全部」')!r}")

    # AH14 README 同步 v36
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ah14 = "v36" in readme and "跨行" in readme
    record("AH14 README 同步 v36", ok_ah14,
           f"v36={'v36' in readme} cross={'跨行' in readme}")

    ed.close()


# ---------------------------------------------------------------------------
# Stage AI — v37 画笔箭头与曲线衔接处不再露白缝
# ---------------------------------------------------------------------------
def test_v37_pen_arrow_joint() -> None:
    print("\n--- Stage AI: v37 画笔端点箭头与曲线无缝衔接 ---")
    import math
    from pathlib import Path

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter

    import snap_shapes as se  # 笔画/箭头绘制已拆到 snap_shapes 模块

    W = 16
    # 一段紧迫弧：切线方向与末端局部走向差得多，最容易在衔接处露缝
    pts = [QPointF(150 + 38 * math.cos(math.radians(d)),
                   150 - 38 * math.sin(math.radians(d)))
           for d in range(150, 16, -3)]

    def render(draw, bite=None, barb=None, width=W):
        old_bite, old_barb = se.PEN_ARROW_BITE, se.PEN_ARROW_BARB
        if bite is not None:
            se.PEN_ARROW_BITE = bite
        if barb is not None:
            se.PEN_ARROW_BARB = barb
        img = QImage(300, 300, QImage.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw(p, pts, QColor("#e01b1b"), width, "solid", False, True)
        p.end()
        se.PEN_ARROW_BITE, se.PEN_ARROW_BARB = old_bite, old_barb
        return img

    def red_mask(img):
        return [[img.pixelColor(x, y).red() > 150
                 and img.pixelColor(x, y).green() < 120 for x in range(img.width())]
                for y in range(img.height())]

    # AI1 探入比例是合法比例值，且足以让末端越过底边
    ok_ai1 = 0.15 <= se.PEN_ARROW_BITE <= 0.6 and 0 < se.PEN_ARROW_BARB < 1.5
    record("AI1 箭头衔接参数在合理区间", ok_ai1,
           f"bite={se.PEN_ARROW_BITE} barb={se.PEN_ARROW_BARB}")

    # AI2 笔画末端落在箭头三角形内部（越过底边），这是「不可能露缝」的几何保证
    cap = {}
    orig_smooth, orig_head = se._smooth_polyline, se._arrow_head

    def fake_smooth(a0, mid, a1, radius=None):
        path = orig_smooth(a0, mid, a1, radius)
        cap["end"] = path.pointAtPercent(1.0)
        return path

    def fake_head(p, tx, ty, ux, uy, color, width, head=None, barb=0.0):
        cap["head"] = (tx, ty, ux, uy, head or 0.0, barb)
        return orig_head(p, tx, ty, ux, uy, color, width, head, barb)

    se._smooth_polyline, se._arrow_head = fake_smooth, fake_head
    try:
        render(se._draw_pen_arrows)
    finally:
        se._smooth_polyline, se._arrow_head = orig_smooth, orig_head

    ok_ai2 = False
    detail = "未捕获"
    if "end" in cap and "head" in cap:
        tx, ty, ux, uy, head, barb = cap["head"]
        end = cap["end"]
        # 沿箭头轴线看：末端到箭尖的距离必须小于箭头长度（= 已进入三角形）
        back = -((end.x() - tx) * ux + (end.y() - ty) * uy)
        tip_dist = math.hypot(end.x() - tx, end.y() - ty)
        wing = max(head * 0.42, W * 0.62)
        # 该位置三角形半宽：箭尖处为 0，底边处为 wing
        lateral = wing * max(0.0, min(1.0, back / head)) if head else 0.0
        ok_ai2 = 0 < tip_dist < head and lateral > W * 0.3
        detail = (f"末端距箭尖={tip_dist:.1f} < 箭头长={head:.1f} "
                  f"该处三角半宽={lateral:.1f} > 线宽半={W/2:.1f}")
    record("AI2 笔画末端探入箭头三角形内部", ok_ai2, detail)

    # AI3 画笔箭头不用燕尾（接缝靠探入解决；粗笔画上燕尾会在外侧多出台阶）
    se._arrow_head = fake_head
    try:
        cap.clear()
        render(se._draw_pen_arrows)
    finally:
        se._arrow_head = orig_head
    pen_barb = cap.get("head", (0, 0, 0, 0, 0, 0))[5]
    ok_ai3 = pen_barb == 0.0
    record("AI3 画笔箭头不加燕尾（避免粗笔画外侧凸起）", ok_ai3,
           f"pen barb={pen_barb}")

    # AI4 燕尾深度受 0.3×箭头长度上限约束：极短箭头不会变成一团
    got = se.effective_barb(10, 12.0, 10 * se.PEN_ARROW_BARB)
    want = 12.0 * 0.30
    ok_ai4 = abs(got - want) < 1e-6 and se.effective_barb(10, 48.0, 8.0) == 8.0
    record("AI4 燕尾深度受箭头长度上限约束", ok_ai4,
           f"短箭头={got:.2f}（上限 {want:.2f}）长箭头={se.effective_barb(10, 48.0, 8.0):.2f}")

    # AI5 关闭平滑档：起点有箭头时笔画不再从箭尖冒出去（旧版从 points[0] 起笔）
    old_off = se._pen_smooth
    se._pen_smooth = "off"
    try:
        flat = [QPointF(x, 100) for x in range(60, 161, 2)]
        img3 = QImage(200, 160, QImage.Format_RGB32)
        img3.fill(QColor("#ffffff"))
        pp = QPainter(img3)
        pp.setRenderHint(QPainter.Antialiasing, True)
        se._draw_pen_arrows(pp, flat, QColor("#e01b1b"), 12, "solid", True, False)
        pp.end()
    finally:
        se._pen_smooth = old_off
    m3 = red_mask(img3)
    left = min(x for y in range(img3.height()) for x in range(img3.width()) if m3[y][x])
    ok_ai5 = left >= 58
    record("AI5 关闭平滑档起点笔画不再冒出箭尖", ok_ai5,
           f"最左红像素 x={left}（箭尖 x=60）")

    # AI6 接缝核心区（半径 0.6×线宽）内不得有白色像素：旧版在急弯处会露出白缝
    bite0 = render(se._draw_pen_arrows, bite=0.0)
    bite1 = render(se._draw_pen_arrows, bite=0.35)
    head = max(12.0, W * 3.0)
    cum = se._path_arclengths(pts)
    ue = se._pen_tangent(pts, cum, False, min(max(head, 12.0), cum[-1] * 0.5))
    tip = pts[-1]

    def joint_white(img, bite):
        cx = tip.x() - ue[0] * head * (1 - bite)
        cy = tip.y() - ue[1] * head * (1 - bite)
        r = W * 0.6
        n = 0
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                    continue
                c = img.pixelColor(x, y)
                if not (c.red() > 150 and c.green() < 120):
                    n += 1
        return n

    w_old = joint_white(bite0, 0.0)
    w_new = joint_white(bite1, 0.35)
    ok_ai6 = w_new == 0 and w_new <= w_old
    record("AI6 接缝核心区没有白色像素", ok_ai6,
           f"接缝白像素 旧(停在底边)={w_old} 新(探入)={w_new}")

    # AI7 直线 / 箭头工具同样带燕尾（单独拉的箭头贴到笔画上也不露缝）
    def line_area(barb_ratio):
        old = se.PEN_ARROW_BARB
        se.PEN_ARROW_BARB = barb_ratio
        img = QImage(240, 120, QImage.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        se._draw_line_arrows(p, QPointF(40, 60), QPointF(200, 60),
                             QColor("#e01b1b"), 10, "solid", False, True)
        p.end()
        se.PEN_ARROW_BARB = old
        m = red_mask(img)
        return sum(sum(r) for r in m)

    a0, a1 = line_area(0.0001), line_area(se.PEN_ARROW_BARB)
    ok_ai7 = a1 > a0
    record("AI7 直线/箭头工具也带燕尾", ok_ai7, f"无={a0}px 有={a1}px")

    # AI8 README 同步 v37
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ai8 = "v37" in readme and "箭头" in readme
    record("AI8 README 同步 v37", ok_ai8,
           f"v37={'v37' in readme} arrow={'箭头' in readme}")


# ---------------------------------------------------------------------------
def test_v38_layout_redesign() -> None:
    """Stage AJ：方案 E 界面改造（迷你悬浮条 / 命令面板 / 底部 Dock / 暖橙遮罩）。"""
    import re as _re
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import ui_theme
    from PySide6.QtCore import QPoint, QRect, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    import snap_editor
    from hotkeys import Hotkey
    from snapeditor import BORDER_SOFT, Overlay
    from snapui import CommandPanel, MainWindow, make_icon

    print("\n--- Stage AJ: 方案 E 界面改造 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    tmp = TemporaryDirectory(prefix="snaptool-aj-")
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()

    # AJ1 v39：普通窗口、不再贴底悬浮
    # v47：移除「打开保存目录 / 默认截图模式 / 命令行参数」三行
    # v53.2：授权与升级并入「关于」；VA55.0 新增「打开图片」，主面板共 13 行
    # v52：主窗口改为顶部 Tab + QStackedWidget，第 0 页截图、第 1 页录屏
    ok_aj1 = (
        not bool(mw.windowFlags() & Qt.FramelessWindowHint)
        and not bool(mw.windowFlags() & Qt.WindowStaysOnTopHint)
        and mw.centralWidget() is mw._tab_widget
        and mw._stack.widget(0) is mw._panel
        and mw._stack.widget(1) is mw._record_panel
        and mw.current_tab() == "shot"
        and mw._panel.isVisible()
        and len(mw._panel._rows) == 13
    )
    record("AJ1 主窗口=两列命令面板(普通窗口)", ok_aj1,
           f"central={type(mw.centralWidget()).__name__} rows={len(mw._panel._rows)}")

    panel = mw._panel

    # AJ2 面板里的三种截图 + 长截图 + 贴图，点击各发对应信号
    fired: list = []
    mw.capture_requested.connect(lambda m: fired.append(("cap", m)))
    mw.long_capture_requested.connect(lambda: fired.append(("long", "")))
    mw.pin_clipboard_requested.connect(lambda: fired.append(("pin", "")))
    for key in ("mode_rect", "mode_window", "mode_fullscreen",
                "long_capture", "pin_clipboard"):
        panel._rows[key].click()
    expect = [("cap", "rect"), ("cap", "window"), ("cap", "fullscreen"),
              ("long", ""), ("pin", "")]
    record("AJ2 面板五条截图/贴图行各发对应信号", fired == expect, f"fired={fired}")

    # AJ3 v47：点模式行左侧只截图、不改默认；点右侧窄条才设默认
    seen_modes: list = []
    mw.mode_changed.connect(lambda m: seen_modes.append(m))
    panel._rows["mode_fullscreen"].click()
    left_ok = (mw._mode == "rect" and not seen_modes
               and not panel._rows["mode_fullscreen"]._highlight)
    panel._pickers["fullscreen"].click()
    ok_aj3 = (left_ok and mw._mode == "fullscreen"
              and seen_modes[-1] == "fullscreen"
              and panel._rows["mode_fullscreen"]._highlight
              and not panel._rows["mode_rect"]._highlight)
    record("AJ3 左侧只截图 / 右侧窄条只改默认", ok_aj3,
           f"left_ok={left_ok} mode={mw._mode} seen={seen_modes[-1:]}")

    # AJ4 面板四组标题 + 关于仍在帮助组 + 退出独立在顶部
    groups = (panel._lbl_now.text(), panel._lbl_edit.text(),
              panel._lbl_hotkey.text(), panel._lbl_mode.text())
    ok_aj4 = (
        groups == ("截图", "编辑与输出", "设置", "帮助")
        and panel._rows["about"].title_label.text() == "关于"
        and panel._btn_quit.objectName() == "quitTop"
        and panel._b_long.objectName() == "long"
    )
    record("AJ4 四组标题 / 关于原位 / 退出在顶部", ok_aj4,
           f"groups={groups} about={panel._rows['about'].title_label.text()}")

    # AJ4b 顶部退出按钮直接发退出；关窗口只是收进托盘
    quit_hits: list = []
    min_hits: list = []
    mw.quit_requested.connect(lambda: quit_hits.append(1))
    mw.minimize_requested.connect(lambda: min_hits.append(1))
    panel._btn_quit.click()
    ev = __import__("PySide6.QtGui", fromlist=["QCloseEvent"]).QCloseEvent()
    mw.closeEvent(ev)
    record("AJ4b 退出按钮发退出；关窗口回托盘不退出",
           bool(quit_hits) and bool(min_hits) and ev.isAccepted() is False,
           f"quit={quit_hits} minimize={min_hits} accepted={ev.isAccepted()}")

    # AJ5 面板各行接到正确信号（关于直接开对话框，退出在标题栏）
    # v47：「打开保存目录」「命令行参数」两行已从面板移除，改走托盘菜单
    hits: list = []
    mw.ocr_capture_requested.connect(lambda: hits.append("ocr"))
    mw.pin_clipboard_requested.connect(lambda: hits.append("pin"))
    mw.open_dir_requested.connect(lambda: hits.append("dir"))
    mw.hotkey_requested.connect(lambda: hits.append("hotkey"))
    mw.pin_hotkey_requested.connect(lambda: hits.append("pinhk"))
    mw.language_requested.connect(lambda: hits.append("lang"))
    mw.help_requested.connect(lambda k: hits.append("help:" + k))
    for key in ("ocr", "pin_clipboard", "hotkey", "pin_hotkey",
                "language", "help_help"):
        panel._rows[key].click()
    ok_aj5 = hits == ["ocr", "pin", "hotkey", "pinhk", "lang", "help:help"]
    record("AJ5 面板行 -> 对应命令信号", ok_aj5, f"hits={hits}")

    # AJ6 画笔平滑度行循环切换（默认方式改由窄条点选，_cycle_mode 仅兼容保留）
    smooth: list = []
    mw.pen_smooth_changed.connect(lambda v: smooth.append(v))
    mw.set_pen_smooth("medium")
    panel._cycle_smooth()
    panel._cycle_smooth()
    modes_cycle: list = []
    mw.mode_changed.connect(lambda v: modes_cycle.append(v))
    mw.set_mode("rect")
    panel._cycle_mode()
    ok_aj6 = (smooth == ["high", "off"] and mw._pen_smooth == "off"
              and modes_cycle[-1] == "window")
    record("AJ6 平滑度行可循环切换", ok_aj6,
           f"smooth={smooth} mode={modes_cycle[-1:]}")

    # AJ7 英文化后主窗口无中文残留
    i18n.LANG.set_preference("en", persist=False)
    app.processEvents()
    texts = [mw.windowTitle(), panel._title.text(), panel._sub.text(),
             panel._badge.text(), panel._btn_quit.text(),
             panel._lbl_now.text(), panel._lbl_edit.text(),
             panel._lbl_hotkey.text(), panel._lbl_mode.text()]
    for row in panel._rows.values():
        texts += [row.title_label.text(), row.desc_label.text(), row.key_label.text()]
    texts.append(panel._lbl_pick.text())
    texts += [p.text() for p in panel._pickers.values()]
    cjk = [x for x in texts if _re.search(r"[\u4e00-\u9fff]", x)]
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    record("AJ7 英文化后主窗口无中文残留", not cjk, f"残留={cjk[:3]}")

    # AJ8 主窗口默认在屏幕中央（不再贴底）
    mw.show()
    app.processEvents()
    avail = QApplication.primaryScreen().availableGeometry()
    cx = mw.x() + mw.width() // 2
    cy = mw.y() + mw.height() // 2
    dx = abs(cx - (avail.left() + avail.width() // 2))
    dy = abs(cy - (avail.top() + avail.height() // 2))
    record("AJ8 主窗口默认屏幕居中", dx <= 8 and dy <= 8, f"dx={dx} dy={dy}")

    # AJ9 遮罩顶部模式条：三个模式可点，就地切换
    img = QImage(900, 560, QImage.Format_RGB32)
    img.fill(QColor("#f4f1ec"))
    ov = Overlay(img, 1.0)
    ov.resize(900, 560)
    ov.set_capture_mode("rect", lambda p: (QRect(0, 0, 200, 100), "w", 1))
    ov.show()
    app.processEvents()
    strip_visible = ov.mode_strip.isVisible()
    ov.mode_strip._btns["window"].click()
    app.processEvents()
    win_mode = ov.capture_mode == "window"
    ov.mode_strip._btns["fullscreen"].click()
    app.processEvents()
    full_mode = (ov.capture_mode == "fullscreen" and ov.sel is not None
                 and ov.sel.width() == 900)
    ov.mode_strip._btns["rect"].click()
    app.processEvents()
    back_rect = ov.capture_mode == "rect" and ov.sel is None
    ok_aj9 = strip_visible and win_mode and full_mode and back_rect
    record("AJ9 遮罩模式条可就地切换三种模式", ok_aj9,
           f"visible={strip_visible} win={win_mode} full={full_mode} rect={back_rect}")

    # AJ10 确认条顺序（v43）：确定 -> 复制 -> 钉图 -> X取消，取字去掉，确定是深色主按钮
    ov._apply_selection(QRect(120, 120, 560, 300), near=QPoint(200, 180))
    app.processEvents()
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    conf = ov.toolbar._actions["确定"]
    ok_aj10 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and not ov.toolbar._actions["取字"].isVisible()
        and conf.text() == "确定"
        and conf.width() > conf.height()
        and conf.property("kind") == "primary"
    )
    record("AJ10 确认条顺序与深色主按钮", ok_aj10, f"order={order} w={conf.width()}")

    # AJ11 确认条「确定」中心对准鼠标（v43）：AJ10 传的 near=(200,180)
    tb = ov.toolbar.geometry()
    left_aj = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = tb.left() + left_aj + conf.sizeHint().width() / 2
    ok_aj11 = conf_cx == 200 and tb.top() == 194
    record("AJ11 确定按钮对准鼠标", ok_aj11,
           f"bar=({tb.left()},{tb.top()}) 确定中心x={conf_cx:.0f} 期望x=200 y=194")

    # AJ12 选区描边是暖橙色（不是旧的蓝色）
    shot = ov.grab().toImage()
    ys = ov.sel.top()
    hits = []
    for x in range(ov.sel.left() + 10, ov.sel.left() + 120):
        for y in (ys - 1, ys, ys + 1):
            c = shot.pixelColor(x, y)
            hits.append((c.red(), c.green(), c.blue()))
    orange = [c for c in hits if c[0] >= 245 and 140 <= c[1] <= 235 and 90 <= c[2] <= 210]
    blue = [c for c in hits if c[2] > 200 and c[0] < 120]
    ok_aj12 = bool(orange) and not blue
    record("AJ12 选区描边=暖橙色", ok_aj12,
           f"orange={len(orange)} blue={len(blue)} 期望≈{BORDER_SOFT.name()}")

    # AJ13 编辑器：无标题栏 + 隐藏菜单栏 + 底部 Dock + 顶部工具行
    ed = snap_editor.EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    dock = ed.canvas.toolbar
    dg = dock.geometry()
    ok_aj13 = (
        bool(ed.windowFlags() & Qt.FramelessWindowHint)
        and not ed.menuBar().isVisible()
        and ed.topbar.height() == 54
        and dock._phase == "dock"
        and dg.top() > ed.canvas.height() // 2
        and abs((dg.left() + dg.width() // 2) - ed.canvas.width() // 2) <= 12
    )
    record("AJ13 编辑器无标题栏 / 顶部行 / 底部 Dock", ok_aj13,
           f"phase={dock._phase} dock_y={dg.top()} canvas_h={ed.canvas.height()}")

    # AJ14 Dock 顺序：选择 + 11 工具 + 撤销（bool 组在多边形与裁剪之间）
    order2 = []
    for i in range(dock._lay.count()):
        w = dock._lay.itemAt(i).widget()
        for k, b in dock._buttons.items():
            if b is w:
                order2.append(k)
        if w is dock._bool_btn:
            order2.append("bool")
        for k, b in dock._actions.items():
            if b is w:
                order2.append(k)
    ok_aj14 = (
        order2[:13] == ["select", "rect", "ellipse", "polygon", "bool",
                        "clip", "matte", "heal", "arrow", "line", "pen",
                        "mosaic", "text"]
        and order2[13:] == ["撤销"]
        and dock._buttons["select"].isChecked()
    )
    record("AJ14 Dock = 选择+bool组+11工具+撤销", ok_aj14, f"order={order2}")

    # AJ15 顶部按钮取代 ☰；重复命令已从菜单移除；变换/放缩平铺成独立按钮（v45）
    top_keys = set(ed._top_buttons)
    file_texts = " ".join(a.text() for a in ed._menus["file"].actions())
    edit_texts = " ".join(a.text() for a in ed._menus["edit"].actions())
    gone = ("关闭编辑器" not in file_texts and "撤销" not in edit_texts
            and "样式面板" not in edit_texts)
    view_actions = [ed._actions[f"view{i}"] for i in range(4)]
    has_view = all(a.shortcut() and a.text() for a in view_actions)
    has_window = all(hasattr(ed, k) for k in ("btn_min", "btn_max", "btn_close"))
    ok_aj15 = (
        not ed.btn_menu.isVisible()
        and {"copy", "save", "pin", "ocr"} <= top_keys
        and "saveas" not in top_keys          # v40：另存为已与保存合并
        and {"cw", "ccw", "flip_h", "flip_v",
             "zoom_in", "zoom_out", "zoom_actual", "zoom_fit"} <= top_keys
        and ed._top_buttons["cw"].objectName() == "top_cw"
        and ed._top_buttons["zoom_fit"].objectName() == "top_zoom_fit"
        and gone and has_view and has_window
    )
    record("AJ15 顶部按钮 / 精简菜单 / 变换与放缩平铺 / 窗口控制", ok_aj15,
           f"top={sorted(top_keys)} gone={gone} view={has_view} win={has_window}")

    # AJ16 菜单栏隐藏后快捷键仍然生效（action 已挂到窗口）
    shortcuts = [a for a in ed.actions() if not a.shortcut().isEmpty()]
    ok_aj16 = len(shortcuts) >= 8 and any(
        a.shortcut().toString() == "Ctrl+R" for a in shortcuts
    )
    record("AJ16 快捷键挂在窗口上仍可用", ok_aj16, f"actions={len(shortcuts)}")

    # AJ17 三个窗口都引用同一套主题
    ok_aj17 = all(
        "from ui_theme import" in read_source(f)
        for f in ("snapui.py", "snap_editor.py", "snapeditor.py")
    )
    record("AJ17 主窗口/面板/编辑器共用 ui_theme", ok_aj17,
           f"orange={ui_theme.ORANGE} cream={ui_theme.CREAM}")

    for w in (ov, ed, mw):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v39_menu_buttons_and_panel_window() -> None:
    """Stage AK：v39 主窗口面板化 / 顶部按钮 / 精简菜单 / 最大化 / 旋转柄光标。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QCloseEvent, QImage
    from PySide6.QtWidgets import QApplication

    from hotkeys import Hotkey
    from snap_editor import EditorWindow
    from snapeditor import Overlay, StylePanel, rotate_cursor
    from snapui import MainWindow, make_icon

    print("\n--- Stage AK: v39 界面调整 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-ak-")
    src_ui = Path("snapui.py").read_text(encoding="utf-8")
    src_ed = read_source("snap_editor.py")
    src_sd = read_source("snapeditor.py")

    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()

    # AK1 v52：主窗口是 Tab 容器，两页分别是截图面板与录屏面板；悬浮条代码彻底移除
    ok_ak1 = (
        mw.centralWidget() is mw._tab_widget
        and mw._stack.widget(0) is mw._panel
        and mw._stack.widget(1) is mw._record_panel
        and mw._panel.isVisible()
        and not bool(mw.windowFlags() & Qt.FramelessWindowHint)
        and not bool(mw.windowFlags() & Qt.WindowStaysOnTopHint)
        and "def _build_bar" not in src_ui
    )
    record("AK1 主窗口=命令面板、悬浮条移除", ok_ak1,
           f"central={type(mw.centralWidget()).__name__} frameless={bool(mw.windowFlags() & Qt.FramelessWindowHint)}")

    # AK2 关于留在帮助组原位；退出独立在面板顶部
    quit_hits: list = []
    about_hits: list = []
    mw.quit_requested.connect(lambda: quit_hits.append(1))
    mw.about_requested.connect(lambda: about_hits.append(1))
    mw._panel._btn_quit.click()
    mw._panel._rows["about"].click()
    ok_ak2 = (
        mw._panel._rows["about"].text() == "关于"
        and mw._panel._btn_quit.objectName() == "quitTop"
        and quit_hits == [1] and about_hits == [1]
        and mw._panel._btn_quit.parent() is mw._panel.card
    )
    record("AK2 关于原位 / 退出顶部按钮", ok_ak2,
           f"quit={quit_hits} about={about_hits}")

    # AK3 关窗口只收托盘，不退出
    hits_min: list = []
    mw.minimize_requested.connect(lambda: hits_min.append(1))
    ev = QCloseEvent()
    mw.closeEvent(ev)
    record("AK3 关窗口回托盘不退出",
           not ev.isAccepted() and hits_min == [1],
           f"accepted={ev.isAccepted()} min={hits_min}")
    mw.hide()

    # AK4 编辑器顶部一排按钮，☰ 不再显示
    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    top_keys = set(ed._top_buttons)
    ok_ak4 = (
        not ed.btn_menu.isVisible()
        and {"copy", "save", "pin", "ocr"} <= top_keys
        and "def _build_hamburger" in src_ed   # 兼容占位仍在，但界面无 ☰
    )
    record("AK4 顶部按钮取代汉堡菜单", ok_ak4, f"top={sorted(top_keys)}")

    # AK5 红框 5 项不在可见菜单；变换 / 放缩改为顶部独立按钮（v45）
    file_texts = " ".join(a.text() for a in ed._menus["file"].actions())
    edit_texts = " ".join(a.text() for a in ed._menus["edit"].actions())
    gone = all(k not in file_texts + edit_texts for k in
               ("关闭编辑器", "撤销", "样式面板", "旋转选中形状", "端点箭头"))
    view_acts = [ed._actions[f"view{i}"] for i in range(4)]
    tr_acts = ed._menus["transform"].actions()
    ok_ak5 = (
        gone and len(view_acts) == 4 and len(tr_acts) == 4
        and all(a.text() and not a.shortcut().isEmpty() for a in view_acts)
        and all(not b.text() and not b.icon().isNull()
                for b in ed._top_buttons.values())
        and not hasattr(ed, "zoom_pill") and not hasattr(ed, "btn_transform")
    )
    record("AK5 精简菜单 + 变换/放缩平铺按钮（无下拉）", ok_ak5,
           f"gone={gone} view={len(view_acts)} transform={len(tr_acts)}")

    # AK6 顶部最小化/最大化/关闭 + 双击标题栏 + 右下拖拽角
    ed._toggle_maximized()
    app.processEvents()
    mx1 = ed.isMaximized()
    icon1 = ed.btn_max.text()
    ed._toggle_maximized()
    app.processEvents()
    ok_ak6 = (
        mx1 and not ed.isMaximized() and icon1 == "❐"
        and ed.btn_min.objectName() == "winMin"
        and ed.btn_close.objectName() == "winClose"
        and ed._grip is not None
        and bool(ed.topbar._window is ed)
    )
    record("AK6 最大化/还原 + 窗口按钮 + 拖拽角", ok_ak6,
           f"max={mx1} icon={icon1} grip={ed._grip is not None}")

    # AK7 样式面板不再显示旋转角度；旋转柄用环形箭头光标
    sp = StylePanel(None, show_pen_arrows=True)
    cur = rotate_cursor()
    ok_ak7 = (
        not hasattr(sp, "_angle_label")
        and not hasattr(sp, "_angle_box")
        and not hasattr(sp, "_angle_slider")
        and "_angle_box = QWidget()" not in src_sd
        and cur.shape() != Qt.CrossCursor
        and "cur = rotate_cursor()" in src_sd
        and "self.setCursor(rotate_cursor())" in src_ed
    )
    record("AK7 样式面板无旋转角度工具条 + 旋转柄旋转光标", ok_ak7,
           f"has_angle_ui={hasattr(sp, '_angle_box')} cursor={cur.shape()}")

    for w in (ed, mw):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v40_icon_bar_round_text_and_table_copy() -> None:
    """Stage AL：v40 顶部纯图标按钮 / 单 X / 文字圆角 / OCR 表格 TSV。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from hotkeys import Hotkey
    from snap_editor import EditorWindow
    from snapeditor import (
        TEXT_BG_RADIUS, Shape, _ocr_copy_text, _ocr_table_layout,
        draw_shape,
    )
    from snapui import MainWindow, make_icon

    print("\n--- Stage AL: v40 四项界面/功能调整 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-al-")
    src_ed = read_source("snap_editor.py")
    src_sd = read_source("snapeditor.py")

    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()

    # AL1 顶部按钮与 Dock 同款：38×38 纯图标、无文字、居中靠 stretch
    keys = set(ed._top_buttons)
    ok_al1 = (
        keys == {"open", "copy", "save", "pin", "ocr", "cw", "ccw",
                 "flip_h", "flip_v", "zoom_in", "zoom_out", "zoom_actual",
                 "zoom_fit"}
        and all(not b.text() and not b.icon().isNull()
                and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
        and "saveas" not in src_ed.split("def _build_topbar")[1].split("def resizeEvent")[0]
    )
    record("AL1 顶部按钮=纯图标 Dock 风格（另存为已移除）", ok_al1,
           f"keys={sorted(keys)}")

    # AL1b 图标真的有内容（不是空 QIcon —— 名称拼错时 isNull 仍为 False）
    def _icon_ink(btn) -> int:
        pm = btn.grab().toImage()
        return sum(1 for yy in range(pm.height()) for xx in range(pm.width())
                   if pm.pixelColor(xx, yy).alpha() > 0
                   and pm.pixelColor(xx, yy).red() < 200)

    inks = {k: _icon_ink(b) for k, b in ed._top_buttons.items()}
    # 镜像图标最细（虚线轴 + 两枚三角）。v45 修好配色前它在金底上只有 13 个
    # 可见像素（三角被写死成近白），现在约 59；阈值放宽到 45 仍能抓住空图标。
    ok_al1b = all(v >= 45 for v in inks.values())
    record("AL1b 顶部每个图标都有可见笔画", ok_al1b, f"ink={inks}")

    # AL2 关闭按钮只有一个 X（文字 ✕，不再叠加 close 图标）
    ok_al2 = (
        ed.btn_close.text() == "✕"
        and ed.btn_close.icon().isNull()
        and 'PillButton("✕", None' in src_ed
    )
    record("AL2 关闭按钮只有一个 X", ok_al2,
           f"text={ed.btn_close.text()!r} iconNull={ed.btn_close.icon().isNull()}")

    # AL3 文字标注背景 / 边框圆角（两处 drawRoundedRect 都用 TEXT_BG_RADIUS）
    body = src_sd.split("if not box.isNull() and (want_bg or want_border):", 1)[1].split("if rotated_text:", 1)[0]
    ok_al3 = (
        TEXT_BG_RADIUS >= 8
        and body.count(f"drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)") == 2
        and "drawRoundedRect(box, 3, 3)" not in src_sd
    )
    record("AL3 文字背景与边框加大圆角", ok_al3,
           f"radius={TEXT_BG_RADIUS} hits={body.count('drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)')}")

    # AL4 OCR 表格 → TSV：两行两列，Tab 分列、换行分行
    table_lines = [
        {"text": "姓名", "box": [10, 10, 60, 30]},
        {"text": "年龄", "box": [110, 10, 160, 30]},
        {"text": "张三", "box": [10, 40, 60, 60]},
        {"text": "18", "box": [110, 40, 160, 60]},
    ]
    layout = _ocr_table_layout(table_lines)
    tsv = _ocr_copy_text(table_lines)
    ok_al4 = (
        layout is not None
        and tsv == "姓名\t年龄\n张三\t18"
    )
    record("AL4 OCR 表格复制为 TSV", ok_al4, f"tsv={tsv!r}")

    # AL5 非表格（每行一格）仍按阅读顺序、不出现 Tab
    plain_lines = [
        {"text": "第一行文字", "box": [10, 10, 120, 30]},
        {"text": "第二行文字", "box": [10, 40, 120, 60]},
    ]
    plain = _ocr_copy_text(plain_lines)
    ok_al5 = plain == "第一行文字\n第二行文字" and "\t" not in plain
    record("AL5 普通文字不误判为表格", ok_al5, f"plain={plain!r}")

    # AL6 表格选区复制：把选中块按 (行,列) 填回网格，未选留空
    layer = ed.canvas.ocr_layer
    layer.set_lines(table_lines, __import__("PySide6.QtCore", fromlist=["QRect"]).QRect(0, 0, 200, 80), 1.0, "test")
    app.processEvents()
    assert len(layer._blocks) == 4
    # 选中「张三」整块 + 「18」整块
    for e in (layer._blocks[2], layer._blocks[3]):
        cur = e.textCursor()
        cur.select(__import__("PySide6.QtGui", fromlist=["QTextCursor"]).QTextCursor.Document)
        e.setTextCursor(cur)
        from PySide6.QtWidgets import QTextEdit
        sel = __import__("PySide6.QtWidgets", fromlist=["QTextEdit"]).QTextEdit.ExtraSelection()
        sel.cursor = cur
        e.setExtraSelections([sel])
    sel_text = layer._selection_text()
    ok_al6 = sel_text == "\t\n张三\t18"
    record("AL6 表格选区复制保持列对齐", ok_al6, f"sel={sel_text!r}")

    # AL7 顶部图标按钮尺寸与 Dock 一致（38×38、icon 19×19）
    dock = ed.canvas.toolbar
    dock_any = dock._buttons["select"]
    ok_al7 = (
        dock_any.width() == 38 and dock_any.height() == 38
        and ed._top_buttons["copy"].iconSize().width() == dock_any.iconSize().width()
    )
    record("AL7 顶部图标与 Dock 尺寸一致", ok_al7,
           f"top={ed._top_buttons['copy'].iconSize().width()} dock={dock_any.iconSize().width()}")

    for w in (ed,):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v41_top_style_dropdown_icons_and_wrapped_cells() -> None:
    """Stage AM：v41 顶部按钮风格 / 下拉图标 / 箭头清晰 / 圆角 / 单元格多行。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QImage, QColor, QPixmap, QPainter
    from PySide6.QtWidgets import QApplication

    from snap_editor import EditorWindow
    from snapeditor import (
        TEXT_BG_RADIUS, _draw_icon, _ICON_SIZE, _group_ocr_rows,
        _ocr_copy_text, _ocr_table_layout, toolbar_icon,
    )

    print("\n--- Stage AM: v41 按钮风格 / 下拉图标 / OCR 多行单元格 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-am-")
    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    src_e = read_source("snap_editor.py")

    # AM1 复制按钮黑底白图标、无文字；顶部按钮装进与 Dock 同款圆角容器
    cp = ed._top_buttons["copy"]
    td = ed._top_dock
    bottom_dock = ed.canvas.toolbar
    ok_am1 = (
        cp.text() == ""
        and "#1c1c1e" in cp.styleSheet()
        and all(not b.text() and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
        # v42：顶部按钮挂在与底部 Dock 相同的圆角容器里（同 objectName / 同 QSS / 同高）
        and td.objectName() == "dock"
        and td.styleSheet() == bottom_dock.styleSheet()
        and td.height() == bottom_dock.height() == 52
        and all(b.parent() is td for b in ed._top_buttons.values())
    )
    record("AM1 复制黑底纯图标 / 顶部按钮装进 Dock 同款容器", ok_am1,
           f"topDock=({td.objectName()},{td.height()}) dock={bottom_dock.height()} copyStyle={cp.styleSheet()[:40]!r}")

    # AM2 底部 Dock 不再有钉在桌面 / 复制（顶部已有，避免重复）
    dock = ed.canvas.toolbar
    order = []
    for i in range(dock._lay.count()):
        w = dock._lay.itemAt(i).widget()
        for k, b in list(dock._buttons.items()) + list(dock._actions.items()):
            if b is w:
                order.append(k)
    ok_am2 = (
        "钉在桌面" not in order and "复制" not in order
        and order[-1] == "撤销"
        and dock._actions["钉在桌面"].isHidden()
        and dock._actions["复制"].isHidden()
    )
    record("AM2 底部 Dock 去掉重复钉图/复制", ok_am2, f"order_tail={order[-3:]}")

    # AM3 变换 / 缩放两组下拉命令都带按钮图标
    icons_ok = []
    for grp, names in (("transform", ("顺旋", "逆旋", "左右", "上下")),
                       ("view", ("放大", "缩小", "实际大小", "适应窗口"))):
        for i in range(4):
            a = ed._actions[f"{grp}{i}"]
            icons_ok.append(
                not a.icon().isNull()
                and a.icon().pixmap(_ICON_SIZE, _ICON_SIZE).width() > 0
            )
    ok_am3 = all(icons_ok) and "QAction(toolbar_icon(icon_name)" in src_e
    record("AM3 下拉命令全部带图标", ok_am3, f"icons={icons_ok}")

    # AM4 箭头图标头部用当前墨色绘制（浅底可见），与直线有差异
    def icon_img(name):
        pm = QPixmap(_ICON_SIZE, _ICON_SIZE)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _draw_icon(name, p)
        p.end()
        return pm.toImage()

    arrow, line = icon_img("arrow"), icon_img("line")
    diff = sum(1 for y in range(_ICON_SIZE) for x in range(_ICON_SIZE)
               if arrow.pixelColor(x, y).rgba() != line.pixelColor(x, y).rgba())
    ok_am4 = diff > 20 and "p.setBrush(QBrush(QColor(_ICON_INK)))" in read_source(
        "snapeditor.py")
    record("AM4 箭头图标清晰（头部与主色一致）", ok_am4, f"diff={diff}")

    # AM5 文字背景圆角继续加大（>= 12）
    ok_am5 = TEXT_BG_RADIUS >= 12
    record("AM5 文字背景圆角加大", ok_am5, f"radius={TEXT_BG_RADIUS}")

    # AM6 单元格内两行文字合并成一个单元格（不再是两行）、按 y 顺序
    wrap_lines = [
        # 第一行：中/右两列各跨两行，左侧标签垂直居中——真实表格的典型排版
        {"text": "后端开发、Java/Web开发、测试开发、移", "box": [160, 68, 420, 85]},
        {"text": "网络工程师、网络规划与设计、系统运", "box": [456, 69, 700, 84]},
        {"text": "主流对口岗位", "box": [16, 79, 105, 98]},
        {"text": "动开发、嵌入式、数据/AI应用", "box": [157, 92, 351, 110]},
        {"text": "维、网络运维、网络安全、技术支持", "box": [456, 92, 685, 108]},
        # 第二行：普通单行（表格判定要求至少两行）
        {"text": "典型雇主", "box": [16, 140, 105, 158]},
        {"text": "互联网公司", "box": [157, 140, 351, 158]},
        {"text": "运营商", "box": [456, 140, 685, 158]},
    ]
    groups = _group_ocr_rows(wrap_lines)
    layout = _ocr_table_layout(wrap_lines)
    tsv = _ocr_copy_text(wrap_lines)
    ok_am6 = (
        len(groups) == 2
        and layout is not None and len(layout[0]) == 2
        and layout[0][0][0] == "主流对口岗位"
        and layout[0][0][1] == "后端开发、Java/Web开发、测试开发、移动开发、嵌入式、数据/AI应用"
        and layout[0][0][2].startswith("网络工程师、网络规划与设计、系统运维")
        and len(tsv.splitlines()) == 2 and all(r.count("\t") == 2 for r in tsv.splitlines())
    )
    record("AM6 单元格内多行文字合并为单格", ok_am6, f"rows={len(groups)} tsv={tsv!r}")

    # AM7 真实多列表格结构不被破坏（3 行 3 列）
    table = [
        {"text": "A1", "box": [10, 10, 60, 28]},
        {"text": "B1", "box": [110, 10, 160, 28]},
        {"text": "C1", "box": [210, 10, 260, 28]},
        {"text": "A2", "box": [10, 50, 60, 68]},
        {"text": "B2", "box": [110, 50, 160, 68]},
        {"text": "C2", "box": [210, 50, 260, 68]},
    ]
    lay = _ocr_table_layout(table)
    ok_am7 = lay is not None and len(lay[0]) == 2 and len(lay[0][0]) == 3
    record("AM7 多行多列表格结构正确", ok_am7,
           f"grid={lay[0] if lay else None}")

    ed.hide()
    ed.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v42_confirm_at_cursor_and_top_dock() -> None:
    """Stage AN：v42 确认条浮在鼠标位置 + 顶部按钮装进 Dock 同款容器。"""
    import sys
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from snap_editor import EditorWindow
    from snapeditor import Overlay

    print("\n--- Stage AN: v42 确认条鼠标定位 / 顶部 Dock 容器 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    base = QImage(800, 600, QImage.Format_RGB32)
    base.fill(QColor("#ffffff"))

    # AN1 选择结束时传入鼠标位置 near → v43「确定」中心对准鼠标 x、条在鼠标下方
    ov = Overlay(base, dpr=1.0)
    ov.resize(800, 600)
    ov._apply_selection(QRect(50, 40, 200, 150), near=QPoint(240, 180))
    g = ov.toolbar.geometry()
    conf = ov.toolbar._actions["确定"]
    left = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = g.x() + left + conf.sizeHint().width() / 2
    ok_an1 = (
        ov._confirm_mode is True
        and ov._confirm_pos == QPoint(240, 180)
        and conf_cx == 240 and g.y() == 194
    )
    record("AN1 选择完成确定按钮对准鼠标", ok_an1,
           f"geom=({g.x()},{g.y()}) 确定中心x={conf_cx:.0f} anchor={ov._confirm_pos}")

    # AN2 后续无参重定位不漂移（仍在鼠标锚点处）
    ov.sel = QRect(300, 300, 200, 150)   # 模拟选区被移动
    ov._place_toolbar()
    g2 = ov.toolbar.geometry()
    ok_an2 = (g2 == g)
    record("AN2 确认条不随选区/鼠标漂移", ok_an2,
           f"before=({g.x()},{g.y()}) after=({g2.x()},{g2.y()})")

    # AN3 鼠标在屏幕右下角 → 贴边收缩，整条完整可见、不镜像到对角
    ov2 = Overlay(base, dpr=1.0)
    ov2.resize(800, 600)
    ov2._apply_selection(QRect(600, 500, 150, 80), near=QPoint(790, 590))
    g3 = ov2.toolbar.geometry()
    ok_an3 = (
        0 <= g3.x() and 0 <= g3.y()
        and g3.x() + g3.width() <= 800
        and g3.y() + g3.height() <= 600
        and g3.x() > 400 and g3.y() > 300      # 没有被翻到左上角
    )
    record("AN3 鼠标靠右下角时贴边收缩不镜像", ok_an3,
           f"geom=({g3.x()},{g3.y()},{g3.width()},{g3.height()})")

    # AN4 无鼠标锚点（窗口/全屏截图）→ 退回选区下方定位
    ov3 = Overlay(base, dpr=1.0)
    ov3.resize(800, 600)
    ov3._confirm_mode = True
    ov3.toolbar.set_phase("confirm")   # 与真实 set_confirm_mode 流程一致
    ov3._confirm_pos = None
    ov3.sel = QRect(50, 40, 200, 150)
    ov3._place_toolbar()
    g4 = ov3.toolbar.geometry()
    ok_an4 = (
        ov3._confirm_pos is None
        and g4.x() == 50 and g4.y() == ov3.sel.bottom() + 14
    )
    record("AN4 无鼠标锚点退回选区下方", ok_an4,
           f"geom=({g4.x()},{g4.y()}) 期望(50,{ov3.sel.bottom()+14})")

    # AN5 teardown 清理鼠标锚点
    ov._teardown()
    ok_an5 = ov._confirm_pos is None and ov._confirm_mode is False
    record("AN5 关闭确认态清理鼠标锚点", ok_an5,
           f"pos={ov._confirm_pos} mode={ov._confirm_mode}")

    # AN6 顶部动作按钮装进与底部 Dock 完全相同风格的圆角容器
    img2 = QImage(500, 320, QImage.Format_RGB32)
    img2.fill(QColor("#ffffff"))
    ed = EditorWindow(img2, [], None)
    ed.show()
    app.processEvents()
    td = ed._top_dock
    bd = ed.canvas.toolbar
    ok_an6 = (
        td.objectName() == "dock"
        and td.styleSheet() == bd.styleSheet()
        and td.height() == bd.height() == 52
        and td.width() > 0
        and len(ed._top_buttons) == 13
        and all(b.parent() is td and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
    )
    record("AN6 顶部按钮装进 Dock 同款圆角容器", ok_an6,
           f"topDock=({td.objectName()},{td.width()}x{td.height()}) bottomDock={bd.height()}")

    ed.hide()
    ed.deleteLater()
    for w in (ov, ov2, ov3):
        w.hide()
        w.deleteLater()
    app.processEvents()

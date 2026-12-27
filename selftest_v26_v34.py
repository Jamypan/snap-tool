# -*- coding: utf-8 -*-
"""v26~v34：复制按钮、预热、画笔平滑、贴图。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v26_copy_button、test_v27_copy_closes_windows、test_v28_warmup_and_input_gate、test_v31_sticky_tools_and_single_instance、test_v32_pen_smoothing、test_v33_pen_smooth_levels、test_v34_pin_to_desktop
"""
from __future__ import annotations

from selftest_common import (
    QEvent, QPoint, QRect, Qt, QColor, QImage,
    QMouseEvent, QApplication, Overlay, Canvas, record, make_image,
)




def test_v26_copy_button() -> None:
    print("\n--- Stage Z: v26 确认阶段复制按钮 ---")
    import inspect
    from pathlib import Path
    from unittest.mock import MagicMock

    import snap as snapmod
    import i18n
    import i18n_docs
    from snapeditor import Shape

    # Z1 确认模式（v43）：顺序「确定 / 复制 / 钉在桌面 / ✕取消」，取字已去掉
    base = QImage(400, 200, QImage.Format_RGB32)
    base.fill(QColor(30, 120, 220))
    ov = Overlay(base, dpr=2.0)
    ov.resize(200, 100)
    ov.toolbar.set_confirm_mode(True)
    shown = [k for k in ov.toolbar._actions if not ov.toolbar._actions[k].isHidden()]
    # 按真实布局顺序（不是 dict 顺序）检查左右位置
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if w is None:
            continue
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    ok_z1 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and "取字" not in shown
        and all(k not in shown for k in ("撤销", "保存", "长截图"))
    )
    record("Z1 确认模式顺序确定/复制/钉图/取消", ok_z1, f"order={order} shown={shown}")
    ov.toolbar.set_confirm_mode(False)

    # Z2/Z3 点复制：发原图（不含标注），不进编辑器
    ov2 = Overlay(base, dpr=2.0)
    ov2.resize(200, 100)
    ov2.sel = QRect(50, 40, 60, 30)
    ov2._mode = "editing"
    ov2.shapes = [Shape(kind="rect", rect=QRect(50, 40, 30, 20), color=QColor(255, 0, 0))]
    got: dict = {}
    ov2.copy_only.connect(lambda im: got.setdefault("img", im.copy()))
    ov2.to_editor.connect(lambda *_: got.setdefault("editor", True))
    ov2._copy_only()
    expect = base.copy(QRect(100, 80, 120, 60))
    im = got.get("img")
    ok_z2 = (
        im is not None
        and im.size() == expect.size()
        and im.pixelColor(0, 0) == expect.pixelColor(0, 0)
    )
    record("Z2 复制按钮发出原图（不含标注）", ok_z2,
           f"size={im.size() if im else None} expect={expect.size()}")
    ok_z3 = not got.get("editor", False) and ov2._confirm_mode is False
    record("Z3 点复制不进编辑器、遮罩确认态复位", ok_z3,
           f"editor={got.get('editor', False)} confirm={ov2._confirm_mode}")

    # Z4 App 收到信号：写剪贴板 + 关闭遮罩
    fake = MagicMock()
    cimg = QImage(64, 32, QImage.Format_RGB32)
    cimg.fill(QColor(9, 8, 7))
    snapmod.App._on_copy_only(fake, cimg)
    snapmod.App._copy_to_clipboard(cimg)
    clip = QApplication.clipboard().image()
    ok_z4 = (
        fake._copy_to_clipboard.called
        and fake._copy_to_clipboard.call_args[0][0].size() == cimg.size()
        and fake._close_overlay.called
        and clip.size() == cimg.size()
        and clip.pixelColor(1, 1) == cimg.pixelColor(1, 1)
    )
    record("Z4 App 复制并关闭遮罩、剪贴板内容正确", ok_z4,
           f"clip={clip.size()} close={fake._close_overlay.called}")

    # Z5 全屏直截 / 长截图完成路径也自动复制
    src_init = inspect.getsource(snapmod.App._begin_capture)
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    src_overlay_init = inspect.getsource(snapmod.Overlay.__init__)
    src_copy = inspect.getsource(snapmod.Overlay._copy_only)
    ok_z5 = (
        "self.overlay.copy_only.connect(self._on_copy_only)" in src_init
        and "self.toolbar.copy_clicked.connect(self._copy_only)" in src_overlay_init
        and "self.raw_crop()" in src_copy
        and "self._copy_to_clipboard(qimg)" in src_long
        and "self._open_editor(qimg, [])" in src_long
    )
    record("Z5 全屏/长截图完成自动复制接线", ok_z5,
           f"init={src_init.count('copy_only')} long={src_long.count('_copy_to_clipboard')}")

    # Z6 文档同步
    readme = Path("README.md").read_text(encoding="utf-8")
    help_zh = Path("snapui.py").read_text(encoding="utf-8")
    marks = {
        "en": "far left of the toolbar", "ja": "ツールバー左端",
        "ko": "도구 모음 맨 왼쪽", "fr": "tout à gauche",
        "de": "ganz links", "es": "a la izquierda",
        "zh_TW": "工具條最左側",
    }
    bad = [c for c, m in marks.items() if m not in i18n_docs.help_html(c)]
    ok_z6 = (
        not bad
        and "v26" in readme and "不打开程序窗口" in readme
        and "不打开编辑器" in help_zh
    )
    record("Z6 README / 中文帮助 / 7 语言帮助同步", ok_z6,
           f"bad={bad} readme={'v26' in readme}")


def test_v27_copy_closes_windows() -> None:
    print("\n--- Stage AA: v27 复制关两窗 / 打勾开编辑器 ---")
    import inspect
    from pathlib import Path
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import snap as snapmod
    from snap_editor import EditorWindow

    # AA1 复制路径：复制原图 + 不恢复旧窗口 + 关编辑器 + 隐藏主窗口
    fake = MagicMock()
    fake._hidden_windows = ["stale"]
    cimg = QImage(48, 24, QImage.Format_RGB32)
    cimg.fill(QColor(5, 6, 7))
    snapmod.App._on_copy_only(fake, cimg)
    fake._close_overlay.assert_called_once_with(restore=False)
    ok_aa1 = (
        fake._copy_to_clipboard.called
        and fake._close_editor_silently.called
        and fake.main_window.hide.called
        and fake._hidden_windows == []
    )
    record("AA1 复制关闭截图编辑与截屏助手、不恢复旧窗口", ok_aa1,
           f"restore={fake._close_overlay.call_args} "
           f"editor={fake._close_editor_silently.called} "
           f"main_hide={fake.main_window.hide.called} hidden={fake._hidden_windows}")

    # AA2 关闭旧编辑器先断开 closed 回调，避免主窗口被弹回来
    ed = MagicMock()
    fake2 = MagicMock()
    fake2.editor = ed
    snapmod.App._close_editor_silently(fake2)
    ok_aa2 = (
        fake2.editor is None
        and ed.closed.disconnect.called
        and ed.close.called
        and ed.deleteLater.called
        and not fake2._on_editor_closed.called
    )
    record("AA2 关闭编辑器先断开 closed 回调", ok_aa2,
           f"editor={fake2.editor} disconnect={ed.closed.disconnect.called} "
           f"close={ed.close.called}")

    # AA3 真实编辑器：silent close 不触发回调且窗口隐藏
    real_ed = EditorWindow(QImage(80, 60, QImage.Format_RGB32), [], Path("."))
    holder = SimpleNamespace(editor=real_ed, calls=0)
    def _on_closed() -> None:
        holder.calls += 1
    holder._on_editor_closed = _on_closed
    real_ed.closed.connect(_on_closed)
    real_ed.show()
    snapmod.App._close_editor_silently(holder)
    ok_aa3 = holder.editor is None and holder.calls == 0 and not real_ed.isVisible()
    record("AA3 真实编辑器关闭后回调未触发且窗口隐藏", ok_aa3,
           f"calls={holder.calls} visible={real_ed.isVisible()}")
    real_ed.deleteLater()

    # AA4 打勾路径：隐藏主窗口 + 打开编辑器
    fake3 = MagicMock()
    fake3.overlay = MagicMock()
    fake3.editor = MagicMock()
    fake3._hidden_windows = []
    snapmod.App._on_to_editor(fake3, cimg, [])
    ok_aa4 = fake3.main_window.hide.called and fake3._open_editor.called
    record("AA4 打勾打开截图编辑窗口并保持主窗口隐藏", ok_aa4,
           f"hide={fake3.main_window.hide.called} open={fake3._open_editor.called}")

    # AA5 源码接线锁定
    src_copy = inspect.getsource(snapmod.App._on_copy_only)
    src_silent = inspect.getsource(snapmod.App._close_editor_silently)
    src_open = inspect.getsource(snapmod.App._open_editor)
    src_to = inspect.getsource(snapmod.App._on_to_editor)
    ok_aa5 = (
        "_close_overlay(restore=False)" in src_copy
        and "self.main_window.hide()" in src_copy
        and "self.editor = None" in src_silent
        and "closed.disconnect" in src_silent
        and "self._close_editor_silently()" in src_open
        and "self.main_window.hide()" in src_to
        and "self._open_editor(base_img, shapes)" in src_to
    )
    record("AA5 复制 / 打勾两条路径源码接线正确", ok_aa5,
           f"copy_restore={src_copy.count('restore=False')} "
           f"to_hide={src_to.count('main_window.hide')}")

    # AA6 文档同步
    readme = Path("README.md").read_text(encoding="utf-8")
    help_zh = Path("snapui.py").read_text(encoding="utf-8")
    docs = Path("i18n_docs.py").read_text(encoding="utf-8")
    marks = ("v27", "v40", "v41", "v42", "v43", "v44", "v45", "v46",
             "关闭截图编辑与截屏助手两个窗口",
             "合计 250 项", "合计 368 项", "合计 375 项", "合计 381 项", "合计 386 项",
             "合计 392 项", "合计 398 项", "合计 406 项", "dist/v16", "dist/v41",
             "dist/v42", "dist/v43", "dist/v44", "dist/v45", "dist/v46")
    missing = [m for m in marks if m not in readme]
    # v38 新界面在 8 语言文档里都要出现对应说法
    lang_marks = ("command panel", "コマンドパネル", "명령 패널",
                  "panneau de commandes", "Befehlsfenster",
                  "panel de comandos", "命令面板")
    missing_lang = [m for m in lang_marks if m not in docs]
    ok_aa6 = (
        not missing
        and not missing_lang
        and "并关闭截图编辑与截屏助手两个窗口" in help_zh
        and "才打开截图编辑窗口" in help_zh
        and "悬浮条" in help_zh and "命令面板" in help_zh and "确认条" in help_zh
    )
    record("AA6 README / 中文帮助同步 v27 复制即关 + v38 新界面", ok_aa6,
           f"missing={missing} lang={missing_lang}")


def test_v28_warmup_and_input_gate() -> None:
    print("\n--- Stage AB: v28 启动预热 + 首帧输入门闩 ---")
    import inspect
    from pathlib import Path
    from unittest.mock import MagicMock

    from PySide6.QtWidgets import QApplication

    import snap as snapmod

    def ov_ev(typ, p: QPoint):
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    # AB1 门闩默认开放：直接构造的 Overlay 可立即接收鼠标（兼容既有自测）
    ov = Overlay(QImage(200, 100, QImage.Format_RGB32), dpr=1.0)
    ov.resize(200, 100)
    ok_ab1 = ov._ready is True
    record("AB1 Overlay 默认输入开放（不破坏离线自测）", ok_ab1,
           f"ready={ov._ready}")

    # AB2 lock_input 上闩 + 等待光标；上闩后鼠标按下被吞、不进入 selecting
    ov.lock_input()
    ov._mode = "idle"
    ov.mousePressEvent(ov_ev(QEvent.Type.MouseButtonPress, QPoint(40, 30)))
    ok_ab2a = (
        ov._ready is False
        and ov.cursor().shape() == Qt.WaitCursor
        and ov._mode == "idle"
        and ov.sel is None
    )
    record("AB2 上闩后吞掉鼠标按下、无选区、显示等待光标", ok_ab2a,
           f"ready={ov._ready} cursor={ov.cursor().shape()} mode={ov._mode} sel={ov.sel}")

    # AB3 移动同样被吞（不产生 hover / 不改光标）
    ov.mouseMoveEvent(ov_ev(QEvent.Type.MouseMove, QPoint(90, 60)))
    ok_ab3 = ov._ready is False and ov._mode == "idle"
    record("AB3 上闩后吞掉鼠标移动", ok_ab3, f"mode={ov._mode}")

    # AB4 真正绘制一帧后 unlock_input 由 paintEvent 调度；直接验证解锁恢复十字
    ov.unlock_input()
    ok_ab4 = ov._ready is True and ov.cursor().shape() == Qt.CrossCursor
    record("AB4 解锁后恢复十字光标与输入", ok_ab4,
           f"ready={ov._ready} cursor={ov.cursor().shape()}")
    ov.close()

    # AB5 paintEvent 末尾确实挂了解锁调度（两种模式分支都要有）
    src_paint = inspect.getsource(Overlay.paintEvent)
    src_press = inspect.getsource(Overlay.mousePressEvent)
    src_move = inspect.getsource(Overlay.mouseMoveEvent)
    src_release = inspect.getsource(Overlay.mouseReleaseEvent)
    ok_ab5 = (
        src_paint.count("QTimer.singleShot(0, self.unlock_input)") == 2
        and "if not self._ready:" in src_press
        and "if not self._ready:" in src_move
        and "if not self._ready:" in src_release
    )
    record("AB5 两个绘制分支 + 三个鼠标入口都接了门闩/解锁", ok_ab5,
           f"unlock_sched={src_paint.count('unlock_input')} "
           f"guards={sum('if not self._ready:' in s for s in (src_press, src_move, src_release))}")

    # AB6 宿主流程：show 前上闩、show 后同步 repaint
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    lock_pos = src_begin.find("lock_input()")
    repaint_pos = src_begin.find("repaint()")
    show_pos = src_begin.find("self.overlay.show()")
    ok_ab6 = (
        lock_pos > 0 and repaint_pos > lock_pos and show_pos > lock_pos
        and repaint_pos > show_pos
    )
    record("AB6 宿主 show 前上闩、show 后同步 repaint", ok_ab6,
           f"lock={lock_pos} show={show_pos} repaint={repaint_pos}")

    # AB7 启动预热方法存在，且用 singleShot(0) 调度、不阻塞启动
    src_init = inspect.getsource(snapmod.App.__init__)
    src_warm = inspect.getsource(snapmod.App._warmup)
    ok_ab7 = (
        "QTimer.singleShot(0, self._warmup)" in src_init
        and "probe.render(surface)" in src_warm
        and "Overlay(warm_img" in src_warm
        and "grab_region" in src_warm
        and "except Exception" in src_warm
    )
    record("AB7 启动预热构造+离屏绘制+抓屏后端且异常吞掉", ok_ab7,
           f"scheduled={'self._warmup' in src_init} render={'render' in src_warm}")

    # AB8 预热真的能跑通（离屏环境不应抛异常、不应留下可见窗口）
    fake = MagicMock()
    try:
        snapmod.App._warmup(fake)
        warm_ok = True
    except Exception as exc:  # noqa: BLE001
        warm_ok = False
        warm_err = repr(exc)
    ok_ab8 = warm_ok
    record("AB8 预热离屏空跑无异常", ok_ab8,
           f"ok={warm_ok} {'' if warm_ok else warm_err}")

    # AB9 lock_input 带兜底 timer，异常时也能解锁不卡死
    src_lock = inspect.getsource(Overlay.lock_input)
    ok_ab9 = "QTimer.singleShot(200, self.unlock_input)" in src_lock
    record("AB9 上闩带 200ms 兜底解锁，绝不卡死输入", ok_ab9,
           f"fallback={'singleShot(200' in src_lock}")

    # AB10 行为级：完整走一遍 上闩→show→绘制→事件循环→自动解锁
    ov2 = Overlay(QImage(120, 80, QImage.Format_RGB32), 1.0)
    ov2.setGeometry(0, 0, 120, 80)
    ov2.lock_input()
    ov2.show()
    ov2.update()
    app = QApplication.instance()
    app.processEvents()
    app.processEvents()
    ok_ab10 = ov2._ready is True and ov2.cursor().shape() == Qt.CrossCursor
    record("AB10 首帧绘制后经事件循环自动解锁（行为级）", ok_ab10,
           f"ready={ov2._ready} cursor={ov2.cursor().shape()}")
    ov2.close()

    # AB11 README 仍保留 v28 预热特性描述（历史版本记录，不写死当前总数）
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ab11 = "v28" in readme and "预热" in readme
    record("AB11 README 保留 v28 预热特性记录", ok_ab11,
           f"v28={'v28' in readme} warmup={'预热' in readme}")


def test_v31_sticky_tools_and_single_instance() -> None:
    print("\n--- Stage AC: v31 工具粘滞 + 单实例不弹框 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPoint, QRect
    from PySide6.QtGui import QImage, QMouseEvent
    from PySide6.QtWidgets import QApplication

    import snap as snapmod
    from snapeditor import Overlay, Toolbar
    from snap_editor import Canvas

    def mk_ev(typ, p: QPoint, button=Qt.LeftButton):
        return QMouseEvent(typ, QPoint(p), QPoint(p), button,
                           button, Qt.NoModifier)

    # AC1 工具条：点不同工具=切换；再点当前工具=取消回 select
    tb = Toolbar(None)
    tb._on_tool("arrow")
    ok_ac1a = tb.current == "arrow" and tb._buttons["arrow"].isChecked()
    tb._on_tool("arrow")  # 再次点击同一工具 → 取消
    ok_ac1b = tb.current == "select" and not tb._buttons["arrow"].isChecked()
    tb._on_tool("rect")
    ok_ac1c = tb.current == "rect" and tb._buttons["rect"].isChecked()
    record("AC1 工具条切换/再次点击取消/切回选择", ok_ac1a and ok_ac1b and ok_ac1c,
           f"a={ok_ac1a} b={ok_ac1b} c={ok_ac1c}")
    tb.close()

    # AC2 行为级 Canvas：画完一个箭头仍保持 arrow 工具，可接着画第二个
    base = make_image(160, 100)
    cv = Canvas(base, [], None)
    cv._set_tool("arrow")
    # 第一个箭头
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(60, 60)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(60, 60)))
    after_first = (len(cv.shapes), cv._tool)
    # 第二个箭头（同一次工具会话内）
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(80, 30)))
    cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(130, 70)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(130, 70)))
    after_second = (len(cv.shapes), cv._tool)
    ok_ac2 = (
        after_first == (1, "arrow")
        and after_second == (2, "arrow")
    )
    record("AC2 Canvas 连续画两个箭头且保持工具", ok_ac2,
           f"first={after_first} second={after_second}")
    cv.close()

    # AC3 行为级 Overlay：画完矩形仍保持 rect 工具（遮罩内粘滞同样生效）
    ov = Overlay(QImage(200, 120, QImage.Format_RGB32), dpr=1.0)
    ov.setGeometry(0, 0, 200, 120)
    ov._mode = "editing"             # 选区确认后的编辑态，允许选区内绘制
    ov._tool = "rect"
    ov.sel = QRect(0, 0, 200, 120)
    ov.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    ov.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(60, 60)))
    ov.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(60, 60)))
    ok_ac3 = len(ov.shapes) == 1 and ov._tool == "rect"
    record("AC3 Overlay 画完矩形保持 rect 工具", ok_ac3,
           f"shapes={len(ov.shapes)} tool={ov._tool}")

    # AC4 右键结束粘滞：Overlay 右键回 select、不取消截图
    ov.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(100, 90),
                             Qt.RightButton))
    ok_ac4 = ov._tool == "select" and ov.sel is not None
    record("AC4 Overlay 右键结束工具回 select 且不取消截图", ok_ac4,
           f"tool={ov._tool} sel={ov.sel}")
    ov.close()

    # AC5 行为级 Canvas：右键结束工具回 select，编辑器不关
    cv2 = Canvas(make_image(160, 100), [], None)
    cv2._set_tool("ellipse")
    cv2.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(30, 30),
                              Qt.RightButton))
    ok_ac5 = cv2._tool == "select" and cv2.isVisible() is False  # 未建立窗口，仅验证工具态
    record("AC5 Canvas 右键结束工具回 select", ok_ac5,
           f"tool={cv2._tool}")
    cv2.close()

    # AC6 文字提交后保持文字工具（两处源码接线）
    src_ov_commit = inspect.getsource(Overlay._commit_text)
    src_cv_commit = inspect.getsource(Canvas._commit_text)
    ok_ac6 = (
        "_set_tool(\"select\")" not in src_ov_commit
        and "_set_tool(\"select\")" not in src_cv_commit
    )
    record("AC6 文字提交后不切回 select（覆盖两编辑器）", ok_ac6,
           f"ov={'select' in src_ov_commit} cv={'select' in src_cv_commit}")

    # AC7 绘制完成后不切回 select（两处 mouseReleaseEvent 源码）
    src_ov_rel = inspect.getsource(Overlay.mouseReleaseEvent)
    src_cv_rel = inspect.getsource(Canvas.mouseReleaseEvent)
    ok_ac7 = (
        "self.toolbar._on_tool(\"select\")" not in src_ov_rel
        and "self.toolbar._on_tool(\"select\")" not in src_cv_rel
    )
    record("AC7 绘制完成不切回 select（覆盖两编辑器）", ok_ac7,
           f"ov={'on_tool' in src_ov_rel} cv={'on_tool' in src_cv_rel}")

    # AC8 单实例：默认路径不弹对话框，signal_existing 后直接返回 False
    src_resolve = inspect.getsource(snapmod._resolve_existing_instance)
    default_block = src_resolve.split("if not restart:")[1].split("killed =")[0]
    ok_ac8 = (
        "MessageBoxW" not in default_block
        and "return False" in default_block
        and "signal_existing()" in src_resolve
    )
    record("AC8 单实例默认唤醒不弹框、直接退出新进程", ok_ac8,
           f"no_dialog={'MessageBoxW' not in default_block} "
           f"returns_false={'return False' in default_block}")

    # AC9 显式 --restart 仍保留重启链路
    restart_block = src_resolve.split("killed =")[1]
    ok_ac9 = "kill_recorded" in restart_block and "return True" in restart_block
    record("AC9 显式 --restart 保留强制重启链路", ok_ac9,
           f"kill={'kill_recorded' in restart_block}")

    # AC10 7 种绘制工具都在 TOOLS 中（粘滞覆盖全部标注命令）
    from snapeditor import TOOLS
    tool_keys = {k for k, _ in TOOLS}
    need = {"rect", "ellipse", "arrow", "line", "pen", "mosaic", "text"}
    ok_ac10 = need.issubset(tool_keys)
    record("AC10 七种标注工具全部纳入粘滞", ok_ac10,
           f"tools={sorted(tool_keys)}")

    # AC11 README 同步到 v31 / 工具粘滞与单实例行为
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ac11 = (
        "v31" in readme
        and "粘滞" in readme
        and "不再弹" in readme
    )
    record("AC11 README 同步 v31 工具粘滞与单实例行为", ok_ac11,
           f"v31={'v31' in readme} sticky={'粘滞' in readme} "
           f"nodlg={'不再弹' in readme}")


# ---------------------------------------------------------------------------
def test_v32_pen_smoothing() -> None:
    print("\n--- Stage AD: v32 画笔笔迹平滑 ---")
    from pathlib import Path
    import random

    from PySide6.QtCore import QEvent, QPoint, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    from snapeditor import _smooth_polyline

    def mk_ev(typ, p: QPoint, button=Qt.LeftButton):
        return QMouseEvent(typ, QPoint(p), QPoint(p), button,
                           button, Qt.NoModifier)

    # AD1 平滑函数存在，返回 QPainterPath 且首尾锚点精确
    path = _smooth_polyline(QPointF(0, 0), [QPointF(10, 5), QPointF(20, 0)],
                            QPointF(30, 5))
    ok_ad1 = (
        hasattr(path, "elementCount") and path.elementCount() > 0
        and path.pointAtPercent(0) == QPointF(0, 0)
        and path.pointAtPercent(1) == QPointF(30, 5)
    )
    record("AD1 平滑路径首尾锚点精确保留", ok_ad1,
           f"start={path.pointAtPercent(0)} end={path.pointAtPercent(1)}")

    # AD2 路径含有曲线段（不再是逐点直线折线）
    types = [path.elementAt(i).type for i in range(path.elementCount())]
    has_curve = any("CurveTo" in str(t) for t in types)
    record("AD2 画笔路径使用贝塞尔曲线段", has_curve,
           f"types={[str(t).split('.')[-1] for t in types]}")

    # AD3 行为级：模拟真实手抖（水平线 ±2px 高频抖动），平滑后相邻抖动明显下降
    random.seed(7)
    shaky = [QPointF(0, 100)]
    x = 0
    for _ in range(30):
        x += 3
        shaky.append(QPointF(x, 100 + random.choice([-2, -1, -1, 0, 0, 0, 1, 1, 2])))
    sm = _smooth_polyline(shaky[0], shaky[1:-1], shaky[-1])
    curve_pts = [sm.pointAtPercent(i / 60) for i in range(61)]

    def avg_dy(seq):
        return sum(abs(seq[i + 1].y() - seq[i].y()) for i in range(len(seq) - 1)) / (len(seq) - 1)

    raw_jitter, smooth_jitter = avg_dy(shaky), avg_dy(curve_pts)
    ok_ad3 = smooth_jitter < raw_jitter * 0.5
    record("AD3 手抖锯齿被平顺（相邻抖动降幅>50%）", ok_ad3,
           f"raw={raw_jitter:.2f}px smooth={smooth_jitter:.2f}px")

    # AD4 两个编辑器 mouseMove 都做了最小间距过滤（丢弃几乎重合的采样点）
    import inspect
    from snapeditor import Overlay as Ovl
    from snap_editor import Canvas as Cvs
    src_ov = inspect.getsource(Ovl.mouseMoveEvent)
    src_cv = inspect.getsource(Cvs.mouseMoveEvent)
    ok_ad4 = (
        "manhattanLength() >= pen_smooth_min_step()" in src_ov
        and "manhattanLength() >= pen_smooth_min_step()" in src_cv
    )
    record("AD4 两编辑器采集端都过滤重合抖动点", ok_ad4,
           f"overlay={'pen_smooth_min_step' in src_ov} canvas={'pen_smooth_min_step' in src_cv}")

    # AD5 行为级：密集微抖点被真实丢弃（1px 步进只保留间隔>=2的点）
    cv = Canvas(make_image(200, 120), [], None)
    cv._set_tool("pen")
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    for dx in range(1, 11):  # 每步只移动 1px
        cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(20 + dx, 20)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(30, 20)))
    stored = cv.shapes[0].points if cv.shapes else []
    # 起点 + 每隔 2px 一个 ≈ 6 个点，而非 11 个
    ok_ad5 = 4 <= len(stored) <= 7
    record("AD5 1px 微抖采样点被丢弃", ok_ad5,
           f"stored={len(stored)} pts={[ (p.x(),p.y()) for p in stored ]}")
    cv.close()

    # AD6 画笔箭头仍可用（平滑没有破坏端点切线/箭头）
    base = make_image(200, 120)
    pts = [QPointF(30, 60), QPointF(80, 40), QPointF(160, 60)]
    plain = Canvas(base, [__import__("snapeditor").Shape(
        kind="pen", points=[QPoint(int(p.x()), int(p.y())) for p in pts],
        color=QColor(255, 0, 0), width=3)], None).compose()
    arrow = Canvas(base, [__import__("snapeditor").Shape(
        kind="pen", points=[QPoint(int(p.x()), int(p.y())) for p in pts],
        color=QColor(255, 0, 0), width=3, pen_arrow_end=True)], None).compose()
    diff = 0
    for yy in range(35, 85):
        for xx in range(140, 180):
            if plain.pixelColor(xx, yy) != arrow.pixelColor(xx, yy):
                diff += 1
    record("AD6 平滑后画笔端点箭头仍正常", diff > 20, f"箭头差异像素={diff}")

    # AD7 README 同步到 v32
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ad7 = "v32" in readme and "平滑" in readme and "锯齿" in readme
    record("AD7 README 同步 v32 画笔平滑", ok_ad7,
           f"v32={'v32' in readme} smooth={'平滑' in readme}")


# ---------------------------------------------------------------------------
def test_v33_pen_smooth_levels() -> None:
    print("\n--- Stage AE: v33 画笔平滑档位可调 ---")
    import inspect
    import os
    import random
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF

    import hotkeys
    import snapeditor
    from snapeditor import (
        PEN_SMOOTH_LEVELS, PEN_SMOOTH_DEFAULT,
        get_pen_smooth, set_pen_smooth, pen_smooth_min_step,
        _smooth_polyline,
    )

    # AE1 四档齐全，默认中等
    ok_ae1 = (
        tuple(PEN_SMOOTH_LEVELS) == ("off", "low", "medium", "high")
        and PEN_SMOOTH_DEFAULT == "medium"
        and hotkeys.PEN_SMOOTH_LEVELS == PEN_SMOOTH_LEVELS
    )
    record("AE1 四档齐全且两模块档位一致，默认中等", ok_ae1,
           f"levels={PEN_SMOOTH_LEVELS} default={PEN_SMOOTH_DEFAULT}")

    # AE2 非法档位回退默认，且不崩溃
    before = get_pen_smooth()
    ok_ae2 = set_pen_smooth("bogus") is False and get_pen_smooth() == PEN_SMOOTH_DEFAULT
    set_pen_smooth(before)   # 还原，避免影响后续测试
    record("AE2 非法档位回退默认", ok_ae2, f"now={get_pen_smooth()}")

    # AE3 采集端最小间距随档位：关闭=1（不丢点），其它=2
    set_pen_smooth("off")
    step_off = pen_smooth_min_step()
    set_pen_smooth("high")
    step_high = pen_smooth_min_step()
    set_pen_smooth(PEN_SMOOTH_DEFAULT)
    ok_ae3 = step_off == 1 and step_high == 2
    record("AE3 关闭档不丢采样点，其它档去抖", ok_ae3,
           f"off={step_off} high={step_high}")

    # AE4 行为级：四档平滑强度递增（曲率单调下降）
    random.seed(7)
    pts = [QPointF(0, 100)]
    x = 0
    for _ in range(30):
        x += 3
        pts.append(QPointF(x, 100 + random.choice([-2, -1, -1, 0, 0, 0, 1, 1, 2])))

    def curvature(seq):
        return sum(abs(seq[i + 1].y() - 2 * seq[i].y() + seq[i - 1].y())
                   for i in range(1, len(seq) - 1))

    curv = {}
    for lv, radius in (("off", 0), ("low", 0), ("medium", 1), ("high", 2)):
        if lv == "off":
            seq = [QPointF(p) for p in pts]           # 原始折线
        else:
            path = _smooth_polyline(pts[0], pts[1:-1], pts[-1], radius=radius)
            seq = [path.pointAtPercent(i / 90) for i in range(91)]
        curv[lv] = curvature(seq)
    ok_ae4 = (
        curv["off"] > curv["low"] > curv["medium"] > curv["high"]
        and curv["medium"] < curv["low"] * 0.6   # 默认明显比旧版(low)平滑
    )
    record("AE4 四档曲率递减，默认比旧版明显更平滑", ok_ae4,
           f"off={curv['off']:.1f} low={curv['low']:.1f} "
           f"med={curv['medium']:.1f} high={curv['high']:.1f}")

    # AE5 持久化往返（临时配置目录，不污染真实配置）
    with tempfile.TemporaryDirectory() as td:
        os.environ["SNAPTOOL_HOME"] = td
        try:
            defaults = hotkeys.load_pen_smooth()
            roundtrip = {}
            for lv in PEN_SMOOTH_LEVELS:
                hotkeys.save_pen_smooth(lv)
                roundtrip[lv] = hotkeys.load_pen_smooth()
            # 损坏值回退
            (Path(td) / "settings.json").write_text(
                '{"pen_smooth":"garbage"}', encoding="utf-8")
            fallback = hotkeys.load_pen_smooth()
        finally:
            os.environ.pop("SNAPTOOL_HOME", None)
    ok_ae5 = (
        defaults == PEN_SMOOTH_DEFAULT
        and all(roundtrip[lv] == lv for lv in PEN_SMOOTH_LEVELS)
        and fallback == PEN_SMOOTH_DEFAULT
    )
    record("AE5 平滑档位持久化往返与损坏回退", ok_ae5,
           f"defaults={defaults} roundtrip={roundtrip} fallback={fallback}")

    # AE6 菜单接线：主窗口有子菜单、四档 action、点击发信号
    from snapui import MainWindow, make_icon, PEN_SMOOTH_LABELS
    mw = MainWindow(make_icon(), __import__("hotkeys").Hotkey(),
                    "rect", Path("."), "medium")
    fired = []
    mw.pen_smooth_changed.connect(lambda lv: fired.append(lv))
    ok_ae6a = (
        "pen_smooth" in mw._menus
        and set(mw._pen_smooth_actions) == set(PEN_SMOOTH_LEVELS)
        and mw._pen_smooth_actions["medium"].isChecked()
    )
    mw._on_pen_smooth("high")
    ok_ae6b = fired == ["high"] and mw._pen_smooth == "high"
    record("AE6 设置菜单四档勾选与信号", ok_ae6a and ok_ae6b,
           f"menu={ok_ae6a} signal={fired}")
    mw.close()

    # AE7 App 启动时读取配置并应用；菜单改动即时生效
    import snap as snapmod
    ok_ae7 = (
        "set_pen_smooth(self.pen_smooth)" in inspect.getsource(snapmod.App.__init__)
        and "pen_smooth_changed.connect(self._on_pen_smooth_changed)"
        in inspect.getsource(snapmod.App.__init__)
        and "save_pen_smooth(level)" in inspect.getsource(snapmod.App._on_pen_smooth_changed)
    )
    record("AE7 App 启动应用+菜单改动持久化的接线", ok_ae7,
           f"apply={'set_pen_smooth(self.pen_smooth)' in inspect.getsource(snapmod.App.__init__)}")

    # AE8 i18n：新增文案 8 语言齐全，占位符一致
    from i18n_data import _ROWS, LANGS
    need_keys = ("画笔平滑度", "关闭（原始线条）", "轻度", "中等", "强",
                 "画笔平滑度已设为：{level}")
    bad = []
    for k in need_keys:
        row = _ROWS.get(k)
        if not row or len(row) != len(LANGS) or any(not s for s in row):
            bad.append(k)
    row = _ROWS.get("画笔平滑度已设为：{level}", ())
    if any("{level}" not in s for s in row):
        bad.append("占位符{level}")
    record("AE8 平滑度相关文案 8 语言齐全且占位符一致", not bad, f"bad={bad}")

    # AE9 README 同步到 v33
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ae9 = "v33" in readme and "平滑度" in readme and "档" in readme
    record("AE9 README 同步 v33 可调平滑度", ok_ae9,
           f"v33={'v33' in readme} level={'平滑度' in readme}")


# ---------------------------------------------------------------------------
def test_v34_pin_to_desktop() -> None:
    print("\n--- Stage AF: v34 贴图钉在桌面 ---")
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QImage, QColor

    from pinwindow import PinWindow, MIN_SCALE, MAX_SCALE, OPACITY_STEPS
    from snapeditor import Overlay, Toolbar
    import hotkeys

    img = make_image(400, 300)

    # AF1 PinWindow 基本属性：尺寸、缩放、透明度、置顶、关闭信号
    pin = PinWindow(img)
    ok_af1a = (pin.width() >= 400 and pin.height() >= 300 and pin.scale == 1.0
               and pin.opacity_pct == 100 and pin.always_on_top is True)
    closed = []
    pin.closed.connect(lambda: closed.append(1))
    pin.zoom(1)
    zin = pin.scale
    pin.zoom(-1)
    zout = pin.scale
    pin.set_opacity(50)
    op50 = pin.opacity_pct
    pin.set_always_on_top(False)
    top_off = pin.always_on_top
    pin.close()
    ok_af1b = (zin > 1.0 and abs(zout - 1.0) < 1e-6 and op50 == 50
               and top_off is False and closed == [1])
    record("AF1 浮窗属性/缩放/透明度/置顶/关闭信号", ok_af1a and ok_af1b,
           f"zin={zin:.2f} zout={zout:.2f} op={op50} top={top_off} closed={closed}")

    # AF2 缩放钳制在 [MIN_SCALE, MAX_SCALE]
    pin2 = PinWindow(img)
    pin2.set_scale(9999)
    hi = pin2.scale
    pin2.set_scale(0.0001)
    lo = pin2.scale
    pin2.close()
    record("AF2 缩放上下限钳制", abs(hi - MAX_SCALE) < 1e-6 and abs(lo - MIN_SCALE) < 1e-6,
           f"hi={hi} lo={lo} range=[{MIN_SCALE},{MAX_SCALE}]")

    # AF3 透明度档位齐全且 set_opacity 钳制
    pin3 = PinWindow(img)
    applied = [pin3.set_opacity(p) for p in OPACITY_STEPS]
    clamped_hi = pin3.set_opacity(500)
    clamped_lo = pin3.set_opacity(-5)
    pin3.close()
    ok_af3 = (applied == list(OPACITY_STEPS) and clamped_hi == 100 and clamped_lo == 5)
    record("AF3 透明度档位与钳制", ok_af3,
           f"applied={applied} clamp=({clamped_hi},{clamped_lo})")

    # AF4 拖动移动改窗口位置
    pin4 = PinWindow(img)
    pin4.move(100, 100)
    before = pin4.pos()
    from PySide6.QtGui import QMouseEvent
    press = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(20, 20), QPoint(20, 20),
                        QPoint(120, 120), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    pin4.mousePressEvent(press)
    move = QMouseEvent(QEvent.Type.MouseMove, QPoint(60, 50), QPoint(60, 50),
                       QPoint(160, 150), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    pin4.mouseMoveEvent(move)
    after = pin4.pos()
    pin4.close()
    ok_af4 = after.x() == before.x() + 40 and after.y() == before.y() + 30
    record("AF4 左键拖动移动浮窗", ok_af4,
           f"before=({before.x()},{before.y()}) after=({after.x()},{after.y()})")

    # AF5 右键菜单含全部动作
    pin5 = PinWindow(img)
    menu = pin5._build_menu()
    texts = [a.text() for a in menu.actions()]
    submenus = [a.menu() for a in menu.actions() if a.menu() is not None]
    op_texts = [a.text() for a in submenus[0].actions()] if submenus else []
    pin5.close()
    ok_af5 = (
        any("复制" in x for x in texts)
        and any("另存" in x for x in texts)
        and any("置顶" in x for x in texts)
        and any("重置" in x for x in texts)
        and any("关闭" in x for x in texts)
        and op_texts == [f"{p}%" for p in OPACITY_STEPS]
    )
    record("AF5 右键菜单动作齐全", ok_af5,
           f"actions={texts} op={op_texts}")

    # AF6 工具条/遮罩：确认阶段有「钉在桌面」按钮，且连接 pin_requested
    tb = Toolbar(None, exclude=("顺旋", "逆旋", "左右", "上下"))
    tb.set_confirm_mode(True)
    pin_btn = tb._actions.get("钉在桌面")
    # 父工具条未 show，isVisible() 恒 False；用 isHidden() 判断显式显隐
    ok_af6a = pin_btn is not None and not pin_btn.isHidden()
    # v41：编辑器底部 Dock 不再重复钉在桌面 / 复制（顶部图标栏已有），
    # 但按钮对象仍在、信号仍连着，顶部按钮照常可用。
    from snap_editor import Canvas as _Canvas
    ed_tb = _Canvas(make_image(20, 20), [], None).toolbar
    ed_pin = ed_tb._actions.get("钉在桌面")
    ok_af6b = ed_pin is not None and ed_pin.isHidden()
    ov = Overlay(img, 1.0)
    ok_af6c = hasattr(ov, "pin_requested") and "钉在桌面" in tb._tip_keys.get("action:钉在桌面", "钉在桌面")
    # 行为级：模拟选区后点钉按钮 → 发 pin_requested
    ov.resize(600, 500)
    ov.sel = __import__("PySide6").QtCore.QRect(50, 50, 200, 150)
    fired = []
    ov.pin_requested.connect(lambda q: fired.append((q.width(), q.height())))
    ov._pin_only()
    ok_af6d = len(fired) == 1 and fired[0] == (200, 150)
    record("AF6 工具条/遮罩钉在桌面按钮与信号",
           ok_af6a and ok_af6b and ok_af6c and ok_af6d,
           f"btn={ok_af6a}/{ok_af6b} sig={ok_af6c} fired={fired}")

    # AF7 编辑器：Canvas/EditorWindow 有 pin_requested 且菜单项存在
    from snap_editor import Canvas, EditorWindow
    cv = Canvas(img, [], None)
    ok_af7a = hasattr(cv, "pin_requested")
    ew = EditorWindow(img, [], Path("."))
    ok_af7b = hasattr(ew, "pin_requested") and "钉在桌面" in ew._FILE_TEXTS
    ew.close()
    record("AF7 编辑器钉在桌面接线", ok_af7a and ok_af7b,
           f"canvas={ok_af7a} editor={ok_af7b}")

    # AF8 贴图热键持久化往返 + 默认值
    with tempfile.TemporaryDirectory() as td:
        os.environ["SNAPTOOL_HOME"] = td
        try:
            default_pin = hotkeys.load_pin_hotkey()
            hk = hotkeys.Hotkey(hotkeys.MOD_CONTROL | hotkeys.MOD_ALT, 0x50)
            saved = hotkeys.save_pin_hotkey(hk)
            loaded = hotkeys.load_pin_hotkey()
            (Path(td) / "settings.json").write_text(
                '{"pin_hotkey":{"mods":999,"vk":0}}', encoding="utf-8")
            fallback = hotkeys.load_pin_hotkey()
        finally:
            os.environ.pop("SNAPTOOL_HOME", None)
    ok_af8 = (
        default_pin.vk == 0x50 and default_pin.mods == (hotkeys.MOD_CONTROL | hotkeys.MOD_SHIFT)
        and saved is True and loaded == hk and fallback.vk == 0x50
    )
    record("AF8 贴图热键默认/持久化/非法回退", ok_af8,
           f"default={default_pin.label()} roundtrip={loaded.label()} fallback={fallback.label()}")

    # AF9 App 四入口接线（源码级）+ PinWindow 列表管理
    import inspect
    import snap as snapmod
    src_init = inspect.getsource(snapmod.App.__init__)
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    src_open_ed = inspect.getsource(snapmod.App._open_editor)
    ok_af9a = (
        "pin_hotkey" in src_init
        and "self.pins" in src_init
        and "self.overlay.pin_requested.connect(self._on_pin_requested)" in src_begin
        and "editor.pin_requested.connect(self._on_editor_pin)" in src_open_ed
        and "pin_clipboard" in src_init
    )
    # 行为级：_pin_image 建浮窗并加入列表，关闭后从列表移除
    #   用 __new__ 避免完整构造（注册全局热键 / 显示窗口 / 单实例锁干扰）
    q = snapmod.App.__new__(snapmod.App)
    q.app = QApplication.instance()
    q.pins = []
    before_n = len(q.pins)
    pinx = q._pin_image(make_image(50, 40))
    after_n = len(q.pins)
    pinx.close()
    q.app.processEvents()
    after_close = len(q.pins)
    ok_af9b = before_n == 0 and after_n == 1 and after_close == 0
    record("AF9 App 四入口接线与浮窗列表管理", ok_af9a and ok_af9b,
           f"wiring={ok_af9a} list={before_n}->{after_n}->{after_close}")

    # AF10 i18n：新文案 8 语言齐全且占位符一致
    from i18n_data import _ROWS, LANGS
    need_keys = (
        "钉在桌面", "贴图", "贴出剪贴板图片", "设置贴图热键…", "设置贴图热键 - {app}",
        "贴图热键已改为 {label}", "已把截图钉在桌面  {w}×{h}",
        "已把剪贴板图片钉在桌面  {w}×{h}", "剪贴板里没有图片，无法贴图。",
        "复制图片", "另存为…", "透明度", "保持置顶", "重置大小", "关闭贴图",
        "贴图用法", "贴图操作",
    )
    bad = []
    for k in need_keys:
        row = _ROWS.get(k)
        if not row or len(row) != len(LANGS) or any(not s for s in row):
            bad.append(k)
    for k, ph in (("设置贴图热键 - {app}", "{app}"),
                  ("贴图热键已改为 {label}", "{label}"),
                  ("已把截图钉在桌面  {w}×{h}", "{w}")):
        if any(ph not in s for s in _ROWS.get(k, ())):
            bad.append(k + ph)
    record("AF10 贴图相关文案 8 语言齐全且占位符一致", not bad, f"bad={bad}")

    # AF11 README 同步 v34
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_af11 = "v34" in readme and "贴图钉在桌面" in readme
    record("AF11 README 同步 v34 贴图钉在桌面", ok_af11,
           f"v34={'v34' in readme} pin={'贴图钉在桌面' in readme}")

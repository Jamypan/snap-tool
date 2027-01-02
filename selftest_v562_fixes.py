# -*- coding: utf-8 -*-
"""VA56.2：高级功能混用 + 磁性套索远处像素 + 套索后加入主体 的回归自测。

覆盖三类用户反馈：
1. 抠图与去水印（修复画笔）交替使用时状态互相污染，切换后功能失效；
2. 磁性套索把远离轮廓的像素也交给 GrabCut/AI 重算，内部深处被误剔出选区；
3. 磁性套索识别后使用「加入主体」有时无效（GrabCut 路径写入旧 soft / 缺底掩码）。
"""
from __future__ import annotations

from selftest_common import QApplication, record


def _make_canvas(sz: int = 200, watermark: bool = True):
    """深灰背景 + 浅色方块主体（可选红色水印块），返回 (canvas, app)。"""
    import numpy as np
    from PySide6.QtGui import QImage
    from snap_editor import Canvas

    app = QApplication.instance() or QApplication([])
    cv = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
    cv.base.fill(0xff303030)
    arr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    a = sz // 3
    arr[a:2 * a, a:2 * a, :3] = (245, 245, 245)
    if watermark:
        arr[a + 4:a + 9, a + 4:a + 9, :3] = (0, 0, 255)   # BGRA 红块
    cv.resize(600, 600)
    cv.show()
    app.processEvents()
    return cv, app


def _mouse(cv, kind, ip, button=None, buttons=None):
    from PySide6.QtCore import QEvent, QPointF, Qt
    from PySide6.QtGui import QMouseEvent

    s = cv._to_screen(ip)
    if button is None:
        button = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
    if buttons is None:
        buttons = Qt.LeftButton if kind != QEvent.MouseButtonRelease else Qt.NoButton
    return QMouseEvent(kind, QPointF(s.x(), s.y()), button, buttons, Qt.NoModifier)


def _stroke(cv, p0, p1, button=None) -> None:
    from PySide6.QtCore import QEvent, Qt

    cv.mousePressEvent(_mouse(cv, QEvent.MouseButtonPress, p0, button))
    cv.mouseMoveEvent(_mouse(cv, QEvent.MouseMove, p1, Qt.NoButton,
                             Qt.LeftButton if button is None else Qt.MiddleButton))
    cv.mouseReleaseEvent(_mouse(cv, QEvent.MouseButtonRelease, p1, button))


def _alpha(cv, x: int, y: int) -> int:
    import numpy as np

    h, w = cv.base.height(), cv.base.width()
    arr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(h, w, 4)
    return int(arr[y, x, 3])


def _lasso(cv, pts) -> None:
    """点击式磁性套索：点起点 → 移动轨迹 → 点回起点闭合。"""
    from PySide6.QtCore import QEvent, Qt

    cv.mousePressEvent(_mouse(cv, QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(_mouse(cv, QEvent.MouseButtonRelease, pts[0]))
    for p in pts[1:]:
        cv.mouseMoveEvent(_mouse(cv, QEvent.MouseMove, p, Qt.NoButton, Qt.NoButton))
    cv.mousePressEvent(_mouse(cv, QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(_mouse(cv, QEvent.MouseButtonRelease, pts[0]))
    QApplication.processEvents()


def test_v562_mix_matte_heal() -> None:
    """VA56.2：抠图与去水印（修复画笔）可以任意顺序交替使用，状态互不污染。"""
    import numpy as np
    from PySide6.QtCore import QPoint, Qt

    # ---- 顺序 A：抠图（不点完成）→ 切到修复画笔 → 平移不丢涂抹 → 去水印 → 再抠图
    cv, app = _make_canvas(200)
    cv.toolbar._on_tool("matte")
    app.processEvents()
    det1 = cv._matte_preview is not None
    app1 = cv.apply_matte()
    panel2 = (cv._matte_active and cv.style_panel.isVisible()
              and cv.style_panel._matte_stage2)
    # 不点「完成抠图」，直接切去修复画笔
    cv.toolbar._on_tool("heal")
    app.processEvents()
    cleared1 = (cv._tool == "heal" and not cv._matte_active
                and cv._matte_preview is None and cv._matte_source is None)
    # 涂水印，再中键平移（旧实现会在松手时重跑 _set_tool 把遮罩清掉）
    _stroke(cv, QPoint(69, 69), QPoint(74, 74))
    painted = cv._heal_has_mask and cv._heal_mask is not None
    cnv_before = int((cv._heal_mask > 0).sum()) if cv._heal_mask is not None else 0
    _stroke(cv, QPoint(120, 120), QPoint(130, 130), Qt.MiddleButton)
    kept = (cv._heal_has_mask and cv._heal_mask is not None
            and int((cv._heal_mask > 0).sum()) == cnv_before and cnv_before > 0)
    healed = cv.apply_heal()
    harr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(200, 200, 4)
    hcolor = harr[70, 70, :3].astype(int)
    heal_ok = bool(healed and hcolor[2] < 150)
    # 去水印后再切回抠图：必须按当前（修复后的）底图重新识别
    cv.toolbar._on_tool("matte")
    app.processEvents()
    redet = (cv._matte_preview is not None and not cv._matte_active
             and cv._matte_source is None)
    app2 = cv.apply_matte()
    out_a = _alpha(cv, 10, 10) < 20 and _alpha(cv, 100, 100) > 200
    fin = cv.finish_matte()
    fin_ok = bool(fin and cv._tool == "select" and not cv._matte_active
                  and cv._matte_preview is None and not cv.style_panel.isVisible())

    # ---- 顺序 B：先去水印 → 再抠图
    cv2, _ = _make_canvas(200, watermark=True)
    cv2.toolbar._on_tool("heal")
    _stroke(cv2, QPoint(69, 69), QPoint(74, 74))
    ok_b1 = cv2.apply_heal()
    cv2.toolbar._on_tool("matte")
    app.processEvents()
    ok_b2 = (cv2._matte_preview is not None
             and cv2.apply_matte()
             and _alpha(cv2, 10, 10) < 20 and _alpha(cv2, 100, 100) > 200)

    record("V561 抠图与去水印交替使用（状态清理/平移不丢涂抹/双向重识别）",
           all([det1, app1, panel2, cleared1, painted, kept, heal_ok,
                redet, app2, out_a, fin_ok, ok_b1, ok_b2]),
           f"识别={det1} 执行={app1} 面板={panel2} 切走清理={cleared1} "
           f"涂抹={painted} 平移保留={kept} 去水印={heal_ok} "
           f"重新识别={redet} 再抠图={app2} 透明={out_a} 完成={fin_ok} "
           f"先修后抠={ok_b1}/{ok_b2}")


def test_v562_magnetic_band_and_add_subject() -> None:
    """VA56.2：磁性套索只细化轮廓窄带；套索后加入主体对 AI/GrabCut 都生效。"""
    import numpy as np
    from PySide6.QtCore import QPoint
    from PySide6.QtGui import QImage
    from snap_editor import Canvas
    import matting

    sz = 300
    base = QImage(sz, sz, QImage.Format_ARGB32)
    base.fill(0xff303030)
    arr = np.frombuffer(base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    arr[80:220, 80:220, :3] = (245, 245, 245)
    arr[130:170, 130:170, :3] = (60, 60, 60)      # 远离轮廓、颜色接近背景的内部区域

    # 1) 纯函数：GrabCut 路径不再把内部深处判成背景；AI 内部空洞也被补全
    ol = matting.outline_to_mask(
        sz, sz, [(76, 76), (224, 76), (224, 224), (76, 224)])
    r_gc = matting.guide_by_outline(base, ol, None)
    ok_gc = bool(r_gc is not None and r_gc[0][150, 150] == 255
                 and r_gc[0][90, 90] == 255 and r_gc[0][10, 10] == 0)
    ai_soft = np.zeros((sz, sz), np.uint8)
    ai_soft[80:220, 80:220] = 255
    ai_soft[130:170, 130:170] = 0
    ai_prev = np.zeros((sz, sz), np.uint8)
    ai_prev[80:220, 80:220] = 255
    ai_prev[130:170, 130:170] = 0
    r_ai = matting.guide_by_outline(base, ol, (ai_soft, ai_prev))
    ok_ai = bool(r_ai is not None and r_ai[0][150, 150] == 255
                 and r_ai[0][90, 90] == 255 and r_ai[0][10, 10] == 0)

    # 2) 画布磁性套索：描一圈后内部深处必须保留（旧实现会被 GrabCut/AI 剔除）
    app = QApplication.instance() or QApplication([])
    cv = Canvas(QImage(base), [])
    cv.resize(600, 600)
    cv.show()
    app.processEvents()
    cv._set_tool("matte")
    app.processEvents()
    # 用固定边界模拟磁性套索识别（同时覆盖真实 AI 缓存路径）
    cv._matte_guide_begin()
    cv._matte_edge_map = np.zeros((sz, sz), np.float32)
    _lasso(cv, [QPoint(76, 76), QPoint(224, 76), QPoint(224, 224),
                QPoint(76, 224), QPoint(76, 76)])
    ok_lasso = bool(cv._matte_preview is not None
                    and cv._matte_preview[150, 150] == 255
                    and cv._matte_preview[90, 90] == 255
                    and cv._matte_preview[10, 10] == 0)

    # 3) 套索后加入主体：强制走 GrabCut 路径（模拟无 AI），并让 GrabCut 首次
    #    识别失败回落到轮廓本身（gc=None），加入主体仍必须生效并写入 alpha。
    import ai_matting
    orig_avail = ai_matting.available
    orig_gc = matting._grab_cut
    try:
        ai_matting.available = lambda: False
        cv2 = Canvas(QImage(base), [])
        cv2.resize(600, 600)
        cv2.show()
        app.processEvents()
        cv2._set_tool("matte")                  # GrabCut 自动识别
        gc_det = cv2._matte_engine == "grabcut"
        cv2._matte_guide_begin()
        cv2._matte_edge_map = np.zeros((sz, sz), np.float32)
        # 套索闭合时 GrabCut 返回全背景掩码，触发轮廓兜底（旧代码此时候选框
        # 与底掩码不一致，且 soft 残留二进制旧选区）
        matting._grab_cut = lambda *a, **k: np.zeros((sz, sz), np.uint8)
        _lasso(cv2, [QPoint(60, 60), QPoint(240, 60), QPoint(240, 240),
                     QPoint(60, 240), QPoint(60, 60)])
        matting._grab_cut = orig_gc
        lasso_gc = (cv2._matte_engine == "grabcut"
                    and cv2._matte_gc is not None
                    and cv2._matte_soft is None
                    and cv2._matte_preview[150, 150] == 255)
        # 背景角落画「加入主体」
        cv2._matte_brush = "keep"
        cv2._matte_size = 30
        _stroke(cv2, QPoint(30, 30), QPoint(30, 30))
        added = (cv2._matte_preview[30, 30] == 255
                 and cv2._matte_preview[30, 30] != 0)
        applied = cv2.apply_matte()
        alpha_added = _alpha(cv2, 30, 30) > 200 and _alpha(cv2, 100, 100) > 200
        ok_add = bool(gc_det and lasso_gc and added and applied and alpha_added)
    finally:
        ai_matting.available = orig_avail
        matting._grab_cut = orig_gc

    record("V562 磁性套索只细化边界带 + 套索后加入主体生效（含GrabCut失败兜底）",
           all([ok_gc, ok_ai, ok_lasso, ok_add]),
           f"GrabCut={ok_gc} AI={ok_ai} 画布={ok_lasso} 加入主体={ok_add}")

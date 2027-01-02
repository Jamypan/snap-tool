# -*- coding: utf-8 -*-
"""v54.8~v56.0：磁性套索、去水印与 AI 修补。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v548_outline_guided_matting、test_v549_magnetic_lasso、test_v550_hybrid_edge_and_bool_range、test_v551_heal_brush、test_v552_open_image_file、test_v553_heal_refine_quality、test_v554_watermark_unblend、test_v555_high_alpha_unblend、test_v556_cross_edge_unblend、test_v557_open_image_no_duplicate、test_v558_residual_tip_cleanup、test_v559_ai_inpaint
"""
from __future__ import annotations

from selftest_common import (
    QApplication, record, make_image, read_source,
)




def test_v548_outline_guided_matting() -> None:
    """V548：描轮廓辅助识别——描一圈主体轮廓，AI/GrabCut 都算取贴合更紧者。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    from snapeditor import StylePanel
    import matting
    from i18n import t
    from i18n_data import _ROWS

    def make_canvas(sz=300):
        c = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
        c.base.fill(0xff303030)
        arr = np.frombuffer(c.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        a = sz // 3
        arr[a:2 * a, a:2 * a, :3] = (245, 245, 245)   # 中央浅色方块主体
        c.resize(600, 600)
        c.show()
        QApplication.processEvents()
        return c

    def drag_outline(c, pts):
        """点击式磁性套索：点一下定起点 → 移动轨迹自动吸附 → 点起点闭合。"""
        def me(kind, ip):
            s = c._to_screen(ip)
            btn = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
            return QMouseEvent(kind, QPointF(s.x(), s.y()), Qt.LeftButton,
                               btn, Qt.NoModifier)
        # 第一下点起点
        c.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
        c.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
        # 鼠标轨迹（不按键）自动吸附；末点回到起点附近
        for p in pts[1:]:
            c.mouseMoveEvent(me(QEvent.MouseMove, p))
        # 点起点闭合
        c.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
        c.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
        QApplication.processEvents()

    # 1) outline_to_mask：折线 → 闭合填充掩码；QPoint 与元组都支持
    m = matting.outline_to_mask(100, 100,
                                [(20, 20), (80, 20), (80, 80), (20, 80)])
    ok1 = m.shape == (100, 100) and m[50, 50] == 255 and m[5, 5] == 0
    m2 = matting.outline_to_mask(100, 100,
                                 [QPoint(20, 20), QPoint(80, 20), QPoint(80, 80)])
    ok1b = int(np.count_nonzero(m2)) > 0

    # 2) AI 贴合轮廓时选 AI，软边保留；AI 落在轮廓外时被裁掉并回落到 GrabCut
    img = make_canvas()
    ol = matting.outline_to_mask(300, 300,
                                 [(90, 90), (210, 90), (210, 210), (90, 210)])
    soft = np.zeros((300, 300), np.uint8)
    soft[100:200, 100:200] = 255
    r_ai = matting.guide_by_outline(img.base, ol, (soft, soft))
    ok2 = bool(r_ai and r_ai[3] == "ai" and r_ai[0][150, 150] == 255
               and r_ai[0][10, 10] == 0 and r_ai[1] is not None)
    bad = np.zeros((300, 300), np.uint8)
    bad[5:40, 5:40] = 255
    r_gc = matting.guide_by_outline(img.base, ol, (bad, bad))
    ok2b = bool(r_gc and r_gc[0][150, 150] == 255 and r_gc[0][20, 20] == 0)
    ok2c = bool(matting.guide_by_outline(img.base, ol, None) is not None)  # 无 AI 回退

    # 3) 轮廓过小 → None（不误触发）
    tiny = matting.outline_to_mask(300, 300,
                                   [(10, 10), (15, 10), (15, 15), (10, 15)])
    ok3 = matting.guide_by_outline(img.base, tiny, (soft, soft)) is None

    # 4) 画布完整交互：进抠图 → 点辅助按钮 → 描一圈 → 选区更新、退出描轮廓态
    cv = make_canvas()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_guide_begin()
    began = cv._matte_outline_pending and cv._mode == "matte_outline"
    drag_outline(cv, [QPoint(95, 95), QPoint(205, 95), QPoint(205, 205),
                      QPoint(95, 205), QPoint(95, 95)])
    done = (not cv._matte_outline_pending
            and cv._matte_preview is not None
            and cv._matte_preview[150, 150] == 255
            and cv._matte_preview[10, 10] == 0
            and cv._matte_overlay is not None)
    ok4 = bool(began and done)

    # 5) 面板按钮、提示、引擎标签与 8 语言文案
    sp = StylePanel()
    sp.set_matte_engine("grabcut")
    ok5 = bool(sp._matte_guide_btn.text() == t("磁性套索辅助识别")
               and sp._matte_guide_hint.text()
               and t("本次识别：") in sp._matte_engine_label.text())
    keys = ("磁性套索辅助识别",
            "自动识别不准时，点此按钮后在主体边缘点一下定起点，移动鼠标轮廓会自动吸附；点错了按退格键撤销，点回起点即完成识别。",
            "本次识别：", "本机 AI", "轮廓识别")
    ok5b = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)

    record("V548 磁性套索辅助识别（AI/GrabCut取优/无AI回退/画布交互/八语言）",
           all([ok1, ok1b, ok2, ok2b, ok2c, ok3, ok4, ok5, ok5b]),
           f"掩码={ok1}/{ok1b} AI选取={ok2} 错位置回落={ok2b} "
           f"无AI={ok2c} 小轮廓={ok3} 画布={ok4} 面板={ok5}/{ok5b}")


def test_v549_magnetic_lasso() -> None:
    """V549：磁性套索——采样点吸附真实边界，插值贴边，孔洞不被锁成主体。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    import matting

    sz = 300
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff303030)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    arr[100:200, 100:200, :3] = (245, 245, 245)

    # 1) 边缘图：边界强、内部弱
    edge = matting.build_edge_map(img)
    ok1 = bool(edge[150, 100] > 0.7 and edge[150, 150] < 0.1)

    # 2) 画偏 12px 的点被拉回边界附近
    sx, sy = matting.snap_to_edge(edge, 88, 150, radius=16)
    ok2 = bool(abs(sx - 100) <= 3 and abs(sy - 150) <= 3)

    # 3) 插值补点：沿边拖动生成多个贴边点
    seg = matting.magnetic_segment(edge, (92, 150), (208, 150), step=8, radius=10)
    ok3 = bool(len(seg) >= 10 and all(abs(p[1] - 150) <= 4 for p in seg))

    # 4) 画布交互：画在偏离 8px 的位置，吸附后轮廓贴近真实边界
    cv = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
    cv.base.fill(0xff303030)
    b = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    b[100:200, 100:200, :3] = (245, 245, 245)
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_guide_begin()

    from PySide6.QtGui import QKeyEvent

    def me(kind, ip):
        s = cv._to_screen(ip)
        btn = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
        return QMouseEvent(kind, QPointF(s.x(), s.y()), Qt.LeftButton,
                           btn, Qt.NoModifier)

    # 画在 92..208（真实边界 100..199）：点一下定起点，移动轨迹自动吸附
    pts = [QPoint(92, 92), QPoint(208, 92), QPoint(208, 208),
           QPoint(92, 208), QPoint(92, 92)]
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    for p in pts[1:]:
        last = cv._matte_outline_raw
        for i in range(1, 13):
            q = QPoint(int(last.x() + (p.x() - last.x()) * i / 12),
                       int(last.y() + (p.y() - last.y()) * i / 12))
            cv.mouseMoveEvent(me(QEvent.MouseMove, q))
    snapped = list(cv._matte_outline_pts)
    xs = [p.x() for p in snapped]
    ys = [p.y() for p in snapped]
    ok4 = bool(len(snapped) >= 20 and min(xs) >= 94 and max(xs) <= 205
               and min(ys) >= 94 and max(ys) <= 205)

    # 退格删点：删掉最近一个吸附点，点数减一
    before = len(cv._matte_outline_pts)
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
    ok_backspace = len(cv._matte_outline_pts) == before - 1

    # 点起点闭合（新交互：松手不识别，点起点才识别）
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    QApplication.processEvents()
    ok4b = bool(not cv._matte_outline_pending
                and cv._matte_preview is not None
                and cv._matte_preview[150, 150] == 255
                and cv._matte_preview[10, 10] == 0)

    # Esc 取消：重新进入套索、描两点、按 Esc 后清空并退出描点态
    cv._matte_guide_begin()
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseMoveEvent(me(QEvent.MouseMove, QPoint(150, 92)))
    had = len(cv._matte_outline_pts) > 0
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    ok_esc = bool(had and not cv._matte_outline_pending
                  and cv._mode == "idle" and not cv._matte_outline_pts)

    # 5) 远离边界的像素不参与重算（VA56.2）：轮廓内深处颜色接近背景也强制保留，
    #    只有轮廓附近的窄带由 AI/GrabCut 细化，不会被整图重算挖出空洞。
    ring = QImage(sz, sz, QImage.Format_ARGB32)
    ring.fill(0xff303030)
    ra = np.frombuffer(ring.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    ra[80:220, 80:220, :3] = (245, 245, 245)
    ra[130:170, 130:170, :3] = (48, 48, 48)
    ol = matting.outline_to_mask(sz, sz,
                                 [(70, 70), (230, 70), (230, 230), (70, 230)])
    rr = matting.guide_by_outline(ring, ol, None)
    ok5 = bool(rr and rr[0][100, 100] == 255 and rr[0][150, 150] == 255
               and rr[0][10, 10] == 0)

    record("V549 磁性套索（边界吸附/插值/画布贴边/退格删点/点击闭合/Esc取消/远处像素不重算）",
           all([ok1, ok2, ok3, ok4, ok_backspace, ok4b, ok_esc, ok5]),
           f"边缘图={ok1} 吸附={ok2} 插值={ok3} 贴边={ok4} "
           f"退格={ok_backspace} 闭合={ok4b} Esc={ok_esc} 远处保留={ok5}")


def test_v550_hybrid_edge_and_bool_range() -> None:
    """V550：磁性套索混合 AI 边缘 + 区域布尔（交集/并集）修正。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent, QKeyEvent
    from snap_editor import Canvas
    from snapeditor import StylePanel
    import matting
    from i18n import t
    from i18n_data import _ROWS

    sz = 300
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff303030)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    arr[100:200, 100:200, :3] = (245, 245, 245)

    # 1) 混合边缘：颜色边缘保底，AI 边缘叠加；AI 认错也不削弱真实颜色边界
    color = matting.build_edge_map(img)
    soft = np.zeros((sz, sz), np.uint8)
    soft[100:200, 100:200] = 255
    hybrid = matting.build_edge_map(img, ai_soft=soft)
    ok1a = bool(hybrid.shape == color.shape and float(hybrid.max()) <= 1.0
                and hybrid[150, 100] >= color[150, 100] - 1e-6)
    wrong = np.zeros((sz, sz), np.uint8)
    wrong[5:35, 5:35] = 255
    hybrid_wrong = matting.build_edge_map(img, ai_soft=wrong)
    ok1b = bool(hybrid_wrong[150, 100] >= color[150, 100] - 1e-6
                and hybrid_wrong[150, 150] < 0.1)
    # 纯色底图：颜色边缘全 0，只有 AI 边缘能给出轮廓（证明混合真的生效）
    flat = QImage(sz, sz, QImage.Format_ARGB32)
    flat.fill(0xff808080)
    flat_color = matting.build_edge_map(flat)
    flat_hybrid = matting.build_edge_map(flat, ai_soft=soft)
    ok1c = bool(float(flat_color.max()) < 1e-6
                and flat_hybrid[150, 100] > 0.1
                and flat_hybrid[150, 150] < 0.05)
    # OpenCV 多线程下 Sobel 结果可能有 1 ulp 抖动，用容差比较而不是逐位相等
    ok1d = bool(np.allclose(matting.build_edge_map(img),
                            matting.build_edge_map(img, ai_soft=None),
                            atol=1e-6))

    # 2) 布尔函数：交集只留重叠，并集合并两处；软边同步做布尔
    prev = np.zeros((sz, sz), np.uint8)
    prev[100:200, 100:200] = 255
    ol = matting.outline_to_mask(
        sz, sz, [(150, 150), (250, 150), (250, 250), (150, 250)])
    inter, inter_soft = matting.boolean_select(prev, ol, "intersect", soft=prev)
    uni, uni_soft = matting.boolean_select(prev, ol, "union", soft=prev)
    ok2a = bool(inter[175, 175] == 255 and inter[125, 125] == 0
                and inter[225, 225] == 0
                and inter_soft[175, 175] == 255 and inter_soft[125, 125] == 0)
    ok2b = bool(uni[125, 125] == 255 and uni[225, 225] == 255
                and uni[125, 225] == 0 and uni[175, 175] == 255)
    grad = np.zeros((sz, sz), np.uint8)
    grad[100:200, 100:200] = 128
    _, grad_inter = matting.boolean_select(prev, ol, "intersect", soft=grad)
    _, grad_uni = matting.boolean_select(prev, ol, "union", soft=grad)
    ok2c = bool(grad_inter[175, 175] == 128 and grad_inter[125, 125] == 0
                and grad_uni[225, 225] == 255 and grad_uni[125, 125] == 128)

    # 3) 画布：预设识别结果 → 点「取交集」→ 另画一圈 → 选区更新为交集
    cv = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
    cv.base.fill(0xff303030)
    b = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    b[100:200, 100:200, :3] = (245, 245, 245)
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_preview = prev.copy()
    cv._matte_soft = prev.copy()
    cv._matte_gc = None
    cv._matte_engine = "ai"
    cv._matte_overlay = None

    def me(kind, ip, btn=Qt.LeftButton):
        s = cv._to_screen(ip)
        bstate = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
        return QMouseEvent(kind, QPointF(s.x(), s.y()), btn, bstate, Qt.NoModifier)

    cv._matte_bool_begin("intersect")
    began = bool(cv._matte_outline_pending and cv._matte_bool_mode == "intersect")
    # 零边缘图：吸附保持用户画的 150..250 方框，便于断言
    cv._matte_edge_map = np.zeros((sz, sz), np.float32)
    pts = [QPoint(150, 150), QPoint(250, 150), QPoint(250, 250),
           QPoint(150, 250), QPoint(150, 150)]
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    for p in pts[1:]:
        cv.mouseMoveEvent(me(QEvent.MouseMove, p, Qt.NoButton))
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    QApplication.processEvents()
    ok3 = bool(began and not cv._matte_outline_pending
               and cv._matte_bool_mode == ""
               and cv._matte_preview[175, 175] == 255
               and cv._matte_preview[125, 125] == 0
               and cv._matte_preview[225, 225] == 0)

    # 4) Esc 取消布尔描点：退出套索态且不残留布尔模式
    cv._matte_bool_begin("union")
    cv._matte_edge_map = np.zeros((sz, sz), np.float32)
    cv.mousePressEvent(me(QEvent.MouseButtonPress, QPoint(150, 150)))
    had = len(cv._matte_outline_pts) > 0
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    ok4 = bool(had and not cv._matte_outline_pending
               and cv._matte_bool_mode == "" and cv._mode == "idle")

    # 5) 面板：按钮文案、来源标签、第二阶段隐藏
    sp = StylePanel()
    sp.set_matte_engine("bool_intersect")
    ok5 = bool(sp._matte_bool_intersect_btn.text() == t("取交集·只留圈内")
               and sp._matte_bool_union_btn.text() == t("取并集·补进圈内")
               and t("取交集·只留圈内") in sp._matte_engine_label.text())
    sp.set_matte_stage(True)
    ok5b = bool(sp._matte_bool_intersect_btn.isHidden()
                and sp._matte_bool_union_btn.isHidden()
                and sp._matte_bool_hint.isHidden()
                and sp._matte_bool_label.isHidden())

    # 6) 八语言词条完整
    keys = ("范围修正 · 若主体识别偏大或偏小，另画一圈修正：",
            "取交集·只留圈内", "取并集·补进圈内",
            "取交集：只保留识别结果与新圈重叠的部分，修掉多圈的背景；"
            "取并集：把新圈内的部分补进主体，补回漏掉的区域。画法同磁性套索。")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              for k in keys)

    record("V550 套索混合AI边缘 + 区域布尔修正（交集/并集/画布/Esc/面板/八语言）",
           all([ok1a, ok1b, ok1c, ok1d, ok2a, ok2b, ok2c, ok3, ok4,
                ok5, ok5b, ok6]),
           f"混合={ok1a} 兜底={ok1b} 纯AI={ok1c} 退化={ok1d} "
           f"交集={ok2a} 并集={ok2b} 软边={ok2c} 画布={ok3} Esc={ok4} "
           f"面板={ok5}/{ok5b} 八语言={ok6}")


def test_v551_heal_brush() -> None:
    """V551：修复画笔——涂抹红色遮罩 / cv2.inpaint 修复 / 撤销 / 连续修复 / 提示 / 八语言。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    from snapeditor import (
        StylePanel, PRO_TOOLS, HEAL_HINT, HEAL_MSG_EMPTY, HEAL_MSG_OK,
        HEAL_MSG_LARGE, HEAL_MSG_FAIL, HEAL_MSG_CLEARED,
    )
    import retouch
    from i18n import t
    from i18n_data import _ROWS

    sz = 120
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff404040)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    # 水印：中间一块红色方块（BGRA 顺序：B=0 G=0 R=255）
    arr[50:70, 50:70, :3] = (0, 0, 255)

    # 1) 纯函数：掩码内被修补、掩码外不变；空掩码/全图掩码返回 None
    mask = np.zeros((sz, sz), dtype=np.uint8)
    mask[48:72, 48:72] = 255
    res = retouch.inpaint_mask(img, mask, "telea")
    ok1 = res is not None and res.size() == img.size()
    ok1b = ok1c = False
    if ok1:
        rarr = np.frombuffer(res.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        c = rarr[60, 60, :3].astype(int)
        ok1b = bool(c[2] < 150 and c[0] < 150 and c[1] < 150)  # 红色已褪成背景色
        ok1c = bool(np.array_equal(rarr[5, 5, :3], arr[5, 5, :3]))
    ok1d = bool(
        retouch.inpaint_mask(img, np.zeros((sz, sz), np.uint8)) is None
        and retouch.inpaint_mask(img, np.full((sz, sz), 255, np.uint8)) is None)
    ok1e = bool(retouch.inpaint_mask(img, mask, "ns") is not None)
    ok1f = abs(retouch.mask_ratio(mask) - (24 * 24) / (sz * sz)) < 1e-6

    # 2) 画布：进入修复画笔 → 涂抹显示红色半透明遮罩 → 去除 → 撤销 → 连续修复
    cv = Canvas(QImage(img), [])
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("heal")
    QApplication.processEvents()
    ok2a = bool(cv._tool == "heal" and cv.style_panel.isVisible())

    def me(kind, ip, button=Qt.LeftButton, buttons=Qt.NoButton):
        s = cv._to_screen(ip)
        return QMouseEvent(kind, QPointF(s.x(), s.y()), button, buttons,
                           Qt.NoModifier)

    p0, p1 = QPoint(56, 60), QPoint(64, 60)
    cv.mousePressEvent(me(QEvent.MouseButtonPress, p0))
    cv.mouseMoveEvent(me(QEvent.MouseMove, p1, Qt.NoButton, Qt.LeftButton))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, p1))
    QApplication.processEvents()
    ok2b = bool(cv._heal_mask is not None and cv._heal_mask[60, 60] == 255
                and cv._heal_has_mask and cv._heal_overlay is not None
                and tuple(int(v) for v in cv._heal_overlay_view[60, 60])
                == (0, 0, 255, 110)
                and cv._mode == "idle")
    # 悬停（不按键）不涂抹，只更新笔刷提示圈
    before_hit = int((cv._heal_mask > 0).sum())
    cv.mouseMoveEvent(me(QEvent.MouseMove, QPoint(10, 10), Qt.NoButton, Qt.NoButton))
    ok2c = bool(int((cv._heal_mask > 0).sum()) == before_hit
                and cv._heal_cursor == QPoint(10, 10))

    applied = cv.apply_heal()
    QApplication.processEvents()
    aarr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    c2 = aarr[60, 60, :3].astype(int)
    ok2d = bool(applied and c2[2] < 150 and cv._heal_mask is None
                and cv._heal_overlay is None and not cv._heal_has_mask
                and cv.style_panel.isVisible()
                and t(HEAL_MSG_OK) in cv.style_panel._heal_tip.text())
    # 撤销：底图恢复为红色水印，面板仍在
    cv.undo()
    QApplication.processEvents()
    uarr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    u = uarr[60, 60, :3].astype(int)
    ok2e = bool(u[2] > 200 and u[0] < 50 and cv.style_panel.isVisible()
                and cv._heal_mask is None)

    # 连续第二次修复仍然有效
    cv.mousePressEvent(me(QEvent.MouseButtonPress, p0))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, p0))
    applied2 = cv.apply_heal()
    a2 = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)[60, 60, :3].astype(int)
    ok2f = bool(applied2 and a2[2] < 150
                and sum(1 for op in cv._op_stack if op == "transform") == 1)

    # 3) 无涂抹 → 提示先涂抹；涂抹过大 → 范围过大提示；清除遮罩提示
    cv._set_tool("heal")  # 重新进入会清空遮罩
    cv._heal_set_status("")
    ok3a = bool(cv.apply_heal() is False
                and cv.style_panel._heal_tip.text() == t(HEAL_MSG_EMPTY))
    cv._heal_ensure_overlay()
    cv._heal_mask[5:115, 5:115] = 255
    cv._heal_has_mask = True
    big = cv.apply_heal()
    ok3b = bool(big and cv.style_panel._heal_tip.text() == t(HEAL_MSG_LARGE))
    cv._heal_ensure_overlay()
    cv._heal_mask[10, 10] = 255
    cv._heal_has_mask = True
    cv._apply_style({"heal_clear": True})
    ok3c = bool(cv._heal_mask is None
                and cv.style_panel._heal_tip.text() == t(HEAL_MSG_CLEARED))

    # 4) 面板：heal 工具显示修复控件、隐藏抠图控件；脱离后反过来
    sp = StylePanel()
    defaults = {"color": None}
    sp.set_state(None, defaults, tool="heal")
    ok4a = bool(not sp._heal_apply_btn.isHidden()
                and not sp._heal_clear_btn.isHidden()
                and not sp._heal_size_slider.isHidden()
                and sp._matte_redo_btn.isHidden())
    sp.set_state(None, defaults, tool="matte")
    ok4b = bool(sp._heal_apply_btn.isHidden()
                and not sp._matte_redo_btn.isHidden())
    sp.set_state(None, defaults, tool="select")
    ok4c = bool(sp._heal_apply_btn.isHidden())
    sp.set_heal_status(HEAL_MSG_FAIL)
    ok4d = bool(sp._heal_tip.text() == t(HEAL_MSG_FAIL))
    sp.set_heal_status("")
    ok4e = bool(sp._heal_tip.text() == "")
    ok4f = bool(("heal", "修复画笔") in PRO_TOOLS)

    # 5) 八语言词条完整
    keys = ("修复画笔", HEAL_HINT, "涂抹大小", "修复算法", "去除涂抹区域",
            "清除涂抹", HEAL_MSG_EMPTY, HEAL_MSG_OK, HEAL_MSG_LARGE,
            HEAL_MSG_FAIL, HEAL_MSG_CLEARED)
    ok5 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              for k in keys)

    record("V551 修复画笔（涂抹遮罩/inpaint修复/撤销/连续/提示/面板/八语言）",
           all([ok1, ok1b, ok1c, ok1d, ok1e, ok1f, ok2a, ok2b, ok2c,
                ok2d, ok2e, ok2f, ok3a, ok3b, ok3c, ok4a, ok4b, ok4c,
                ok4d, ok4e, ok4f, ok5]),
           f"修复={ok1}/{ok1b}/{ok1c} 异常={ok1d} NS={ok1e} 占比={ok1f} "
           f"画布={ok2a}/{ok2b}/{ok2c} 应用={ok2d} 撤销={ok2e} 连续={ok2f} "
           f"提示={ok3a}/{ok3b}/{ok3c} 面板={ok4a}/{ok4b}/{ok4c}/{ok4d}/{ok4e} "
           f"PRO={ok4f} 八语言={ok5}")


def test_v552_open_image_file() -> None:
    """V552：打开本机图片——读取文件 / 三个入口 / 面板与菜单 / 八语言。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication

    import snap
    from hotkeys import Hotkey
    from i18n_data import _ROWS
    from snap_editor import EditorWindow
    from snapui import MainWindow, make_icon

    print("\n--- V552: 打开本机图片（抠图 / 去水印入口）---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_snap = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    src_ed = read_source("snap_editor.py")
    src_sd = read_source("snapeditor.py")

    # 1) 读取本机 PNG 成功（转 ARGB32）；损坏 / 不存在的文件返回空图
    with TemporaryDirectory(prefix="snaptool-open-") as td:
        png = Path(td) / "sample.png"
        src = QImage(96, 64, QImage.Format_ARGB32)
        src.fill(QColor("#3366cc"))
        ok_save = src.save(str(png), "PNG")
        loaded = snap.load_image_file(str(png))
        ok1 = (ok_save and not loaded.isNull()
               and loaded.size() == src.size()
               and loaded.format() == QImage.Format_ARGB32
               and QColor(loaded.pixel(10, 10)).blue() > 150)
        bad = Path(td) / "broken.png"
        bad.write_bytes(b"not an image")
        ok1b = (snap.load_image_file(str(bad)).isNull()
                and snap.load_image_file(str(Path(td) / "missing.png")).isNull())

        # 2) App.open_image_path：载入图片 → 隐藏主窗口 → 交给 _open_editor
        class _FakeMain:
            def __init__(self) -> None:
                self.hidden = False

            def isVisible(self) -> bool:
                return True

            def hide(self) -> None:
                self.hidden = True

        class _FakeApp:
            def __init__(self) -> None:
                self.main_window = _FakeMain()
                self.got = None

            def _open_editor(self, img, shapes) -> None:
                self.got = (img, shapes)

        fake = _FakeApp()
        ok2 = snap.App.open_image_path(fake, str(png)) is True
        ok2b = (ok2 and fake.got is not None
                and not fake.got[0].isNull()
                and fake.got[1] == []
                and fake.main_window.hidden)

    # 3) 编辑器顶栏「打开」按钮、Ctrl+O 菜单项与 open_requested 信号
    img = make_image(240, 160)
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    opened: list = []
    ed.open_requested.connect(lambda: opened.append(1))
    ed._top_buttons["open"].click()
    file_texts = [a.text() for a in ed._menus["file"].actions()]
    pm = ed._top_buttons["open"].grab().toImage()
    ink = sum(1 for y in range(pm.height()) for x in range(pm.width())
              if pm.pixelColor(x, y).alpha() > 0
              and pm.pixelColor(x, y).red() < 200)
    ok3 = (
        "open" in ed._top_buttons
        and ed._top_buttons["open"].parent() is ed._top_dock
        and bool(opened)
        and any("打开图片" in x for x in file_texts)
        and ed._actions["file0"].shortcut().toString() == "Ctrl+O"
        and ink >= 45
    )

    # 4) 主窗口命令面板行 + 文件菜单项 + open_image_requested 信号
    with TemporaryDirectory(prefix="snaptool-open-mw-") as td:
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(td))
        mw.show()
        app.processEvents()
        hits: list = []
        mw.open_image_requested.connect(lambda: hits.append(1))
        row = mw._panel._rows.get("open_image")
        row.click()
        act = mw._actions.get("open_image")
        ok4 = (
            row is not None
            and row.title_label.text() == "打开图片"
            and bool(hits)
            and act is not None and "打开图片" in act.text()
            and act in mw._menus["file"].actions()
        )
        mw.hide()
        mw.deleteLater()
    ed.hide()
    ed.deleteLater()

    # 5) 主程序与编辑器接线（三入口 → 原生选图 → 载入）
    ok5 = (
        "open_image_requested.connect(self.open_image_dialog)" in src_snap
        and "editor.open_requested.connect(self.open_image_dialog)" in src_snap
        and "def open_image_dialog" in src_snap
        and "def open_image_path" in src_snap
        and "def ask_open_image_path" in src_snap
        and "def load_image_file" in src_snap
        and 'pick_file(t("打开图片")' in src_snap
        and "open_requested = Signal()" in src_ed
        and "self.open_requested.emit()" in src_ed
        and 'elif name == "打开":' in src_sd
    )

    # 6) 八语言词条完整
    keys = ("打开图片…\tCtrl+O", "打开图片", "打开图片…",
            "选择本机图片进入编辑器 · 抠图 / 去水印", "图片文件",
            "无法打开该图片：{path}")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              and all("{path}" in s for s in _ROWS[k])
              for k in keys if "{path}" in k) and all(
        k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
        for k in keys if "{path}" not in k)

    record("V552 打开图片（读图/三入口/顶栏按钮/面板行/八语言）",
           all([ok1, ok1b, ok2, ok2b, ok3, ok4, ok5, ok6]),
           f"读图={ok1}/{ok1b} 打开={ok2}/{ok2b} 顶栏={ok3} "
           f"主窗口={ok4} 接线={ok5} 八语言={ok6}")


def test_v553_heal_refine_quality() -> None:
    """V553：修复画笔质量——涂抹区收紧 / 背景像素保留 / 实体兜底 / alpha 保留。"""
    import numpy as np
    from PySide6.QtGui import QImage
    import retouch

    szw, szh = 160, 120
    img = QImage(szw, szh, QImage.Format_ARGB32)
    img.fill(0xff000000)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(szh, szw, 4)
    # 背景（BGRA：B=60 G=80 R=100）+ 半透明通道 200
    arr[:] = (60, 80, 100, 200)
    # 白色“水印”笔画（模拟文字：横线 + 两条竖线 + 短线）
    arr[45:53, 35:125, :3] = (245, 245, 245)
    arr[45:70, 55:63, :3] = (245, 245, 245)
    arr[45:70, 95:103, :3] = (245, 245, 245)
    arr[62:70, 75:83, :3] = (245, 245, 245)
    # 用户涂抹：包住整行文字的宽矩形
    mask = np.zeros((szh, szw), dtype=np.uint8)
    mask[36:80, 26:138] = 255
    painted_cnt = int((mask > 0).sum())

    # 1) 掩码收紧：核心应明显小于涂抹面积
    core = retouch.refine_mask(img, mask, "telea")
    ok1 = (core is not None and core.shape == mask.shape
           and 0 < int((core > 0).sum()) < 0.65 * painted_cnt
           and not (core[80:, :] > 0).any()
           and not (core[:, :26] > 0).any())
    # 笔画中心应落在收紧掩码里
    ok1b = bool(core is not None and core[49, 80] > 0 and core[55, 59] > 0)

    # 2) 修补结果：水印笔画被去掉；涂抹区内远离笔画的背景像素保持原样；
    #    alpha 保持不变；涂抹区外不变
    res = retouch.inpaint_mask(img, mask, "telea")
    ok2 = ok2b = ok2c = ok2d = False
    if res is not None:
        r = np.frombuffer(res.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        c = r[49, 80, :3].astype(int)
        ok2 = bool(c.max() < 190)                       # 白色水印已去除
        ok2b = bool(np.array_equal(r[40, 30, :3], arr[40, 30, :3]))   # 涂抹区内干净背景原样保留
        ok2c = bool(int(r[49, 80, 3]) == 200)           # alpha 保留
        ok2d = bool(np.array_equal(r[10, 10, :3], arr[10, 10, :3])
                    and np.array_equal(r[80:, :, :3], arr[80:, :, :3]))

    # 3) NS 算法同样有效
    res_ns = retouch.inpaint_mask(img, mask, "ns")
    ok3 = False
    if res_ns is not None:
        rn = np.frombuffer(res_ns.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        ok3 = bool(rn[49, 80, :3].astype(int).max() < 190
                   and np.array_equal(rn[40, 30, :3], arr[40, 30, :3]))

    # 4) 实体大块（整块掩码都是明显异物）：收紧无效时退回原掩码处理
    img2 = QImage(szw, szh, QImage.Format_ARGB32)
    img2.fill(0xff000000)
    a2 = np.frombuffer(img2.bits(), dtype=np.uint8).reshape(szh, szw, 4)
    a2[:] = (60, 80, 100, 255)
    a2[40:80, 40:80, :3] = (30, 30, 200)                # 红色实心方块
    m2 = np.zeros((szh, szw), dtype=np.uint8)
    m2[40:80, 40:80] = 255
    core2 = retouch.refine_mask(img2, m2, "telea")
    out2 = retouch.inpaint_mask(img2, m2, "telea")
    ok4 = bool(core2 is not None and int((core2 > 0).sum()) >= 0.9 * int((m2 > 0).sum()))
    ok4b = False
    if out2 is not None:
        o2 = np.frombuffer(out2.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        p2 = o2[60, 60, :3].astype(int)
        ok4b = bool(p2[2] < 150 and abs(int(p2[0]) - 60) < 25)

    # 5) 细长擦除区（ROI 裁剪路径）与掩码尺寸不一致也能工作
    m3 = np.zeros((szh // 2, szw // 2), dtype=np.uint8)  # 通过最近邻放大到原图
    m3[20:24, 20:30] = 255
    out3 = retouch.inpaint_mask(img, m3, "telea")
    ok5 = bool(out3 is not None and out3.size() == img.size())

    record("V553 修复画笔质量（掩码收紧/背景保留/实体兜底/alpha）",
           all([ok1, ok1b, ok2, ok2b, ok2c, ok2d, ok3, ok4, ok4b, ok5]),
           f"收紧={ok1}/{ok1b} 修复={ok2}/{ok2b}/{ok2c}/{ok2d} NS={ok3} "
           f"实体={ok4}/{ok4b} 缩放掩码={ok5}")


def test_v554_watermark_unblend() -> None:
    """V554（VA55.1）：半透明水印反解——还原本底颜色与纹理 / 保留 alpha / 自动退回 inpaint / 画布 / 八语言。"""
    import numpy as np
    import cv2
    from PySide6.QtGui import QImage
    from snap_editor import Canvas
    from snapeditor import StylePanel, HEAL_HINT, HEAL_MSG_UNBLEND
    import retouch
    import matting
    from i18n import t, LANG
    from i18n_data import _ROWS

    W, H = 220, 150
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.zeros((H, W, 3), np.float32)          # BGR
    bg[..., 0] = 0.25 + 0.25 * (xx / W)
    bg[..., 1] = 0.35 + 0.25 * (yy / H)
    bg[..., 2] = 0.20 + 0.30 * np.sin((xx + yy) / 45.0)
    bg[40:95, 30:90] = (0.15, 0.45, 0.75)
    bg[55:120, 130:195] = (0.70, 0.35, 0.20)
    rng = np.random.default_rng(7)
    tex = rng.normal(0, 1, (H, W, 1)).astype(np.float32)
    tex = cv2.GaussianBlur(tex, (0, 0), 0.9).reshape(H, W, 1)
    bg = np.clip(bg + tex * 0.09, 0, 1).astype(np.float32)
    # 白色半透明水印（α=0.45，抗锯齿软边）
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(45, 45, 8, 80), (65, 55, 7, 40), (65, 110, 7, 55),
                         (85, 50, 7, 75), (105, 130, 6, 45), (30, 150, 7, 55)]:
        a[y:y + h, x:x + w] = 0.45
    a = cv2.GaussianBlur(a, (0, 0), 0.5)
    obs = np.clip(bg * (1 - a[..., None]) + 1.0 * a[..., None], 0, 1)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 180, np.uint8)])
    img = matting.bgra_to_qimage(bgra)
    sel = mask > 0

    # 1) 反解：自动路由到 unblend；还原底图颜色（误差远小于 inpaint）；纹理保留；alpha / 外部像素不变
    out, how = retouch.remove_mask(img, mask, "auto")
    ok1 = bool(out is not None and how == "unblend")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    resf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(resf - bg).mean(2)
    out_p = retouch.inpaint_mask(img, mask, "telea")
    rf = matting.qimage_to_bgra(out_p)[..., :3].astype(np.float32) / 255.0 if out_p is not None else resf
    err_p = np.abs(rf - bg).mean(2)
    mae = float(err[sel].mean())
    err95 = float(np.percentile(err[sel], 95))
    err_max = float(err[sel].max())
    # VA55.2 起主质量指标看 MAE/P95；色块硬边角落的个别最大值放宽到 0.25 以内
    ok2 = bool(mae < 0.02 and err95 < 0.08 and err_max < 0.25
               and mae * 2.5 < float(err_p[sel].mean()))
    std_rest = float(resf.mean(2)[sel].std())
    std_bg = float(bg.mean(2)[sel].std())
    ok3 = bool(0.85 <= std_rest / max(std_bg, 1e-6) <= 1.15)
    # VA55.4：允许涂抹边缘外扩 2px 清理笔画尖端；更远处像素必须不变
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [180]
               and np.array_equal(res[outside], bgra[outside]))
    # 直接调 unblend_mask 与显式 inpaint 方法
    ok5 = bool(retouch.unblend_mask(img, mask) is not None
               and retouch.remove_mask(img, mask, "telea")[1] == "inpaint")

    # 2) 非白 / 实体：自动退回 inpaint，不硬做白水印反解
    red = QImage(120, 120, QImage.Format_ARGB32)
    red.fill(0xff404040)
    ra = np.frombuffer(red.bits(), dtype=np.uint8).reshape(120, 120, 4)
    ra[50:70, 50:70, :3] = (0, 0, 255)
    m2 = np.zeros((120, 120), np.uint8)
    m2[48:72, 48:72] = 255
    out_r, how_r = retouch.remove_mask(red, m2, "auto")
    ok6 = bool(out_r is not None and how_r == "inpaint"
               and retouch.unblend_mask(red, m2) is None)
    if out_r is not None:
        rc = np.frombuffer(out_r.bits(), dtype=np.uint8).reshape(120, 120, 4)[60, 60, :3].astype(int)
        ok6 = bool(ok6 and rc.max() < 150)
    # 空掩码 / 全图掩码：返回失败
    ok7 = bool(retouch.unblend_mask(img, np.zeros((H, W), np.uint8)) is None
               and retouch.remove_mask(img, np.zeros((H, W), np.uint8), "auto") == (None, "")
               and retouch.remove_mask(img, np.full((H, W), 255, np.uint8), "auto") == (None, ""))

    # 3) 画布接入：默认自动、保存 alpha、状态提示走「已还原水印下方画面」、可撤销
    cv = Canvas(QImage(img), [])
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("heal")
    QApplication.processEvents()
    sp = cv.style_panel
    ok8 = bool(cv._heal_method == "auto" and sp._heal_method_combo.currentData() == "auto"
               and sp._heal_method_combo.itemText(0) == t("自动")
               and sp._heal_method_combo.count() == 4
               and sp._heal_method_combo.itemData(1) == "ai")
    cv._heal_ensure_overlay()
    cv._heal_mask[sel] = 255
    cv._heal_has_mask = True
    applied = cv.apply_heal()
    QApplication.processEvents()
    out_base = matting.qimage_to_bgra(cv.base)
    ok9 = bool(applied and cv.style_panel._heal_tip.text() == t(HEAL_MSG_UNBLEND)
               and int(out_base[..., 3].min()) == 180
               and float(np.abs(out_base[..., :3].astype(np.float32) / 255.0 - bg).mean(2)[sel].mean()) < 0.02)
    cv.undo()
    QApplication.processEvents()
    ok10 = bool(np.array_equal(matting.qimage_to_bgra(cv.base)[..., :3], bgra[..., :3]))

    # 4) 面板：切回修补算法时显示 inpaint 提示（旧行为保留）
    cv._apply_style({"heal_method": "telea"})
    ok11 = bool(cv._heal_method == "telea")
    sp2 = StylePanel()
    sp2.set_state(None, {"color": None}, tool="heal")
    ok12 = bool(sp2._heal_method_combo.count() == 4
                and sp2._heal_method_combo.itemData(0) == "auto")

    # 5) 八语言
    keys = ("自动", HEAL_HINT, HEAL_MSG_UNBLEND)
    ok13 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)
    orig = LANG.preference
    ok14 = True
    try:
        for code in ("zh_TW", "en", "ja", "ko", "fr", "de", "es"):
            LANG.set_preference(code, persist=False)
            if sp2._heal_method_combo.itemText(0) != t("自动"):
                ok14 = False
            sp2.set_heal_status(HEAL_MSG_UNBLEND)
            if sp2._heal_tip.text() != t(HEAL_MSG_UNBLEND):
                ok14 = False
    finally:
        LANG.set_preference(orig, persist=False)

    record("V554 水印反解（还原颜色与纹理/保留alpha/自动退回/画布/八语言）",
           all([ok1, ok2, ok3, ok4, ok5, ok6, ok7, ok8, ok9, ok10, ok11, ok12, ok13, ok14]),
           f"路由={ok1} 还原={ok2} mae={mae:.4f} p95={err95:.4f} max={err_max:.4f} "
           f"inpaint_mae={float(err_p[sel].mean()):.4f} "
           f"纹理={ok3} ({std_rest:.3f}/{std_bg:.3f}) alpha不变={ok4} 显式={ok5} 兜底={ok6} "
           f"边界={ok7} 画布={ok8}/{ok9}/{ok10} 切换={ok11}/{ok12} 八语言={ok13}/{ok14}")


def test_v555_high_alpha_unblend() -> None:
    """V555（VA55.2）：高不透明度（α≈0.80）白色水印反解——不再退回 inpaint、
    清掉中性白残留与笔画毛边、保留 alpha 与涂抹区外像素、浅彩水印仍退回 inpaint。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    W, H = 260, 150
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.zeros((H, W, 3), np.float32)                 # BGR
    boundary = 104 - 0.14 * yy                            # 黑块/橙底分界
    right = xx >= boundary
    bg[..., 0] = np.where(right, 0.08 + 0.10 * (xx / W), 0.045 + 0.02 * (yy / H))
    bg[..., 1] = np.where(right, 0.62 + 0.10 * (yy / H), 0.015)
    bg[..., 2] = np.where(right, 0.86 + 0.10 * (xx / W), 0.02)
    rng = np.random.default_rng(3)
    bg = np.clip(bg + rng.normal(0, 0.006, bg.shape).astype(np.float32), 0, 1).astype(np.float32)
    # 白色半透明水印 α=0.80：文字条 + 跨黑块/橙底分界的实体星形
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[96, 58], [120, 62], [106, 80], [122, 96],
                    [98, 92], [86, 104], [90, 80], [78, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + 1.0 * a[..., None], 0, 1).astype(np.float32)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 170, np.uint8)])
    img = matting.bgra_to_qimage(bgra)
    sel = mask > 0

    out, how = retouch.remove_mask(img, mask, "auto")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    rf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(rf - bg).mean(2)
    wm = sel & (a > 0.2)
    bars = wm & (xx >= 135)
    mae = float(err[sel].mean())
    bars_mae = float(err[bars].mean())
    bars_max = float(err[bars].max())
    ok1 = bool(out is not None and how == "unblend")
    ok2 = bool(mae < 0.02 and bars_mae < 0.012 and bars_max < 0.03)
    # 真值暗区（黑块）里不应留下白色亮斑/半透明残影
    dark = sel & (bg.mean(2) < 0.15)
    ok3 = bool(int((dark & (rf.mean(2) > 0.5)).sum()) == 0)
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [170]
               and np.array_equal(res[outside], bgra[outside]))
    ok5 = bool(retouch.unblend_mask(img, mask) is not None)

    # 浅蓝彩色水印：白水印近似方向不一致 → 自动退回 inpaint
    bg2 = np.full((60, 80, 3), 0.8, np.float32)
    a2 = np.zeros((60, 80), np.float32)
    a2[20:40, 20:60] = 0.5
    a2 = cv2.GaussianBlur(a2, (0, 0), 0.5)
    o2 = np.clip(bg2 * (1 - a2[..., None])
                 + np.array([1.0, 0.55, 0.2], np.float32) * a2[..., None], 0, 1)
    m2 = (cv2.dilate((a2 > 0.02).astype(np.uint8), np.ones((7, 7), np.uint8)) * 255).astype(np.uint8)
    b2 = np.dstack([(o2 * 255 + 0.5).astype(np.uint8), np.full((60, 80), 255, np.uint8)])
    img2 = matting.bgra_to_qimage(b2)
    ok6 = bool(retouch.unblend_mask(img2, m2) is None
               and retouch.remove_mask(img2, m2, "auto")[1] == "inpaint")

    record("V555 高不透明度水印反解（α≈0.80/清中性白残留/毛边/浅彩退回/alpha）",
           all([ok1, ok2, ok3, ok4, ok5, ok6]),
           f"路由={ok1} 还原={ok2} mae={mae:.4f} 文字区={bars_mae:.4f}/{bars_max:.4f} "
           f"无亮斑={ok3} alpha/外部={ok4} 显式={ok5} 浅彩退回={ok6}")


def test_v556_cross_edge_unblend() -> None:
    """V556（VA55.3）：水印跨过黑/黄均匀双色强边界——从外围拟合边界曲线、
    分侧重建背景，暗侧不留亮斑、亮侧不留暗影；渐变背景不误触发。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    H, W = 136, 298
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    curve = 129.0 - 0.43 * yy + 0.0007 * yy ** 2
    right = xx >= curve
    bg = np.zeros((H, W, 3), np.float32)
    bg[..., 0] = np.where(right, 0.94 + 0.02 * (xx / W), 0.012)
    bg[..., 1] = np.where(right, 0.66 + 0.04 * (yy / H), 0.033)
    bg[..., 2] = np.where(right, 0.14 + 0.02 * (xx / W), 0.039)
    rng = np.random.default_rng(11)
    bg = np.clip(bg + rng.normal(0, 0.003, bg.shape).astype(np.float32), 0, 1).astype(np.float32)
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[85, 58], [112, 62], [98, 80], [114, 96],
                    [90, 92], [78, 104], [82, 80], [70, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + a[..., None], 0, 1).astype(np.float32)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    sel = mask > 0
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 170, np.uint8)])
    out, how = retouch.remove_mask(matting.bgra_to_qimage(bgra), mask, "auto")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    rf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(rf - bg).mean(2)
    dark = sel & (xx < curve - 3)
    yellow = sel & (xx > curve + 3)
    mae = float(err[sel].mean())
    dark_mae = float(err[dark].mean())
    yellow_mae = float(err[yellow].mean())
    ok1 = bool(out is not None and how == "unblend" and retouch._edge_aware_bg(obs, sel) is not None)
    ok2 = bool(mae < 0.015 and dark_mae < 0.010 and yellow_mae < 0.010)
    ok3 = bool(int((dark & (rf.mean(2) > 0.35)).sum()) == 0
               and int((yellow & ((bg - rf).mean(2) > 0.06)).sum()) == 0)
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [170]
               and np.array_equal(res[outside], bgra[outside]))
    gh, gw = 80, 120
    gy, gx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    grad = np.zeros((gh, gw, 3), np.float32)
    grad[..., 0] = 0.2 + 0.5 * gx / gw
    grad[..., 1] = 0.3 + 0.4 * gy / gh
    grad[..., 2] = 0.4
    gm = np.zeros((gh, gw), bool)
    gm[30:55, 40:85] = True
    ok5 = bool(retouch._edge_aware_bg(grad, gm) is None)

    record("V556 跨双色边界水印反解（分侧背景/无亮斑暗影/渐变不误触发/alpha）",
           all([ok1, ok2, ok3, ok4, ok5]),
           f"边界={ok1} mae={mae:.4f} 暗侧={dark_mae:.4f} 亮侧={yellow_mae:.4f} "
           f"无残留={ok3} alpha/外部={ok4} 无边界不误触发={ok5}")


def test_v557_open_image_no_duplicate() -> None:
    """V557（VA55.4）：打开图片防重复——选图框显示中 / 关闭后短时间内只弹一个框。"""
    from pathlib import Path
    import snap

    calls: list[int] = []

    class _FakeApp:
        _open_img_busy = False
        _last_open_img_ts = 0.0
        editor = None
        main_window = None

    fake = _FakeApp()
    orig = snap.ask_open_image_path

    def fake_ask(expected_dir, parent):
        calls.append(1)
        # 模拟原生对话框显示期间又收到两次 Ctrl+O / 积压事件
        snap.App.open_image_dialog(fake)
        snap.App.open_image_dialog(fake)
        return None

    snap.ask_open_image_path = fake_ask
    try:
        snap.App.open_image_dialog(fake)
        snap.App.open_image_dialog(fake)
    finally:
        snap.ask_open_image_path = orig
    ok1 = bool(len(calls) == 1 and not fake._open_img_busy)
    # 冷却期内再次触发仍被挡住
    snap.App.open_image_dialog(fake)
    ok2 = bool(len(calls) == 1)
    # 冷却结束后可正常再次打开
    fake._last_open_img_ts = 0.0
    snap.ask_open_image_path = fake_ask
    try:
        snap.App.open_image_dialog(fake)
    finally:
        snap.ask_open_image_path = orig
    ok3 = bool(len(calls) == 2 and not fake._open_img_busy)

    src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok4 = ("self._open_img_busy = False" in src
           and "if self._open_img_busy or now - self._last_open_img_ts" in src
           and "finally:\n            self._open_img_busy = False" in src)

    record("V557 打开图片防重复弹窗（重入锁/冷却/可再次打开）",
           all([ok1, ok2, ok3, ok4]),
           f"重入仅1次={ok1} 冷却拦截={ok2} 之后可打开={ok3} 源码接线={ok4}")


def test_v558_residual_tip_cleanup() -> None:
    """V558（VA55.4）：涂抹漏掉笔画尖端/淡边时不再留残字、白点与边界黑缺口。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    H, W = 136, 298
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    curve = 129.0 - 0.43 * yy + 0.0007 * yy ** 2
    right = xx >= curve
    bg = np.zeros((H, W, 3), np.float32)
    bg[..., 0] = np.where(right, 0.94 + 0.02 * (xx / W), 0.012)
    bg[..., 1] = np.where(right, 0.66 + 0.04 * (yy / H), 0.033)
    bg[..., 2] = np.where(right, 0.14 + 0.02 * (xx / W), 0.039)
    rng = np.random.default_rng(11)
    bg = np.clip(bg + rng.normal(0, 0.003, bg.shape), 0, 1).astype(np.float32)
    # 白色半透明文字 + 跨边界星形（α=0.80）
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[85, 58], [112, 62], [98, 80], [114, 96],
                    [90, 92], [78, 104], [82, 80], [70, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + a[..., None], 0, 1).astype(np.float32)
    full = cv2.dilate((a > 0.02).astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    # 模拟用户涂抹稍紧、漏掉笔画尖端 3px
    mask = cv2.erode(full.astype(np.uint8),
                     cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) * 255
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8),
                      np.full((H, W), 170, np.uint8)])
    out, how = retouch.remove_mask(matting.bgra_to_qimage(bgra), mask, "auto")
    rf = matting.qimage_to_bgra(out)[..., :3].astype(np.float32) / 255.0 if out is not None else obs
    err = np.abs(rf - bg).mean(2)
    wm = full & (a > 0.2)
    # 涂抹区及其 2px 外扩范围不留亮白残点；黄底不留暗影；黑底不留亮斑
    zone = cv2.dilate(full.astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
    dark = zone & (xx < curve - 3)
    yellow = zone & (xx > curve + 3)
    ok1 = bool(out is not None and how == "unblend")
    core = zone & (np.abs(xx - curve) > 4)
    ok2 = bool(float(err[wm].mean()) < 0.025
               and int((core & (err > 0.08)).sum()) < 20)
    ok3 = bool(int((dark & (rf.mean(2) > 0.35)).sum()) == 0
               and int((yellow & ((bg - rf).mean(2) > 0.06)).sum()) == 0)
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    outside = ~cv2.dilate((mask > 0).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.array_equal(res[..., 3], bgra[..., 3])
               and np.array_equal(res[..., :3][outside], bgra[..., :3][outside]))
    record("V558 漏涂笔画尖端清理（残字/白点/边界/alpha）",
           all([ok1, ok2, ok3, ok4]),
           f"路由={ok1} 残差={ok2} mae={err[wm].mean():.4f} 无亮斑暗影={ok3} alpha/外部={ok4}")


def test_v559_ai_inpaint():
    """V559（VA56.0-AI）：本机 LaMa 修补——纹理背景保细节、纯色不误触发、异步接线。"""
    import numpy as np
    import cv2
    import ai_inpaint, retouch, matting
    from snapeditor import HEAL_MSG_AI, HEAL_MSG_AI_RUNNING, StylePanel
    from i18n import t
    from i18n_data import LANGS, _ROWS

    # 1) 模型随包资源 + spec + 八语言
    spec_txt = open("SnapTool.spec", encoding="utf-8").read()
    ok1 = bool(ai_inpaint.model_available() and "assets/lama_inpaint.onnx" in spec_txt)
    keys = ("AI 智能修补", HEAL_MSG_AI_RUNNING, HEAL_MSG_AI)
    ok1b = all(k in _ROWS and len(_ROWS[k]) == len(LANGS) and all(_ROWS[k]) for k in keys)

    # 2) 合成带文字/表格线的截图 + 半透明白水印（压住文字）
    H, W = 140, 260
    bg = np.full((H, W, 3), 244.0, np.float32)
    bg[:24, :] = (40.0, 52.0, 76.0)             # BGR 顶栏
    for y in range(36, H - 10, 20):
        cv2.line(bg, (10, y), (W - 10, y), (170, 175, 185), 1)
    for x in (90, 180):
        cv2.line(bg, (x, 36), (x, H - 10), (170, 175, 185), 1)
    cv2.putText(bg, "12,480.50", (20, 60), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (40, 40, 40), 1, cv2.LINE_AA)
    cv2.putText(bg, "OK", (195, 60), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (40, 120, 40), 1, cv2.LINE_AA)
    a = np.zeros((H, W), np.float32)
    a[42:92, 28:132] = 0.75
    a[50:84, 118:210] = 0.75
    obs = np.clip(bg * (1.0 - a[..., None]) + 255.0 * a[..., None], 0, 255)
    obs_u8 = (obs + 0.5).astype(np.uint8)
    mask = cv2.dilate((a > 0.02).astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    ok2 = bool(ai_inpaint.should_use_ai(obs_u8, mask)
               and not ai_inpaint.should_use_ai(
                   np.full((H, W, 3), 200, np.uint8), mask))

    alpha_ch = np.full((H, W), 180, np.uint8)
    bgra = np.dstack([obs_u8, alpha_ch])
    q = matting.bgra_to_qimage(bgra)
    out_ai, how_ai = retouch.remove_mask(q, (mask * 255).astype(np.uint8), "auto")
    out_va, how_va = retouch.remove_mask(q, (mask * 255).astype(np.uint8), "unblend")
    if out_ai is None or out_va is None:
        ok3 = False
        mae_ai = mae_va = 9.9
    else:
        r_ai = matting.qimage_to_bgra(out_ai)[..., :3].astype(np.float32)
        r_va = matting.qimage_to_bgra(out_va)[..., :3].astype(np.float32)
        e_ai = np.abs(r_ai - bg).mean(2) / 255.0
        e_va = np.abs(r_va - bg).mean(2) / 255.0
        mae_ai, mae_va = float(e_ai[mask].mean()), float(e_va[mask].mean())
        outside = ~cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        res = matting.qimage_to_bgra(out_ai)
        ok3 = bool(how_ai == "ai" and mae_ai < mae_va and mae_ai < 0.06
                   and np.array_equal(res[..., 3], bgra[..., 3])
                   and np.array_equal(res[..., :3][outside], bgra[..., :3][outside]))

    # 3) 异步 UI 接线 + 下拉框选项
    # 画布代码拆分后，修复画笔的异步接线位于 canvas_heal.py（snap_editor.py 保留 Canvas 主体）
    src = read_source("snap_editor.py")
    sp = StylePanel()
    sp.set_state(None, {"color": None}, tool="heal")
    cb = sp._heal_method_combo
    ok4 = bool("_AiHealWorker" in src and "_start_heal_ai" in src
               and cb.count() == 4 and cb.itemData(1) == "ai"
               and cb.itemText(1) == t("AI 智能修补"))

    record("V559 本机 AI 修补（纹理保细节/纯色不误触发/异步接线/八语言）",
           all([ok1, ok1b, ok2, ok3, ok4]),
           f"模型={ok1} 八语言={ok1b} 判据={ok2} AI={how_ai}/{mae_ai:.4f} "
           f"反解={how_va}/{mae_va:.4f} 接线={ok4}")

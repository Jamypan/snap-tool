# -*- coding: utf-8 -*-
"""v54~v54.5：抠图、布尔运算、检查更新。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v54_shape_clip_matting、test_w_delete_boolean、test_v543_contact_email、test_v543_save_and_transparency、test_v545_check_update
"""
from __future__ import annotations

from selftest_common import (
    Qt, QApplication, record,
)




def test_v54_shape_clip_matting() -> None:
    """Stage V54  多边形绘制 / 形状裁剪 / 本机智能抠图 / 授权闸门。"""
    import numpy as np
    from pathlib import Path
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect
    from PySide6.QtGui import QImage, QMouseEvent, QPainter
    from PySide6.QtWidgets import QPushButton
    from license_core import set_pro_override
    from lic_ui import PRO_FEATURES
    import snap_editor as SE
    from snap_editor import Canvas
    from snapeditor import (
        PRO_TOOLS, TOOLS, Shape, StylePanel, Toolbar, draw_shape, polygon_path,
    )
    from snapui import APP_VERSION
    from i18n_data import _ROWS
    import matting

    app = QApplication.instance() or QApplication([])
    set_pro_override(True)

    def alpha_at(img: QImage, x: int, y: int) -> int:
        arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(
            img.height(), img.bytesPerLine())
        return int(arr[y, x * 4 + 3])

    # V1 Shape 新增字段有默认值（老构造点兼容）
    s0 = Shape(kind="polygon")
    record("V1 多边形字段带默认值，兼容旧构造",
           s0.closed is True and s0.smooth_flags == [] and s0.curved_edges == {})

    # V2 工具落点：多边形紧跟椭圆，裁剪 / 抠图 / 修复画笔为高级工具
    v2 = ("polygon" in [k for k, _ in TOOLS]
          and [k for k, _ in PRO_TOOLS] == ["clip", "matte", "heal"])
    record("V2 多边形与三个高级工具已注册", v2,
           f"tools={[k for k,_ in TOOLS]} pro={[k for k,_ in PRO_TOOLS]}")

    # V3 绘制不抛异常；curved_edges 写入后路径含曲线段
    img = QImage(200, 200, QImage.Format_ARGB32)
    img.fill(0xffffffff)
    poly = Shape(kind="polygon", points=[
        QPoint(10, 10), QPoint(180, 20), QPoint(160, 170), QPoint(30, 160)])
    poly.curved_edges[0] = (QPointF(60, 0), QPointF(130, 5))
    try:
        p = QPainter(img)
        draw_shape(p, poly, img, 1.0)
        p.end()
        draw_ok = True
    except Exception as exc:  # noqa: BLE001
        draw_ok = False
        print("  多边形绘制异常:", exc)
    path = polygon_path(poly)
    has_curve = any("CurveTo" in str(path.elementAt(i).type)
                    for i in range(path.elementCount()))
    record("V3 多边形绘制成功且曲线段生效", draw_ok and has_curve,
           f"draw={draw_ok} curve={has_curve}")

    # V4 锚点拖动改坐标（真实鼠标事件）
    c = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
    c._set_tool("polygon")
    for pt in ((10, 10), (180, 20), (160, 170), (30, 160)):
        c._poly_click(QPoint(*pt))
    record("V4a 逐点绘制生成闭合多边形",
           c._draft is not None and len(c._draft.points) == 4)
    c._commit_polygon()
    c._set_tool("select")          # 退出粘滞绘制态，才能测锚点拖动
    s = c.shapes[0]
    before = QPoint(s.points[0])
    sp = c._to_screen(before)
    c.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPointF(sp),
                                  Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    mode_ok = c._mode == "poly_vertex"
    c.mouseMoveEvent(QMouseEvent(QEvent.MouseMove,
                                 QPointF(sp.x() + 24, sp.y() + 12),
                                 Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    c.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease,
                                    QPointF(sp.x() + 24, sp.y() + 12),
                                    Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    record("V4 拖动锚点改顶点坐标",
           mode_ok and s.points[0] != before,
           f"before={before} after={s.points[0]}")

    # V5 平滑 / 尖角切换
    c._selected = s
    c._poly_active_vertex = 0
    c.set_poly_smooth(0, True)
    smooth_ok = bool(s.smooth_flags[0]) and 0 in s.curved_edges
    c.set_poly_smooth(0, False)
    record("V5 平滑 / 尖角切换生效",
           smooth_ok and not s.smooth_flags[0] and 0 not in s.curved_edges)

    # V6 三种封闭区域裁剪 + 保留内部 / 外部相反 + 撤销恢复
    clip_results: list[tuple[str, bool, int, int, int, int]] = []
    for kind in ("rect", "ellipse", "polygon"):
        cc = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
        cc.base.fill(0xffffffff)
        shape = Shape(kind=kind, rect=QRect(40, 40, 120, 120))
        if kind == "polygon":
            shape.rect = None
            shape.points = [QPoint(40, 40), QPoint(160, 40),
                            QPoint(160, 160), QPoint(40, 160)]
        cc.shapes = [shape]
        cc._selected = shape
        ok_in = cc.apply_clip()
        a_in, a_out = alpha_at(cc.base, 100, 100), alpha_at(cc.base, 10, 10)
        cc.undo_clip()
        a_restore = alpha_at(cc.base, 10, 10)
        cc._selected = shape
        cc._clip_keep = False
        ok_out = cc.apply_clip()
        a_out_keep = alpha_at(cc.base, 10, 10)
        clip_results.append((kind, ok_in and ok_out, a_in, a_out,
                             a_restore, a_out_keep))
    v6 = all(ok and ai > 200 and ao < 10 and ar > 200 and ak > 200
             for _k, ok, ai, ao, ar, ak in clip_results)
    record("V6 矩形/椭圆/多边形裁剪：内外部相反且可撤销", v6,
           f"{clip_results}")

    # V7 本机抠图：背景透明、主体不透明
    src = QImage(200, 200, QImage.Format_ARGB32)
    src.fill(0xffe8e8e8)
    arr = np.frombuffer(src.bits(), dtype=np.uint8).reshape(200, 200, 4)
    arr[50:150, 50:150, :3] = (40, 200, 60)
    matted = matting.auto_matting(src)
    v7 = alpha_at(matted, 10, 10) < 20 and alpha_at(matted, 100, 100) > 200
    record("V7 GrabCut 本机抠图分出主体与透明背景", v7,
           f"bg={alpha_at(matted,10,10)} fg={alpha_at(matted,100,100)}")

    # V8 笔刷修正 + 无网络调用
    brushed = matting.brush_alpha(matted, 10, 10, 8, 255)
    matting_src = Path("matting.py").read_text(encoding="utf-8")
    v8 = (alpha_at(brushed, 10, 10) == 255
          and not any(w in matting_src for w in
                      ("urllib", "requests", "socket", "urlopen", "http.client")))
    record("V8 保留笔刷改 alpha 且抠图无网络调用", v8)

    # V9 授权闸门：未放行时入口不执行（mock 计数，不弹窗）
    gc = Canvas(QImage(100, 100, QImage.Format_ARGB32), [])
    gc.base.fill(0xffffffff)
    gshape = Shape(kind="rect", rect=QRect(20, 20, 60, 60))
    gc.shapes = [gshape]
    gc._selected = gshape
    import canvas_matte  # 抠图逻辑已拆到 mixin 模块，闸门需同步替换
    orig_gate = SE.require_pro
    orig_gate_matte = canvas_matte.require_pro
    calls: list[int] = []
    fake_gate = lambda parent=None: (calls.append(1) or False)
    SE.require_pro = fake_gate
    canvas_matte.require_pro = fake_gate
    try:
        denied_clip = gc.apply_clip()
        denied_matte = gc.apply_matte()
    finally:
        SE.require_pro = orig_gate
        canvas_matte.require_pro = orig_gate_matte
    v9 = (not denied_clip and not denied_matte and len(calls) >= 2
          and not gc._op_stack and alpha_at(gc.base, 50, 50) == 255)
    record("V9 裁剪/抠图经 require_pro 闸门，拒绝时不改图", v9,
           f"gate调用={len(calls)}")

    # V10 Dock 顺序 + 高级按钮金色角标
    tb = Toolbar()
    tb.set_phase("dock")
    vis = [b for b in tb._visible if isinstance(b, QPushButton)]
    order = [k for k in ("polygon", "clip", "matte", "arrow")
             if tb._buttons[k] in vis]
    v10 = (order == ["polygon", "clip", "matte", "arrow"]
           and tb._buttons["clip"].property("kind") == "pro"
           and tb._buttons["matte"].property("kind") == "pro")
    record("V10 Dock 顺序与 PRO 图标正确", v10, f"order={order}")

    # V11 面板按工具显隐
    sp = StylePanel()
    sp.set_state(None, {}, tool="clip")
    clip_shown = (all(not w.isHidden() for w in sp._clip_only)
                  and all(w.isHidden() for w in sp._matte_only))
    sp.set_state(None, {}, tool="matte")
    matte_shown = (all(not w.isHidden() for w in sp._matte_only)
                   and all(w.isHidden() for w in sp._clip_only))
    record("V11 裁剪/抠图面板按工具切换", clip_shown and matte_shown,
           f"clip={clip_shown} matte={matte_shown}")

    # V12 8 语言新词条 + 9 项功能清单
    new_keys = (
        "多边形", "形状裁剪", "智能抠图", "节点类型（选中点 A）",
        "平滑", "尖角", "所有边转曲线", "还原为直线",
        "裁剪依据", "裁剪方式", "保留内部（剪掉外部）",
        "保留外部（剪掉内部）", "边缘羽化", "应用裁剪", "撤销裁剪",
        "一键自动抠图", "保留", "擦除", "笔刷大小", "边缘优化",
        "第一步 · 识别主体", "加入主体", "从主体剔除", "重新识别", "执行抠图",
        "已用本机 AI 识别主体并高亮边缘（离线）。用笔刷在图上标记：绿色补充进主体，红色从主体剔除，边画边更新。",
        "细化边缘", "去白边", "边缘平滑", "完成抠图",
        "抠图在本机完成，不联网、不上传图片。",
        "专业版包含 9 项高级功能",
        "已解锁专业版 · 永久授权 · 无需联网 · 9 项高级功能全部可用",
    )
    bad = [k for k in new_keys
           if len(_ROWS.get(k, ())) != 8 or not all(_ROWS[k])]
    v12 = not bad and len(PRO_FEATURES) == 9
    record("V12 新词条 8 语言齐全且功能清单为 9 项", v12,
           f"缺失={bad} 功能数={len(PRO_FEATURES)}")

    # V13 版本号
    record("V13 版本号为 VA56.2", APP_VERSION == "VA56.2", APP_VERSION)

    # V14 JPG 透明区填白（PNG 保留真透明）
    import tempfile
    from snap import save_qimage
    tmpdir = Path(tempfile.mkdtemp(prefix="snaptool-v54-"))
    jpg, png = tmpdir / "t.jpg", tmpdir / "t.png"
    try:
        save_qimage(matted, jpg)
        save_qimage(matted, png)
        r = QImage(str(jpg))
        q = QImage(str(png))
        v14 = (r.pixelColor(10, 10).red() > 240
               and alpha_at(q, 10, 10) < 20)
    finally:
        for f in (jpg, png):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            tmpdir.rmdir()
        except OSError:
            pass
    record("V14 导出 JPG 填白、PNG 保留透明", v14)

    # V15 真实界面路径：画区域 → 点裁剪工具 → 点「应用裁剪」必须一次生效。
    # 回归点：旧实现切工具时清空 _selected，首次点击静默无效；从面板引导
    # 画完区域后工具仍停在矩形态，「应用裁剪」按钮消失。
    def _drag_clip_area(cv, p1, p2):
        q1 = cv._to_screen(p1)
        q2 = cv._to_screen(p2)

        def me(kind, q):
            return QMouseEvent(kind, QPointF(q.x(), q.y()), Qt.LeftButton,
                               Qt.LeftButton, Qt.NoModifier)

        cv.mousePressEvent(me(QEvent.MouseButtonPress, q1))
        cv.mouseMoveEvent(me(QEvent.MouseMove, q2))
        cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, q2))

    def _clip_canvas():
        cv = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
        cv.base.fill(0xffffffff)
        cv.resize(800, 600)
        cv.show()
        app.processEvents()
        return cv

    flows: list[tuple[str, bool]] = []

    # A：先画矩形，再点 Dock 裁剪图标
    ca = _clip_canvas()
    ca.toolbar._on_tool("rect")
    _drag_clip_area(ca, QPoint(40, 40), QPoint(160, 160))
    kept = ca._selected is not None and ca._selected.kind == "rect"
    ca.toolbar._on_tool("clip")
    kept = kept and ca._selected is not None and ca._selected.kind == "rect"
    ca.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("先画后选", kept and alpha_at(ca.base, 100, 100) > 200
                  and alpha_at(ca.base, 10, 10) < 10 and not ca.shapes))

    # B：点裁剪工具 → 面板「矩形」引导 → 画完按钮须仍在
    cb = _clip_canvas()
    cb.toolbar._on_tool("clip")
    cb._apply_style({"clip_tool": "rect"})
    _drag_clip_area(cb, QPoint(40, 40), QPoint(160, 160))
    btn_b = cb._tool == "clip" and cb.style_panel._clip_apply_btn.isVisible()
    cb.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("引导矩形", btn_b and alpha_at(cb.base, 100, 100) > 200
                  and alpha_at(cb.base, 10, 10) < 10 and not cb.shapes))

    # C：面板「多边形」引导 → 逐点闭合 → 应用
    cc = _clip_canvas()
    cc.toolbar._on_tool("clip")
    cc._apply_style({"clip_tool": "polygon"})
    for pt in ((40, 40), (160, 40), (160, 160), (40, 160)):
        cc._poly_click(QPoint(*pt))
    cc._commit_polygon()
    btn_c = cc._tool == "clip" and cc.style_panel._clip_apply_btn.isVisible()
    cc.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("引导多边形", btn_c and alpha_at(cc.base, 100, 100) > 200
                  and alpha_at(cc.base, 10, 10) < 10 and not cc.shapes))

    # D：撤销后底图与辅助形状一起恢复
    cb.undo_clip()
    app.processEvents()
    undo_ok = alpha_at(cb.base, 10, 10) > 200 and len(cb.shapes) == 1
    record("V15 真实界面一次点击裁剪生效、辅助形状不残留且可撤销",
           all(ok for _name, ok in flows) and undo_ok,
           f"{flows} 撤销={undo_ok}")

    # V16 VA54.1 选择主体式抠图：进入工具自动识别 + 边缘高亮 + 笔刷加选/减选
    def _mdrag(cv2, p1, p2):
        q1 = cv2._to_screen(p1)
        q2 = cv2._to_screen(p2)

        def me(kind, q):
            return QMouseEvent(kind, QPointF(q.x(), q.y()), Qt.LeftButton,
                               Qt.LeftButton, Qt.NoModifier)

        cv2.mousePressEvent(me(QEvent.MouseButtonPress, q1))
        cv2.mouseMoveEvent(me(QEvent.MouseMove, q2))
        cv2.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease, QPointF(q2.x(), q2.y()),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))

    def subject_canvas(sz=300):
        c = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
        c.base.fill(0xff303030)                      # 深灰背景
        arr = np.frombuffer(c.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        a = sz // 3
        arr[a:2 * a, a:2 * a, :3] = (245, 245, 245)  # 中央浅色方块主体
        c.resize(600, 600)
        c.show()
        app.processEvents()
        return c

    mc = subject_canvas()
    mc._set_tool("matte")               # 进入工具立即自动识别主体
    prev = mc._matte_preview
    det_ok = (prev is not None and mc._matte_overlay is not None
              and prev[150, 150] == 255 and prev[10, 10] == 0)
    # 绿色笔刷把背景角加入主体选区（松手自动重算）
    mc._matte_brush = "keep"
    _mdrag(mc, QPoint(20, 20), QPoint(28, 28))
    add_ok = mc._matte_add is not None and mc._matte_add[24, 24] == 255
    add_upd = mc._matte_preview is not None and mc._matte_preview[24, 24] == 255
    # 红色笔刷把主体中心从选区剔除（松手自动重算）
    mc._matte_brush = "erase"
    _mdrag(mc, QPoint(145, 145), QPoint(155, 155))
    rm_paint = mc._matte_rm is not None and mc._matte_rm[150, 150] == 255
    rm_upd = mc._matte_preview is not None and mc._matte_preview[150, 150] == 0
    record("V16 选择主体式抠图：自动识别+边缘高亮+笔刷加选减选自动更新",
           det_ok and add_ok and add_upd and rm_paint and rm_upd,
           f"识别={det_ok} 加选={add_ok} 加选重算={add_upd} "
           f"减选={rm_paint} 减选重算={rm_upd}")

    # V17 执行抠图：确认后才写 alpha，撤销可恢复，二阶段笔刷修正可用
    m2 = subject_canvas(200)
    m2._set_tool("matte")
    ok_run = m2.apply_matte()
    in_a = alpha_at(m2.base, 100, 100) > 200      # 主体保留
    out_a = alpha_at(m2.base, 15, 15) < 20        # 背景透明
    stage_ok = m2._matte_active and m2._matte_source is not None
    m2.undo()
    back = alpha_at(m2.base, 100, 100) == 255     # 撤销恢复原图
    m2._matte_brush = "erase"
    m2._matte_paint(QPoint(100, 100))             # 二阶段擦除笔刷
    erased = alpha_at(m2.base, 100, 100) < 20
    record("V17 确认抠图写alpha可撤销且二阶段笔刷修正",
           ok_run and in_a and out_a and stage_ok and back and erased,
           f"执行={ok_run} 内={in_a} 外={out_a} 阶段={stage_ok} "
           f"撤销={back} 擦除={erased}")

    # V18 完成抠图 / 切换工具时清空选区状态
    m3 = subject_canvas(150)
    m3._set_tool("matte")
    has = m3._matte_preview is not None
    m3._set_tool("select")
    cleared = m3._matte_preview is None and m3._matte_source is None
    m3._set_tool("matte")
    m3._matte_active = True             # 已确认抠图，处于二阶段
    fin = m3.finish_matte()
    fin_ok = (fin and not m3._matte_active
              and m3._matte_preview is None and m3._matte_source is None)
    record("V18 完成抠图/切换工具清空选区状态", has and cleared and fin_ok,
           f"识别={has} 切工具={cleared} 完成={fin_ok}")

    # V19 内置 u2netp 本机 AI 分割：模型可用且主体/背景判定正确
    import ai_matting
    ai_ok = ai_matting.available()
    ai_res = ai_matting.segment(mc.base) if ai_ok else None
    v19 = (ai_res is not None
           and ai_res[0].shape == (300, 300)
           and ai_res[1][150, 150] == 255 and ai_res[1][8, 8] == 0)
    record("V19 内置 u2netp AI 分割主体正确（离线）", v19,
           f"模型={ai_ok} path={ai_matting.model_path() if ai_ok else None}")

    # V20 AI 引擎下笔刷即时改选区（加选 / 减选都不需要重算）
    m4 = subject_canvas()
    m4._set_tool("matte")
    eng_ok = (m4._matte_engine == "ai" and m4._matte_soft is not None
              and m4._matte_preview[150, 150] == 255)
    m4._matte_brush = "keep"
    _mdrag(m4, QPoint(15, 15), QPoint(22, 22))
    add_now = (m4._matte_preview[18, 18] == 255
               and m4._matte_soft[18, 18] == 255)
    m4._matte_brush = "erase"
    _mdrag(m4, QPoint(148, 148), QPoint(152, 152))
    rm_now = (m4._matte_preview[150, 150] == 0
              and m4._matte_soft[150, 150] == 0)
    record("V20 AI 引擎笔刷即时改选区（加选/减选）",
           eng_ok and add_now and rm_now,
           f"引擎={m4._matte_engine} 加选={add_now} 减选={rm_now}")



def test_w_delete_boolean() -> None:
    """Stage W：删除选中标注 + 封闭图形布尔运算（并 / 差 / 交 / 异或）。"""
    import numpy as np
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent
    from snapeditor import Shape, StylePanel, shape_outline_path
    from snap_editor import Canvas
    from i18n_data import _ROWS
    from i18n import t

    app = QApplication.instance() or QApplication([])

    def mk_canvas():
        cv = Canvas(QImage(300, 300, QImage.Format_ARGB32), [])
        cv.base.fill(0xffffffff)
        cv.resize(700, 600)
        cv.show()
        app.processEvents()
        return cv

    def rects(cv):
        a = Shape(kind="rect", rect=QRect(50, 50, 120, 120))
        b = Shape(kind="rect", rect=QRect(120, 120, 120, 120))
        cv.shapes = [a, b]
        return a, b

    # W1 path 字段与轮廓构造
    a1, b1 = rects(mk_canvas())
    path_a = shape_outline_path(a1)
    holder = Shape(kind="polygon", path=path_a)
    w1 = (Shape(kind="rect").path is None and not path_a.isEmpty()
          and not shape_outline_path(holder).isEmpty())
    record("W1 Shape.path 默认空且布尔轮廓可构造", w1)

    # W2 删除选中标注 + 撤销原位恢复
    cv = mk_canvas()
    a, b = rects(cv)
    cv._selected = a
    ok_del = cv.delete_selected()
    w2 = (ok_del and len(cv.shapes) == 1
          and cv.shapes[0].rect == QRect(120, 120, 120, 120)
          and cv._op_stack == ["delete"])
    cv.undo()
    w2 = w2 and len(cv.shapes) == 2 and (
        cv.shapes[0].rect == QRect(50, 50, 120, 120)
        and cv.shapes[1].rect == QRect(120, 120, 120, 120))
    record("W2 删除选中标注且撤销原位恢复", w2)

    # W3 Delete / Backspace 快捷键
    cv = mk_canvas()
    a, b = rects(cv)
    cv._selected = b
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    d1 = len(cv.shapes) == 1
    cv._selected = cv.shapes[0]
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
    record("W3 Delete / Backspace 删除标注", d1 and not cv.shapes)

    # W4 Dock 布尔按钮组：置灰 / 点亮 / 向上弹出 / 执行 / 收起
    sp = StylePanel()
    sp.set_state(a, {}, tool="select")
    del_vis = not sp._delete_btn.isHidden()
    panel_clean = not any(hasattr(sp, x) for x in (
        "_bool_section", "_bool_row", "_bool_toggle_btn", "_bool_btns"))
    tb = Canvas(QImage(300, 300, QImage.Format_ARGB32), [])
    tb.base.fill(0xffffffff)
    tb.resize(900, 640)
    tb.show()
    tb.toolbar.set_phase("dock")
    app.processEvents()
    dis = (not tb.toolbar._bool_btn.isEnabled()
           and "Ctrl" in tb.toolbar._bool_btn.toolTip())
    ta, tb2 = rects(tb)
    tb._multi = [ta, tb2]
    tb._refresh_style_panel()
    en = tb.toolbar._bool_btn.isEnabled()
    tb.toolbar._bool_btn.click()
    app.processEvents()
    fly = tb.toolbar._bool_fly
    fly_ok = (fly is not None and fly.isVisible()
              and len(fly._btns) == 4
              and tb.toolbar._bool_btn.isChecked()
              and fly.mapToGlobal(fly.rect().topLeft()).y()
              < tb.toolbar._bool_btn.mapToGlobal(
                  tb.toolbar._bool_btn.rect().bottomLeft()).y())
    got: dict = {}
    fly.op_requested.connect(lambda k: got.update(op=k))
    fly._btns["union"].click()
    app.processEvents()
    done = (got.get("op") == "union" and len(tb.shapes) == 1
            and tb.shapes[0].rings and len(tb.shapes[0].points) >= 6
            and not fly.isVisible()
            and not tb.toolbar._bool_btn.isChecked())
    tb.undo()
    restored = len(tb.shapes) == 2 and len(tb._multi) == 2
    w4 = del_vis and panel_clean and dis and en and fly_ok and done and restored
    record("W4 Dock 布尔按钮组置灰/点亮/弹出/执行/撤销", w4,
           f"删除按钮={del_vis} 面板无布尔={panel_clean} 置灰提示={dis} "
           f"点亮={en} 弹出={fly_ok} 执行收起={done} 撤销={restored}")

    # W5 四种运算结果范围 + 撤销恢复两个图形与选集
    cases = (
        ("union", QRectF(50, 50, 190, 190)),
        ("subtract", QRectF(50, 50, 120, 120)),
        ("intersect", QRectF(120, 120, 50, 50)),
        ("xor", QRectF(50, 50, 190, 190)),
    )
    brs: dict[str, bool] = {}
    for mode, expect in cases:
        cv = mk_canvas()
        a, b = rects(cv)
        cv._multi = [a, b]
        ok = cv.boolean_op(mode)
        out = cv.shapes[0] if cv.shapes else None
        bb = (shape_outline_path(out).boundingRect()
              if out is not None and out.points else QRectF())
        same = (abs(bb.x() - expect.x()) < 1 and abs(bb.y() - expect.y()) < 1
                and abs(bb.width() - expect.width()) < 1
                and abs(bb.height() - expect.height()) < 1)
        cv.undo()
        restored = (len(cv.shapes) == 2 and len(cv._multi) == 2
                    and cv.shapes[0].rect == QRect(50, 50, 120, 120)
                    and cv.shapes[1].rect == QRect(120, 120, 120, 120))
        brs[mode] = ok and same and restored
    record("W5 并/差/交/异或结果正确且可撤销", all(brs.values()), f"{brs}")

    # W6 真实 Ctrl 点选多选
    cv = mk_canvas()
    a, b = rects(cv)
    cv._set_tool("select")

    def ctrl_click(pt):
        q = cv._to_screen(pt)
        qf = QPointF(q.x(), q.y())
        cv.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, qf,
                                       Qt.LeftButton, Qt.LeftButton,
                                       Qt.ControlModifier))
        cv.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, qf,
                                         Qt.LeftButton, Qt.LeftButton,
                                         Qt.ControlModifier))

    ctrl_click(QPoint(100, 100))
    ctrl_click(QPoint(200, 200))
    w6 = len(cv._multi) == 2
    record("W6 Ctrl 点击可多选封闭图形", w6, f"多选={len(cv._multi)}")

    # W7 布尔结果可拖动、快照可还原
    cv = mk_canvas()
    a, b = rects(cv)
    cv._multi = [a, b]
    cv.boolean_op("union")
    out = cv.shapes[0]
    before = QRectF(shape_outline_path(out).boundingRect())
    snap = cv._shape_geometry(out)
    cv._translate_shape(out, QPoint(10, 20))
    moved = shape_outline_path(out).boundingRect()
    cv._restore_shape_geometry(out, snap)
    w7 = (abs(moved.x() - before.x() - 10) < 1
          and abs(shape_outline_path(out).boundingRect().x() - before.x()) < 1)
    record("W7 布尔结果可平移且快照还原", w7)

    # W8 无选集时不误操作
    cv = mk_canvas()
    a, b = rects(cv)
    w8 = (not cv.delete_selected() or cv.shapes) and not cv.boolean_op("union")
    record("W8 无选中/选集不足时操作不生效", w8)

    # W9 8 语言新词条
    keys = ("删除标注", "布尔运算", "并集", "差集", "交集", "异或",
            "按住 Ctrl 或 Shift 点击另一个封闭图形，可多选",
            "已选 {n} 个封闭图形")
    bad_keys = [k for k in keys
                if len(_ROWS.get(k, ())) != 8 or not all(_ROWS.get(k, ()))]
    record("W9 新词条 8 语言齐全", not bad_keys, f"缺失={bad_keys}")

    # W10 差集结果在画布上真的挖空（蓝色填充被减去，洞露出白底）
    cv = mk_canvas()
    a, b = rects(cv)
    a.fill_color = QColor("#ff0000ff")   # BGRA：蓝通道 = 255
    cv._multi = [a, b]
    cv.boolean_op("subtract")
    composed = cv.compose()
    arr = np.frombuffer(composed.bits(), dtype=np.uint8).reshape(300, 300, 4)
    # 蓝色填充 #ff0000ff 的 G/R 通道为 0，白底为 255——用 G 通道区分
    w10 = int(arr[145, 145, 1]) > 240 and int(arr[60, 60, 1]) < 20
    record("W10 差集结果挖空重叠区（填充不覆盖）", w10,
           f"洞G={arr[145,145,1]} 保留G={arr[60,60,1]}")

    # W11 矩形 / 椭圆四个角都能作为起笔点（反向拖动不塌缩）
    from PySide6.QtGui import QMouseEvent
    from snapeditor import (poly_ring_bounds, poly_next_vertex,
                            poly_prev_vertex, polygon_path as _ppath)

    def drag_draw(cv2, p0, p1, tool):
        cv2._set_tool(tool)

        def ev(typ, ip, buttons):
            sp = cv2._to_screen(QPoint(*ip))
            return QMouseEvent(typ, QPointF(sp), Qt.LeftButton, buttons,
                               Qt.NoModifier)

        cv2.mousePressEvent(ev(QEvent.Type.MouseButtonPress, p0, Qt.LeftButton))
        cv2.mouseMoveEvent(ev(QEvent.Type.MouseMove, p1, Qt.LeftButton))
        cv2.mouseReleaseEvent(ev(QEvent.Type.MouseButtonRelease, p1, Qt.NoButton))

    corners_ok = True
    for tool in ("rect", "ellipse"):
        for p0, p1 in (((200, 200), (80, 80)),    # 右下 → 左上
                       ((80, 200), (200, 80)),    # 左下 → 右上
                       ((200, 80), (80, 200))):   # 右上 → 左下
            cv2 = mk_canvas()
            drag_draw(cv2, p0, p1, tool)
            d = cv2.shapes[-1] if cv2.shapes else None
            r = d.rect if d is not None and d.rect else QRect()
            # 视图缩放换算有 ±1~2px 取整误差，允许容差
            good = (d is not None and d.rect is not None
                    and abs(r.x() - 80) <= 2 and abs(r.y() - 80) <= 2
                    and abs(r.width() - 120) <= 2
                    and abs(r.height() - 120) <= 2)
            corners_ok = corners_ok and good
            if not good:
                record(f"W11 {tool} 四角起笔", False, f"{p0}->{p1} rect={r}")
    record("W11 矩形/椭圆四个角都能作为起笔点", corners_ok)

    # W12 布尔结果可编辑：拆成多环顶点，锚点可拖、命中可用
    cv = mk_canvas()
    aa = Shape(kind="rect", rect=QRect(50, 50, 120, 120))
    bb_ = Shape(kind="rect", rect=QRect(80, 80, 60, 60))   # 完全在内 → 挖孔
    cv.shapes = [aa, bb_]
    cv._multi = [aa, bb_]
    cv.boolean_op("subtract")
    out = cv.shapes[0]
    rings_ok = (out.kind == "polygon" and out.path is None
                and len(out.rings) == 2 and len(out.points) >= 8
                and out.smooth_flags == [False] * len(out.points))
    rb = poly_ring_bounds(out)
    bounds_ok = (len(rb) == 2 and rb[0] == (0, out.rings[0])
                 and rb[1][0] == out.rings[0]
                 and sum(n for _, n in rb) == len(out.points))
    nxt = poly_next_vertex(out, out.rings[0] - 1)
    prv = poly_prev_vertex(out, out.rings[0])
    # 环内回绕：外环末点 → 0；孔环首点 → 孔环末点（各环独立闭合）
    wrap_ok = (nxt == 0 and prv == sum(out.rings) - 1
               and poly_prev_vertex(out, 0) == out.rings[0] - 1)
    p2 = _ppath(out)
    fill_ok = (p2.fillRule() == Qt.OddEvenFill and p2.elementCount() >= 8)
    # 差集结果轮廓（含挖孔）：孔内点不在轮廓里、实体点在轮廓里
    outline = shape_outline_path(out)
    hole_inside = not outline.contains(QPointF(100, 100))
    body_inside = outline.contains(QPointF(60, 60))
    # 锚点命中与拖动
    cv._selected = out
    vpos = out.points[0]
    hitv = cv._poly_hit_vertex(vpos)
    cv._poly_vertex = (out, 0)
    cv._mode = "poly_vertex"
    cv.mouseMoveEvent(QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(cv._to_screen(QPoint(vpos.x() + 5, vpos.y() + 7))),
        Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    dragged = out.points[0] == QPoint(vpos.x() + 5, vpos.y() + 7)
    cv._mode = "idle"
    cv._poly_vertex = None
    # 边命中（双击边转曲线）落在第一条边中点
    e0a = out.points[0]
    e0b = out.points[poly_next_vertex(out, 0)]
    emid = QPoint((e0a.x() + e0b.x()) // 2, (e0a.y() + e0b.y()) // 2)
    hite = cv._poly_hit_edge(emid)
    w12 = (rings_ok and bounds_ok and wrap_ok and fill_ok
           and hole_inside and body_inside and hitv is not None
           and dragged and hite is not None)
    record("W12 布尔结果拆多环锚点可编辑", w12,
           f"rings={out.rings} 环界={bounds_ok} 回绕={wrap_ok} "
           f"奇偶填充={fill_ok} 孔判定={hole_inside and body_inside} "
           f"锚点命中={hitv is not None} 拖动={dragged} 边命中={hite is not None}")

    # W13 布尔二次运算：可编辑结果仍能再参与并 / 差
    cv = mk_canvas()
    a, b = rects(cv)
    cv._multi = [a, b]
    cv.boolean_op("intersect")          # 结果 = (120,120,50,50)
    out = cv.shapes[0]
    c = Shape(kind="rect", rect=QRect(150, 150, 40, 40))   # 部分重叠
    cv.shapes.append(c)
    cv._multi = [out, c]
    ok2 = cv.boolean_op("union")        # 并集外接框 = (120,120,70,70)
    again = cv.shapes[-1]
    bb2 = shape_outline_path(again).boundingRect()
    w13 = (ok2 and len(cv.shapes) == 1 and again.rings
           and abs(bb2.x() - 120) < 1 and abs(bb2.y() - 120) < 1
           and abs(bb2.width() - 70) < 1 and abs(bb2.height() - 70) < 1)
    record("W13 布尔结果可再次参与布尔运算", w13,
           f"ok={ok2} rings={again.rings} bb={bb2}")


def test_v543_contact_email() -> None:
    """Stage V543：VA54.3 授权第 2 步改邮箱联系（无写死购买 URL）。"""
    from urllib.parse import unquote, unquote_to_bytes
    import lic_ui
    from license_core import CONTACT_EMAIL
    from snapui import CONTACT_EMAIL as UI_EMAIL
    from i18n_data import _ROWS

    # 1) 邮箱常量单一来源，snapui 与 lic_ui 共用同一份
    record("V543-1 snapui/lic_ui 共用同一邮箱常量",
           UI_EMAIL == CONTACT_EMAIL == "283096251@qq.com",
           f"ui={UI_EMAIL} core={CONTACT_EMAIL}")

    # 2) 不再有写死的 example.com 购买链接
    import inspect
    src = inspect.getsource(lic_ui)
    record("V543-2 源码不含 example.com 购买占位链接",
           "example.com" not in src and "BUY_URL" not in src)

    # 3) mailto 结构正确：主题/正文 GBK 编码、机器码在正文
    #    VA54.3 修正：中文改用 GBK，避免按 GBK 解码的客户端显示乱码
    url = lic_ui.contact_mailto("0123-4567-89AB-CDEF")
    dec = unquote(url, encoding="gbk")
    ok_url = (url.startswith("mailto:" + CONTACT_EMAIL + "?")
              and "subject=" in url and "body=" in url
              and "0123-4567-89AB-CDEF" in dec
              and "授权咨询" in dec
              and "请保留机器码" in dec)
    record("V543-3 mailto 含邮箱/主题/机器码", ok_url, url)

    # 4) 未传 code 时现场取机器码（非空、无异常）
    url2 = lic_ui.contact_mailto()
    record("V543-4 默认参数现场取机器码",
           url2.startswith("mailto:") and len(unquote(url2, encoding="gbk")) > 40,
           url2)

    # 7) 中文按 GBK 编码而非 UTF-8（按 GBK 解码得中文，按 UTF-8 解码会乱）
    raw = unquote_to_bytes(url)
    gbk_ok = "授权咨询" in raw.decode("gbk", "ignore")
    utf8_would_mangle = "授权咨询" not in raw.decode("utf-8", "ignore")
    record("V543-7 mailto 中文按 GBK 编码避免客户端乱码",
           gbk_ok and utf8_would_mangle,
           f"GBK解码得中文={gbk_ok} UTF8解码会乱={utf8_would_mangle}")

    # 5) 新标题词条 8 语言齐全，旧词条全清
    key = "2. 获取激活码"
    bad = [] if key in _ROWS and len(_ROWS[key]) == 8 else [key]
    old = [k for k in ("2. 打开购买页面下单", "前往购买页面",
                       "2. 联系作者 / 查看购买方式", "查看购买与联系方式")
           if k in _ROWS]
    record("V543-5 新标题 8 语言齐全且旧词条已移除",
           not bad and not old, f"缺失={bad} 残留旧={old}")

    # 6) 按钮文字直接取邮箱常量（无需翻译、单一来源）
    import inspect as _inspect
    lic_src = _inspect.getsource(lic_ui)
    btn_ok = ("QPushButton(CONTACT_EMAIL" in lic_src
              and "t(\"查看购买与联系方式\")" not in lic_src)
    record("V543-6 按钮文字直接显示邮箱常量", btn_ok)


def test_v543_save_and_transparency() -> None:
    """Stage V543b：VA54.3 保存改原生对话框 + 剪贴板透明修复。"""
    from pathlib import Path

    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    fp_src = Path(__file__).with_name("folder_picker.py").read_text(encoding="utf-8")
    print("\n--- Stage V543b: 保存不挂起 / 抠图透明粘贴 ---")

    # 1) folder_picker 新增 IFileSaveDialog 入口
    ok1 = (
        "def pick_save_file(" in fp_src
        and "_CLSID_FILE_SAVE_DIALOG" in fp_src
        and "_IID_FILE_SAVE_DIALOG" in fp_src
        and "FOS_OVERWRITEPROMPT" in fp_src
        and "saving=True" in fp_src
    )
    record("V543b-1 新增 IFileSaveDialog 原生保存入口", ok1)

    # 2) GUID 值正确（微软 .NET 源码里的权威值）
    ok2 = ("C0B4E2F3-BA21-4773-8DBA-335EC946EB8B" in fp_src
           and "84BCCD23-5FDE-4CDB-AEA4-AF64B83D78AB" in fp_src)
    record("V543b-2 保存对话框 GUID 正确", ok2)

    # 3) snap.py 三处保存统一走 ask_save_path，不再直接调 getSaveFileName
    direct = [ln.strip() for ln in snap_src.splitlines()
              if "QFileDialog.getSaveFileName(" in ln
              and not ln.strip().startswith("#")]
    ok3 = ("def ask_save_path(" in snap_src
           and "pick_save_file(title, str(default), owner, filters)" in snap_src
           and snap_src.count("path = ask_save_path(") == 3
           and len(direct) == 1)   # 仅 ask_save_path 回退里保留一处
    record("V543b-3 三处保存改走原生对话框", ok3,
           f"ask_save_path调用={snap_src.count('path = ask_save_path(')} 直接调用={len(direct)}")

    # 4) 回退分支保留（原生不可用时仍能保存）
    ok4 = ("except Exception:" in snap_src
           and "QFileDialog.getSaveFileName(" in snap_src)
    record("V543b-4 原生失败回退 Qt 对话框", ok4)

    # 5) 新增 PNG/JPEG 单语言词条齐全
    from i18n_data import _ROWS
    bad = [k for k in ("PNG 图片", "JPEG 图片")
           if k not in _ROWS or len(_ROWS[k]) != 8]
    record("V543b-5 PNG/JPEG 词条八语言齐全", not bad, f"缺失={bad}")


def test_v545_check_update() -> None:
    """Stage V545：「检查更新」只打开下载页，不联网比对、不替换文件。"""
    from PySide6.QtWidgets import QLabel, QPushButton

    import update_check as uc
    from i18n import t
    from i18n_data import _ROWS
    from snapui import AboutDialog

    print("\n--- Stage V545: 检查更新入口 ---")

    # 1) 默认跳 Gitee 发行版页（国内能开），且两个入口都是列表页、不是具体文件
    ok1 = (uc.DEFAULT_URL == uc.GITEE_RELEASES_URL
           and uc.GITEE_RELEASES_URL == "https://gitee.com/jamypan/snap-tool/releases"
           and uc.GITHUB_RELEASES_URL == "https://github.com/Jamypan/snap-tool/releases"
           and "/releases/download/" not in uc.DEFAULT_URL
           and "/releases/download/" not in uc.GITHUB_RELEASES_URL)
    record("V545-1 默认下载页为 Gitee 发行版列表页", ok1, uc.DEFAULT_URL)

    # 2) 未配置用默认值；settings.json 里配了合法 update_url 则优先
    custom = "https://pan.quark.cn/s/abc123"
    ok2a = uc.download_page_url({}) == uc.DEFAULT_URL
    ok2b = uc.download_page_url({"update_url": custom}) == custom
    record("V545-2 默认值 / 自定义 update_url 均生效", ok2a and ok2b,
           f"默认={ok2a} 覆盖={ok2b}")

    # 3) 非法地址一律回落，避免把用户带到非预期页面
    bad_cfgs = [
        {}, {"update_url": ""}, {"update_url": "   "},
        {"update_url": "javascript:alert(1)"}, {"update_url": "ftp://x"},
        {"update_url": 123}, {"update_url": None},
    ]
    ok3 = all(uc.download_page_url(c) == uc.DEFAULT_URL for c in bad_cfgs)
    record("V545-3 非法 update_url 回落到默认页", ok3)

    # 4) 关于窗口「软件信息」页有按钮和说明文字
    dlg = AboutDialog()
    btn = dlg.findChild(QPushButton, "aboutCheck")
    hint = dlg.findChild(QLabel, "updateHint")
    ok4 = (btn is not None and btn.text() == t("检查更新")
           and hint is not None and hint.text() == t("打开下载页查看最新版本，无需登录"))
    record("V545-4 关于窗口有「检查更新」按钮与提示", ok4,
           f"按钮={btn.text() if btn else None}")

    # 5) 点击后真的调用系统浏览器，且地址是默认下载页
    calls: list[str] = []

    class _FakeDesktop:
        @staticmethod
        def openUrl(url):  # noqa: N802
            calls.append(url.toString())
            return True

    real = uc.QDesktopServices
    uc.QDesktopServices = _FakeDesktop
    try:
        btn.click()
    finally:
        uc.QDesktopServices = real
    ok5 = calls == [uc.DEFAULT_URL]
    record("V545-5 点击后用系统浏览器打开下载页", ok5, str(calls))

    # 6) 新增三条文案 8 语言齐全（占位符一致性由 Stage O 全量校验）
    keys = ("检查更新", "打开下载页查看最新版本，无需登录",
            "无法自动打开浏览器，请手动访问：\n{url}")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)
    record("V545-6 检查更新文案八语言齐全", ok6)

    dlg.hide()
    dlg.deleteLater()

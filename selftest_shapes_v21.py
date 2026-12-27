# -*- coding: utf-8 -*-
"""形状四角缩放 / 旋转 / 文字背景 / v25 体积。

自动拆分自 selftest_editor.py；用 python selftest_editor.py 统一运行。
覆盖：test_v21_shape_corner_resize、test_v22_shape_rotation、test_v23_text_background、test_v24_text_input_position、test_v25_bundle_size
"""
from __future__ import annotations

from selftest_common import (
    QEvent, QPoint, QRect, Qt, QColor, QImage,
    QMouseEvent, QPainter, Overlay, Shape, Canvas, record,
    make_image, mouse_event,
)




def test_v21_shape_corner_resize() -> None:
    """Stage U：矩形 / 椭圆四角拖柄（Overlay + 窗口编辑器 + 放缩）。"""
    from pathlib import Path

    from PySide6.QtGui import QPixmap

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        SHAPE_MIN_SIZE,
        shape_corner_cursor,
        shape_corner_points,
        shape_hit_corner,
        shape_resize_rect,
    )

    P, M, R = (
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.MouseButtonRelease,
    )

    def overlay_event(typ, p: QPoint) -> QMouseEvent:
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    r = QRect(10, 20, 100, 60)
    pts = dict(shape_corner_points(r))

    # ---------------- U1~U5  纯几何函数 ----------------
    ok_u1 = (
        pts["nw"] == QPoint(10, 20) and pts["ne"] == QPoint(109, 20)
        and pts["se"] == QPoint(109, 79) and pts["sw"] == QPoint(10, 79)
        and len(shape_corner_points(r)) == 4
    )
    record("U1 四角点坐标与顺序正确（nw/ne/se/sw）", ok_u1,
           f"pts={[(k, v.x(), v.y()) for k, v in pts.items()]}")

    ok_u2 = (
        all(shape_hit_corner(r, p) == k for k, p in pts.items())
        and shape_hit_corner(r, QPoint(60, 50)) == ""
        and shape_hit_corner(r, QPoint(109 + 20, 79)) == ""
        and shape_hit_corner(QRect(), QPoint(10, 20)) == ""
    )
    record("U2 四角命中、中心与半径外不命中、空矩形不命中", ok_u2)

    a = shape_resize_rect(r, "se", QPoint(200, 150))
    b = shape_resize_rect(r, "nw", QPoint(0, 0))
    c = shape_resize_rect(r, "ne", QPoint(200, 0))
    d = shape_resize_rect(r, "sw", QPoint(0, 150))
    ok_u3 = (
        (a.left(), a.top(), a.right(), a.bottom()) == (10, 20, 200, 150)
        and (b.left(), b.top(), b.right(), b.bottom()) == (0, 0, 109, 79)
        and (c.left(), c.top(), c.right(), c.bottom()) == (10, 0, 200, 79)
        and (d.left(), d.top(), d.right(), d.bottom()) == (0, 20, 109, 150)
    )
    record("U3 拖任一角时对角精确固定，翻转不偏移 1px", ok_u3,
           f"se={a} nw={b} ne={c} sw={d}")

    tiny = shape_resize_rect(r, "se", QPoint(11, 21))
    flip = shape_resize_rect(r, "se", QPoint(0, 0))
    ok_u4 = (
        tiny.width() >= SHAPE_MIN_SIZE and tiny.height() >= SHAPE_MIN_SIZE
        and flip.left() == 0 and flip.top() == 0
        and flip.right() == 10 and flip.bottom() == 20   # se 的固定对角是 nw
        and shape_resize_rect(r, "xx", QPoint(500, 500)) == r
    )
    record("U4 最小尺寸 / 拖过对角翻转 / 非法角原样返回", ok_u4,
           f"tiny={tiny} flip={flip}")

    ok_u5 = (
        shape_corner_cursor("nw") == Qt.SizeFDiagCursor
        and shape_corner_cursor("se") == Qt.SizeFDiagCursor
        and shape_corner_cursor("ne") == Qt.SizeBDiagCursor
        and shape_corner_cursor("sw") == Qt.SizeBDiagCursor
        and shape_corner_cursor("") is None
    )
    record("U5 四角斜向缩放光标映射正确", ok_u5)

    # ---------------- U6~U11  窗口编辑器 Canvas ----------------
    cv = Canvas(make_image(1600, 900), [], None)
    cv.resize(1000, 680)
    cv._fit()

    def draw(kind: str, p1: QPoint, p2: QPoint):
        cv._set_tool(kind)
        cv.toolbar._on_tool(kind)
        cv.mousePressEvent(mouse_event(P, cv, p1))
        cv.mouseMoveEvent(mouse_event(M, cv, p2))
        cv.mouseReleaseEvent(mouse_event(R, cv, p2))
        return cv.shapes[-1]

    rect_s = draw("rect", QPoint(200, 150), QPoint(400, 300))
    r0 = QRect(rect_s.rect)
    rp = dict(shape_corner_points(rect_s.rect.normalized()))
    ok_u6 = (
        cv._selected is rect_s
        and len(cv._shape_corner_points()) == 4
        and cv._hit_shape_corner(rp["se"]) == "se"
        and cv._hit_shape_corner(rp["nw"]) == "nw"
    )
    record("U6 画完矩形自动选中并显示 4 个可命中的角柄", ok_u6,
           f"rect={rect_s.rect} handles={len(cv._shape_corner_points())}")

    cv.mousePressEvent(mouse_event(P, cv, rp["se"]))
    mode_press = cv._mode
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(520, 380)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(520, 380)))
    rr = rect_s.rect.normalized()
    ok_u7 = (
        mode_press == "resizing_shape" and cv._mode == "idle"
        and cv._selected is rect_s
        and abs(rr.left() - r0.left()) <= 2 and abs(rr.top() - r0.top()) <= 2
        and abs(rr.right() - 520) <= 3 and abs(rr.bottom() - 380) <= 3
        and cv.compose().width() == 1600 and cv.compose().height() == 900
    )
    record("U7 拖 se 角放大矩形：左上固定、状态复位、导出仍全分辨率", ok_u7,
           f"mode={mode_press}->{cv._mode} rect={rr}")

    ell = draw("ellipse", QPoint(600, 200), QPoint(760, 320))
    e0 = QRect(ell.rect)
    ep = dict(shape_corner_points(ell.rect.normalized()))
    cv.mousePressEvent(mouse_event(P, cv, ep["nw"]))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(560, 160)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(560, 160)))
    er = ell.rect.normalized()
    ok_u8 = (
        cv._selected is ell
        and abs(er.right() - e0.right()) <= 2
        and abs(er.bottom() - e0.bottom()) <= 2
        and abs(er.left() - 560) <= 3 and abs(er.top() - 160) <= 3
    )
    record("U8 椭圆拖 nw 角同样可缩放，对角固定", ok_u8, f"ellipse={er}")

    ep2 = dict(shape_corner_points(ell.rect.normalized()))
    before_flip = QRect(ell.rect)
    cv.mousePressEvent(mouse_event(P, cv, ep2["se"]))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(400, 100)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(400, 100)))
    fr = ell.rect.normalized()
    ok_u9 = (
        abs(fr.left() - 400) <= 3 and abs(fr.top() - 100) <= 3
        and abs(fr.right() - before_flip.left()) <= 2
        and abs(fr.bottom() - before_flip.top()) <= 2
        and fr.width() >= SHAPE_MIN_SIZE and fr.height() >= SHAPE_MIN_SIZE
    )
    record("U9 拖过对角翻转后仍保持可编辑的最小形状", ok_u9, f"flipped={fr}")

    cv._set_view_scale(cv.view_scale * 2.0, QPoint(cv.width() // 2, cv.height() // 2))
    zc = dict(shape_corner_points(ell.rect.normalized()))["nw"]
    cv.mousePressEvent(mouse_event(P, cv, zc))
    ok_u10 = cv._mode == "resizing_shape" and len(cv._shape_corner_points()) == 4
    cv.mouseReleaseEvent(mouse_event(R, cv, zc))
    record("U10 画布放大 2 倍后四角命中范围仍准确", ok_u10,
           f"scale={cv.view_scale:.3f} mode={cv._mode}")

    mos = Shape(kind="mosaic")
    mos.rect = QRect(100, 100, 80, 60)
    cv.shapes.append(mos)
    cv._selected = mos
    no_handles = (
        cv._shape_corner_points() == []
        and cv._hit_shape_corner(dict(shape_corner_points(mos.rect))["se"]) == ""
    )
    arr = Shape(kind="arrow")
    arr.start, arr.end = QPoint(10, 10), QPoint(90, 90)
    arrow_hit = None
    cv._selected = arr
    no_handles_arrow = cv._shape_corner_points() == []
    arrow_hit = cv._hit_arrow_endpoint(QPoint(90, 90), selected_only=True)
    ok_u11 = (
        no_handles and no_handles_arrow
        and arrow_hit is not None and arrow_hit[0] is arr
    )
    record("U11 马赛克/箭头不出现四角柄，箭头端点拉伸未回归", ok_u11)

    # ---------------- U12~U14  截图遮罩 Overlay ----------------
    ov = Overlay(make_image(400, 200), dpr=1.0)
    ov.resize(400, 200)
    ov.sel = QRect(10, 10, 360, 170)
    sel0 = QRect(ov.sel)
    ov._mode = "editing"
    sh = Shape(kind="ellipse")
    sh.rect = QRect(50, 50, 100, 60)
    sh.color = QColor(255, 0, 0)
    ov.shapes = [sh]
    ov._selected = sh
    op = dict(shape_corner_points(sh.rect.normalized()))
    hit_ok = ov._hit_shape_corner(op["se"]) == "se" and len(ov._shape_corner_points()) == 4
    ov.mousePressEvent(overlay_event(P, op["se"]))
    ov_mode = ov._mode
    ov.mouseMoveEvent(overlay_event(M, QPoint(220, 150)))
    ov.mouseReleaseEvent(overlay_event(R, QPoint(220, 150)))
    nr = sh.rect.normalized()
    ok_u12 = (
        hit_ok and ov_mode == "resizing_shape" and ov._mode == "editing"
        and ov.sel == sel0
        and (nr.left(), nr.top()) == (50, 50)
        and (nr.right(), nr.bottom()) == (220, 150)
    )
    record("U12 Overlay 拖角只改图形，不改选区、不误触选区八点", ok_u12,
           f"shape={nr} sel={ov.sel} mode={ov_mode}->{ov._mode}")

    op2 = dict(shape_corner_points(sh.rect.normalized()))
    ov.mousePressEvent(overlay_event(P, op2["se"]))
    ov.mouseMoveEvent(overlay_event(M, QPoint(390, 195)))
    ov.mouseReleaseEvent(overlay_event(R, QPoint(390, 195)))
    nr2 = sh.rect.normalized()
    mos2 = Shape(kind="mosaic")
    mos2.rect = QRect(60, 60, 80, 50)
    ov._selected = mos2
    ok_u13 = (
        (nr2.right(), nr2.bottom()) == (368, 178)
        and ov.sel == sel0
        and ov._shape_corner_points() == []
        and ov._hit_shape_corner(QPoint(139, 109)) == ""
    )
    record("U13 角点被限制在选区内；Overlay 马赛克无四角柄", ok_u13,
           f"clamped=({nr2.right()},{nr2.bottom()}) sel_bound=(368,178)")

    ov._selected = sh
    cv._selected = rect_s
    render_ok, err = True, ""
    try:
        pm = QPixmap(cv.size())
        cv.render(pm)
        pm2 = QPixmap(ov.size())
        ov.render(pm2)
    except Exception as exc:  # noqa: BLE001
        render_ok, err = False, str(exc)
    record("U14 两个编辑器绘制四角控制柄不抛异常", render_ok, err)

    # ---------------- U15  文档与 8 语言帮助 ----------------
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "corner handles",
        "ja": "四隅のハンドル",
        "ko": "모서리 핸들",
        "fr": "poignées d'angle",
        "de": "Eckgriffe",
        "es": "tiradores de esquina",
        "zh_TW": "四角控制點",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_u15 = (
        "v21" in readme and "四角" in readme
        and "四角" in HELP_HTML and not missing
    )
    record("U15 README / 中文帮助 / 7 语言帮助已同步四角缩放说明", ok_u15,
           f"missing={missing}")

    cv.close()
    ov.close()
    cv.deleteLater()
    ov.deleteLater()


def test_v22_shape_rotation() -> None:
    """Stage V：矩形 / 椭圆 / 文字旋转 + 整图旋转时文字联动。"""
    from pathlib import Path

    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QPixmap

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        ROTATABLE_KINDS,
        Overlay,
        Shape,
        draw_shape,
        normalize_angle,
        paint_shape_rotate_handle,
        rotate_angle_from_drag,
        rotate_point_about,
        shape_angle,
        shape_hit_rotate_handle,
        shape_hit_rotated_corner,
        shape_rotate_center,
        shape_rotate_handle_point,
        shape_rotate_point,
        shape_rotate_rect,
        shape_rotated_bbox,
        shape_rotated_corners,
        shape_text_box,
        shape_unrotate_point,
        shape_corner_points,
        shape_resize_rect,
        unrotate_point_about,
    )
    from snap_editor import Canvas

    P, M, R = (
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.MouseButtonRelease,
    )

    def ov_ev(typ, p: QPoint) -> QMouseEvent:
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    # ---------------- V1 角度归一化 / 变换往返 ----------------
    vals = [normalize_angle(x) for x in (0, 90, 180, 270, -190, 370)]
    sh = Shape(kind="rect")
    sh.rect = QRect(10, 20, 100, 60)
    sh.angle = 30.0
    back = shape_unrotate_point(sh, shape_rotate_point(sh, QPoint(10, 20)))
    ok_v1 = (
        vals == [0.0, 90.0, 180.0, -90.0, 170.0, 10.0]
        and abs(back.x() - 10) < 0.5 and abs(back.y() - 20) < 0.5
        and shape_angle(Shape(kind="mosaic")) == 0.0
    )
    record("V1 角度归一化与旋转变换往返", ok_v1, f"vals={vals} back={back}")

    # ---------------- V2 文字包围盒 / 外接框 / 中心 ----------------
    tx = Shape(kind="text", text="Hello", pos=QPoint(30, 80))
    tb = shape_text_box(tx)
    ok_v2 = (
        tb.width() >= 40 and tb.height() > 10
        and shape_rotate_rect(tx) == tb
        and abs(QRectF(tb).center().x() - shape_rotate_center(tx).x()) < 0.01
        and shape_rotate_rect(Shape(kind="pen")).isNull()
    )
    record("V2 文字包围盒 / 旋转外接框 / 旋转中心", ok_v2,
           f"textbox={tb} center={shape_rotate_center(tx)}")

    # ---------------- V3 旋转后四角 ----------------
    sh.angle = 90.0
    pts = shape_rotated_corners(sh)
    ok_v3 = (
        len(pts) == 4
        and pts[0] != dict(shape_corner_points(sh.rect))["nw"]
        and shape_hit_rotated_corner(sh, pts[2]) == "se"
        and shape_hit_rotated_corner(sh, QPoint(900, 900)) == ""
        and shape_rotated_bbox(sh).isValid()
        and shape_hit_rotated_corner(Shape(kind="text"), pts[0]) == ""
    )
    record("V3 旋转后四角点、命中与外接框", ok_v3,
           f"pts={[(p.x(), p.y()) for p in pts]}")

    # ---------------- V4 旋转柄 ----------------
    sh.angle = 30.0
    h = shape_rotate_handle_point(sh)
    ok_v4 = (
        shape_hit_rotate_handle(sh, h)
        and not shape_hit_rotate_handle(sh, h + QPoint(40, 40))
        and not shape_hit_rotate_handle(Shape(kind="mosaic"), h)
        and shape_hit_rotate_handle(tx, shape_rotate_handle_point(tx))
    )
    record("V4 旋转柄位置与命中，马赛克排除", ok_v4, f"handle={h}")

    # ---------------- V5 拖动转角 / 跨 ±180 / 吸附 ----------------
    c = QRect(10, 20, 100, 60).center()
    cf = QPointF(c)
    a90 = rotate_angle_from_drag(0, cf, QPoint(c.x(), c.y() - 50),
                                 QPoint(c.x() + 50, c.y()))
    across = rotate_angle_from_drag(170, cf, QPoint(c.x() - 50, c.y()),
                                    QPoint(c.x() + 50, c.y()))
    snap = rotate_angle_from_drag(0, cf, QPoint(c.x(), c.y() - 50),
                                  QPoint(c.x() + 36, c.y() - 35), True)
    ok_v5 = (
        abs(a90 - 90.0) < 0.01 and abs(across + 10.0) < 0.01
        and abs(snap - 45.0) < 0.01
        and abs(snap / 15 - round(snap / 15)) < 0.01
    )
    record("V5 拖动转角、跨 ±180 不跳变、Shift 吸附 15°", ok_v5,
           f"a90={a90} across={across} snap={snap}")

    # ---------------- V6 draw_shape 真的按角度绘制 ----------------
    base = make_image(300, 200, (255, 255, 255))

    def render_one(angle: float) -> QImage:
        im = QImage(300, 200, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = Shape(kind="rect", color=QColor(255, 0, 0))
        s.rect = QRect(40, 40, 160, 60)
        s.width = 4
        s.angle = angle
        draw_shape(p, s, base, 1.0)
        p.end()
        return im

    a0, a90img = render_one(0.0), render_one(90.0)
    diff = sum(
        1 for y in range(0, 200, 2) for x in range(0, 300, 2)
        if a0.pixelColor(x, y).rgb() != a90img.pixelColor(x, y).rgb()
    )
    ok_v6 = diff > 200
    record("V6 draw_shape 按角度绘制不同像素", ok_v6, f"diff_pixels={diff}")

    # ---------------- V6b 旋转文字像素中心不偏移 ----------------
    # Qt6 的 drawText(QPoint, str) 在旋转 world transform 下会把文字基线
    # 额外平移（实测约 2×ascent ≈ 63px），导致旋转文字整体错位；v22 改用
    # QPainterPath 字形路径绘制，像素中心必须贴合 shape_text_box() 中心。
    from PySide6.QtCore import QRectF
    from snapeditor import shape_text_box

    def text_pixel_center(angle: float):
        im = QImage(400, 400, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        pp = QPainter(im)
        pp.setRenderHint(QPainter.Antialiasing, True)
        ts = Shape(kind="text", text="ROTATE", pos=QPoint(100, 200),
                   color=QColor(220, 0, 0))
        ts.font_size = 34
        ts.angle = angle
        draw_shape(pp, ts, im, 1.0)
        pp.end()
        xs: list[int] = []
        ys: list[int] = []
        for yy in range(400):
            for xx in range(400):
                c = im.pixelColor(xx, yy)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(xx)
                    ys.append(yy)
        if not xs:
            return None
        return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)

    tbox = Shape(kind="text", text="ROTATE", pos=QPoint(100, 200))
    tbox.font_size = 34
    want = QRectF(shape_text_box(tbox)).center()
    centers = {a: text_pixel_center(a) for a in (0.0, 90.0, -90.0, 45.0)}
    ok_v6b = all(
        c is not None
        and abs(c[0] - want.x()) <= 6
        and abs(c[1] - want.y()) <= 6
        for c in centers.values()
    )
    record("V6b 旋转文字像素中心贴合包围盒中心（字形路径绘制）", ok_v6b,
           f"want=({want.x():.1f},{want.y():.1f}) " +
           " ".join(f"{a}°={c}" for a, c in centers.items()))

    # ---------------- V7~V10 Canvas 交互 ----------------
    cv = Canvas(make_image(1200, 800), [], None)
    cv.resize(1000, 680)
    cv._fit()
    cv._set_tool("rect")
    cv.mousePressEvent(mouse_event(P, cv, QPoint(200, 150)))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(400, 300)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(400, 300)))
    sh2 = cv.shapes[0]
    hp = cv._rotate_handle_pos()
    cv.mousePressEvent(mouse_event(P, cv, hp))
    mode_start = cv._mode
    cc = sh2.rect.center()
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(cc.x() + 70, cc.y() - 30)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(cc.x() + 70, cc.y() - 30)))
    ok_v7 = (
        cv._hit_rotate_handle(cv._rotate_handle_pos())
        and mode_start == "rotating_shape"
        and abs(sh2.angle) > 5
        and cv._mode == "idle"
        and cv.compose().size() == cv.base.size()
    )
    record("V7 Canvas 拖旋转柄改角度、状态复位、导出全分辨率", ok_v7,
           f"mode={mode_start}->{cv._mode} angle={sh2.angle}")

    cv._begin_shape_rotate(cv._rotate_handle_pos())
    cv._apply_shape_rotate(QPoint(cc.x() + 40, cc.y() - 40), snap=True)
    ok_v8 = abs(sh2.angle / 15 - round(sh2.angle / 15)) < 0.01
    record("V8 Canvas Shift 吸附到 15° 整数倍", ok_v8, f"angle={sh2.angle}")
    cv._mode, cv._rotating_shape = "idle", None

    sh2.angle = 0.0
    step_ok = cv.rotate_selected(90)
    cv._refresh_style_panel()
    # v44：角度控件已彻底移除（原来是无 parent 的独立小窗），旋转仍走菜单步进
    ok_v9 = (
        step_ok and abs(sh2.angle - 90.0) < 0.01
        and not hasattr(cv.style_panel, "_angle_slider")
        and not hasattr(cv.style_panel, "_angle_box")
    )
    record("V9 菜单 90° 步进 + 角度控件已移除", ok_v9,
           f"angle={sh2.angle} has_angle_ui={hasattr(cv.style_panel, '_angle_slider')}")

    tx2 = Shape(kind="text", text="ABC", pos=QPoint(500, 400))
    cv.shapes.append(tx2)
    cv._selected = tx2
    cv._on_select_changed()
    ok_v10 = (
        cv._hit_rotate_handle(cv._rotate_handle_pos())
        and cv.rotate_selected(90) and abs(tx2.angle - 90.0) < 0.01
        and tx2.kind in ROTATABLE_KINDS
    )
    record("V10 Canvas 文字可旋转（角度工具条已移除）", ok_v10,
           f"angle={tx2.angle}")

    # ---------------- V11 Overlay ----------------
    ov = Overlay(make_image(500, 400), dpr=1.0)
    ov.resize(500, 400)
    ov.sel = QRect(10, 10, 470, 370)
    ov._mode = "editing"
    osh = Shape(kind="ellipse")
    osh.rect = QRect(100, 100, 160, 90)
    ov.shapes = [osh]
    ov._selected = osh
    oh = ov._rotate_handle_pos()
    ov.mousePressEvent(ov_ev(P, oh))
    ov.mouseMoveEvent(ov_ev(M, oh + QPoint(0, 80)))
    ov.mouseReleaseEvent(ov_ev(R, oh + QPoint(0, 80)))
    ok_v11 = (
        abs(osh.angle) > 5
        and ov.sel == QRect(10, 10, 470, 370)
        and ov._mode == "editing"
        and ov._hit_rotate_handle(ov._rotate_handle_pos())
    )
    record("V11 Overlay 拖旋转柄改角度，选区与状态不变", ok_v11,
           f"angle={osh.angle} sel={ov.sel}")

    # ---------------- V12 旋转后四角缩放用局部坐标 ----------------
    sh3 = Shape(kind="rect")
    sh3.rect = QRect(10, 20, 100, 60)
    sh3.angle = 45.0
    c3 = shape_rotate_center(sh3)
    p0 = QPointF(77, 33)
    p2 = unrotate_point_about(rotate_point_about(p0, c3, 45), c3, 45)
    local = shape_unrotate_point(sh3, QPoint(200, 150)).toPoint()
    nr = shape_resize_rect(sh3.rect, "se", local)
    ok_v12 = (
        abs(p2.x() - p0.x()) < 0.01 and abs(p2.y() - p0.y()) < 0.01
        and nr.isValid() and nr.width() >= 8 and nr.height() >= 8
        and local != QPoint(200, 150)
    )
    record("V12 旋转后四角缩放用局部坐标、逆变换不漂移", ok_v12,
           f"local={local} resized={nr}")

    # ---------------- V13 整图旋转联动 ----------------
    c4 = Canvas(make_image(300, 200), [], None)
    c4.resize(1000, 680)
    c4._fit()
    rr = Shape(kind="rect", rect=QRect(20, 30, 80, 40))
    rr.angle = 30.0
    tt = Shape(kind="text", text="Hi", pos=QPoint(60, 90))
    mm = Shape(kind="mosaic", rect=QRect(100, 50, 30, 30))
    c4.shapes = [rr, tt, mm]
    c4.transform_image("cw")
    ok_v13 = (
        abs(c4.shapes[1].angle - 90.0) < 0.01
        and abs(c4.shapes[0].angle - 30.0) < 0.01
        and abs(c4.shapes[2].angle) < 0.01
    )
    c4.transform_image("ccw")
    ok_v13 = (
        ok_v13 and abs(c4.shapes[1].angle) < 0.01
        and abs(c4.shapes[0].angle - 30.0) < 0.01
    )
    c4.shapes[1].angle = 45.0
    c4.transform_image("flip_h")
    ok_v13 = ok_v13 and abs(c4.shapes[1].angle + 45.0) < 0.01
    c4.undo()
    # 撤销会换成快照里的克隆对象，必须读 c4.shapes 而不是旧引用
    ok_v13 = ok_v13 and abs(c4.shapes[1].angle - 45.0) < 0.01
    record("V13 整图旋转文字 ±90°、矩形角度不变、镜像取负、撤销恢复", ok_v13,
           f"text={c4.shapes[1].angle} rect={c4.shapes[0].angle}")

    # ---------------- V14 放缩后命中 ----------------
    cv._selected = sh2
    cv._set_view_scale(2.0)
    hp2 = cv._rotate_handle_pos()
    ok_v14 = (
        cv._hit_rotate_handle(hp2)
        and not cv._hit_rotate_handle(hp2 + QPoint(40, 40))
        and cv._rotate_handle_dist() >= 18
    )
    record("V14 画布放缩后旋转柄命中按显示比例反算", ok_v14,
           f"scale={cv.view_scale} dist={cv._rotate_handle_dist()}")

    # ---------------- V15 不可旋转标注 ----------------
    mo = Shape(kind="mosaic", rect=QRect(10, 10, 30, 30))
    cv._selected = mo
    ok_v15 = (
        cv._rotate_handle_pos() == QPoint()
        and not cv._hit_rotate_handle(cv._rotate_handle_pos())
        and cv._shape_corner_points() == []
        and not cv.rotate_selected(90)
        and abs(mo.angle) < 0.01
    )
    pm = QPixmap(cv.size())
    try:
        pmp = QPainter(pm)
        paint_shape_rotate_handle(pmp, mo)
        pmp.end()
        ov._selected = osh
        pm2 = QPixmap(ov.size())
        ov.render(pm2)
    except Exception as exc:  # noqa: BLE001
        ok_v15 = False
        print("    绘制异常：", exc)
    record("V15 马赛克无旋转柄、不受角度影响、绘制不抛错", ok_v15)

    # ---------------- V16 文档与 i18n ----------------
    from i18n_data import _ROWS as ROWS

    keys = ("旋转角度", "旋转选中形状",
            "顺时针旋转选中 90°", "逆时针旋转选中 90°")
    ok_keys = all(k in ROWS and len(ROWS[k]) == 8 and all(ROWS[k]) for k in keys)
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "rotation handle",
        "ja": "回転ハンドル",
        "ko": "회전 핸들",
        "fr": "poignée de rotation",
        "de": "Drehgriff",
        "es": "tirador de rotación",
        "zh_TW": "旋轉控制柄",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_v16 = (
        "v22" in readme and "旋转柄" in readme
        and "形状旋转" in HELP_HTML and "字形与底图一起旋转" in HELP_HTML
        and ok_keys and not missing
    )
    record("V16 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步", ok_v16,
           f"keys={ok_keys} missing={missing}")

    for w in (cv, ov, c4):
        w.close()
        w.deleteLater()


def test_v23_text_background() -> None:
    """Stage W：文字背景透明度 + 文字背景边框（颜色可透明 / 线宽 / 线型）。"""
    from pathlib import Path

    from PySide6.QtCore import QPoint, QRectF
    from PySide6.QtGui import QPainter

    from i18n_data import _ROWS as ROWS
    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import Overlay, StylePanel, Shape, draw_shape, shape_text_box

    def make_text() -> Shape:
        s = Shape(kind="text", text="HELLO", pos=QPoint(40, 100))
        s.font_size = 28
        s.color = QColor(0, 0, 0)
        return s

    def render(s: Shape) -> QImage:
        im = QImage(320, 200, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw_shape(p, s, im, 1.0)
        p.end()
        return im

    def red_stats(im: QImage):
        xs, ys = [], []
        for y in range(im.height()):
            for x in range(im.width()):
                c = im.pixelColor(x, y)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return 0, None
        return len(xs), ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)

    # ---------------- W1 默认字段 ----------------
    d = Shape(kind="text")
    ok_w1 = (
        d.bg_border is False
        and isinstance(d.bg_border_color, QColor)
        and d.bg_border_color.alpha() == 255
        and d.bg_border_width == 2
        and d.bg_border_style == "solid"
    )
    record("W1 文字背景边框默认值齐全", ok_w1,
           f"border={d.bg_border} width={d.bg_border_width} style={d.bg_border_style}")

    # ---------------- W2 背景透明度可调 ----------------
    s = make_text()
    s.bg_color = QColor(0, 0, 255, 64)
    box = shape_text_box(s)
    probe = (box.x() + 2, box.y() + box.height() // 2)
    im25 = render(s)
    c25 = im25.pixelColor(*probe)
    s.bg_color = QColor(0, 0, 255, 255)
    im100 = render(s)
    c100 = im100.pixelColor(*probe)
    ok_w2 = (c25.blue() - c25.red()) < (c100.blue() - c100.red()) - 80
    record("W2 文字背景透明度 25% 与 100% 渲染不同", ok_w2,
           f"diff25={c25.blue()-c25.red()} diff100={c100.blue()-c100.red()}")

    # ---------------- W3 填充与背景透明度各自独立 ----------------
    sp = StylePanel()
    got: list[dict] = []
    sp.style_changed.connect(lambda dct: got.append(dct))
    sp._fill_alpha_slider.setValue(20)
    sp._bg_alpha_slider.setValue(80)
    fills = [d["fill_color"] for d in got if "fill_color" in d]
    bgs = [d["bg_color"] for d in got if "bg_color" in d]
    a_fill = QColor(fills[-1]).alpha() if fills else -1
    a_bg = QColor(bgs[-1]).alpha() if bgs else -1
    pick_fill = QColor(sp._picked("fill_color", "#ff0000")).alpha()
    pick_bg = QColor(sp._picked("bg_color", "#00ff00")).alpha()
    ok_w3 = (a_fill == 51 and a_bg == 204 and pick_fill == 51 and pick_bg == 204)
    record("W3 填充透明度与背景透明度各自独立", ok_w3,
           f"fill={a_fill}/{pick_fill} bg={a_bg}/{pick_bg}")

    # ---------------- W4 边框开关 ----------------
    s = make_text()
    s.bg_color = QColor(0, 0, 255, 64)
    s.bg_border_color = QColor(220, 0, 0)
    n_off, _ = red_stats(render(s))
    s.bg_border = True
    n_on, _ = red_stats(render(s))
    ok_w4 = n_off == 0 and n_on > 40
    record("W4 启用边框后出现描边像素", ok_w4, f"off={n_off} on={n_on}")

    # ---------------- W5 边框颜色透明 ----------------
    s.bg_border_color = QColor(0, 0, 0, 0)
    n_trans, _ = red_stats(render(s))
    s.bg_border_color = QColor(220, 0, 0)
    ok_w5 = n_trans == 0
    record("W5 边框颜色设为透明等于不描边", ok_w5, f"transparent_pixels={n_trans}")

    # ---------------- W6 边框线宽 ----------------
    s.bg_border_width = 1
    n1, _ = red_stats(render(s))
    s.bg_border_width = 8
    n8, _ = red_stats(render(s))
    ok_w6 = n8 > n1 * 2
    record("W6 边框线宽 1 与 8 像素量不同", ok_w6, f"w1={n1} w8={n8}")

    # ---------------- W7 边框线型 ----------------
    s.bg_border_width = 4
    s.bg_border_style = "solid"
    n_solid, _ = red_stats(render(s))
    s.bg_border_style = "dash"
    n_dash, _ = red_stats(render(s))
    s.bg_border_style = "dot"
    n_dot, _ = red_stats(render(s))
    ok_w7 = n_solid > n_dash > 0 and n_solid > n_dot > 0 and n_dash != n_dot
    record("W7 边框实线 / 虚线 / 点线各不相同", ok_w7,
           f"solid={n_solid} dash={n_dash} dot={n_dot}")

    # ---------------- W8 只描边不填背景 ----------------
    s.bg_color = None
    s.bg_border = True
    s.bg_border_style = "solid"
    n_only, _ = red_stats(render(s))
    ok_w8 = n_only > 40
    record("W8 无背景色时也能单独显示边框", ok_w8, f"pixels={n_only}")

    # ---------------- W9 旋转文字时边框跟着转 ----------------
    s.bg_color = QColor(0, 0, 255, 64)
    s.angle = 90.0
    n_rot, center_rot = red_stats(render(s))
    want = QRectF(shape_text_box(s)).center()
    ok_w9 = (
        n_rot > 40 and center_rot is not None
        and abs(center_rot[0] - want.x()) <= 8
        and abs(center_rot[1] - want.y()) <= 8
    )
    record("W9 旋转文字时边框一起转且位置正确", ok_w9,
           f"pixels={n_rot} center={center_rot} want=({want.x():.1f},{want.y():.1f})")

    # ---------------- W10 面板边框信号 ----------------
    got.clear()
    sp._bg_border_check.setChecked(True)
    sp._bg_border_btns[0].click()
    sp._bg_border_transparent_btn.click()
    keys = [list(d)[0] for d in got]
    colors = [d["bg_border_color"] for d in got if "bg_border_color" in d]
    ok_w10 = (
        any(d.get("bg_border") is True for d in got)
        and len(colors) >= 2
        and QColor(colors[0]).alpha() == 255
        and QColor(colors[-1]).alpha() == 0
    )
    record("W10 面板启用边框 / 预设色 / ∅ 透明信号正确", ok_w10,
           f"keys={keys} alphas={[QColor(c).alpha() for c in colors]}")

    # ---------------- W11 set_state 回填 ----------------
    t = make_text()
    t.bg_color = QColor(0, 0, 255, 64)
    t.bg_border = True
    t.bg_border_color = QColor(255, 0, 0)
    t.bg_border_width = 7
    t.bg_border_style = "dash"
    sp.set_state(t, {})
    ok_w11 = (
        sp._bg_check.isChecked() and sp._bg_border_check.isChecked()
        and sp._bg_alpha_slider.value() == 25
        and sp._bg_border_width_slider.value() == 7
        and sp._bg_border_style_combo.currentData() == "dash"
        # 离屏下面板本身没 show()，子控件 isVisible() 恒 False，用 isHidden()
        and not sp._bg_border_transparent_btn.isHidden()
        and not sp._bg_border_width_slider.isHidden()
    )
    record("W11 面板状态回填颜色 / 透明度 / 线宽 / 线型", ok_w11,
           f"alpha={sp._bg_alpha_slider.value()} width={sp._bg_border_width_slider.value()} "
           f"style={sp._bg_border_style_combo.currentData()}")

    # ---------------- W12 Canvas 应用新样式键 ----------------
    cv = Canvas(make_image(400, 300), [], None)
    cv.resize(900, 600)
    cv._fit()
    ct = make_text()
    cv.shapes.append(ct)
    cv._selected = ct
    cv._apply_style({
        "bg_color": "#40ff0000",
        "bg_border": True,
        "bg_border_color": "#ff00aa00",
        "bg_border_width": 5,
        "bg_border_style": "dot",
    })
    ok_cv = (
        ct.bg_border is True and ct.bg_border_width == 5
        and ct.bg_border_style == "dot"
        and ct.bg_color.alpha() == 64
        and ct.bg_border_color.green() == 170
    )
    cv._selected = None
    cv._apply_style({"bg_border_width": 9, "bg_border_style": "dash"})
    ok_cv = ok_cv and cv._bg_border_width == 9 and cv._bg_border_style == "dash"
    record("W12 Canvas 选中标注与新建默认值都写入新键", ok_cv,
           f"shape=({ct.bg_border},{ct.bg_border_width},{ct.bg_border_style}) "
           f"default=({cv._bg_border_width},{cv._bg_border_style})")

    # ---------------- W13 Overlay 应用新样式键 ----------------
    ov = Overlay(make_image(400, 300), dpr=1.0)
    ot = make_text()
    ov.shapes.append(ot)
    ov._selected = ot
    ov._apply_style({
        "bg_border": True,
        "bg_border_color": "#ffff0000",
        "bg_border_width": 6,
        "bg_border_style": "dash",
    })
    ok_ov = (
        ot.bg_border is True and ot.bg_border_width == 6
        and ot.bg_border_style == "dash"
        and ot.bg_border_color.red() == 255
        and ov._bg_border_width == 6
    )
    record("W13 Overlay 同样写入新键", ok_ov,
           f"shape=({ot.bg_border},{ot.bg_border_width},{ot.bg_border_style})")

    # ---------------- W14 克隆与撤销保留边框字段 ----------------
    cl = Canvas._clone(ct)
    ok_cl = (
        cl.bg_border == ct.bg_border
        and cl.bg_border_width == ct.bg_border_width
        and cl.bg_border_style == ct.bg_border_style
        and QColor(cl.bg_border_color) == QColor(ct.bg_border_color)
    )
    cv2 = Canvas(make_image(400, 300), [], None)
    cv2.resize(900, 600)
    cv2._fit()
    cv2.shapes = [make_text()]
    cv2.shapes[0].bg_border = True
    cv2.shapes[0].bg_border_width = 6
    cv2.shapes[0].bg_border_style = "dash"
    cv2.shapes[0].bg_border_color = QColor(255, 0, 0)
    cv2.transform_image("cw")
    cv2.undo()
    u = cv2.shapes[0]
    ok_w14 = (
        ok_cl and u.bg_border is True and u.bg_border_width == 6
        and u.bg_border_style == "dash" and u.bg_border_color.red() == 255
    )
    record("W14 克隆 / 撤销恢复边框全部字段", ok_w14,
           f"clone={ok_cl} undo=({u.bg_border},{u.bg_border_width},{u.bg_border_style})")

    # ---------------- W15 文档与 i18n 同步 ----------------
    keys = ("背景透明度", "文字背景边框", "启用边框",
            "边框颜色", "边框线宽", "边框线型")
    ok_keys = all(k in ROWS and len(ROWS[k]) == 8 and all(ROWS[k]) for k in keys)
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "Background opacity", "ja": "背景の不透明度",
        "ko": "배경 불투명도", "fr": "Opacité du fond",
        "de": "Hintergrund-Deckkraft", "es": "Opacidad del fondo",
        "zh_TW": "背景透明度",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_w15 = (
        "v23" in readme and "文字背景边框" in readme
        and "文字背景透明度" in HELP_HTML and "文字背景边框" in HELP_HTML
        and ok_keys and not missing
    )
    record("W15 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步", ok_w15,
           f"keys={ok_keys} missing={missing}")

    for w in (sp, cv, ov, cv2):
        w.close()
        w.deleteLater()


def test_v24_text_input_position() -> None:
    """Stage X：文字提交后不跳位（QLineEdit 左上角 ≠ Shape.pos 基线）。"""
    from pathlib import Path

    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        Overlay, Shape, draw_shape, shape_rotate_point,
        text_edit_baseline_offset,
    )
    from snap_editor import Canvas

    def red_bbox(im: QImage):
        xs, ys = [], []
        for y in range(im.height()):
            for x in range(im.width()):
                c = im.pixelColor(x, y)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(x)
                    ys.append(y)
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    def edit_pixels(e, w, h):
        im = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        e.render(im, e.pos())
        return red_bbox(im)

    def shape_pixels(s, w, h, base):
        im = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw_shape(p, s, base, 1.0)
        p.end()
        return red_bbox(im)

    def shape_pixels_screen(cv, s, base):
        """把图像坐标里的标注按视图变换画到屏幕坐标，便于和输入框比像素。"""
        im = QImage(cv.width(), cv.height(), QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.translate(cv.off_x, cv.off_y)
        p.scale(cv.view_scale, cv.view_scale)
        draw_shape(p, s, base, 1.0)
        p.end()
        return red_bbox(im)

    def aligned(a, b, tol=2):
        return (a is not None and b is not None
                and all(abs(x - y) <= tol for x, y in zip(a, b)))

    # ---------------- X1~X3 新建文字：像素对齐 / 旧写法确实跳位 ----------------
    rows = []
    for fs in (18, 28, 34, 48):
        base = make_image(600, 400, (255, 255, 255))
        ov = Overlay(base, dpr=1.0)
        ov._font_size = fs
        ov._begin_text(QPoint(100, 150))
        e = ov._text_edit
        e.setText("TEST")
        off = text_edit_baseline_offset(e)
        b_edit = edit_pixels(e, 600, 400)
        ov._commit_text()
        s = ov.shapes[-1]
        b_new = shape_pixels(s, 600, 400, base)
        # 旧实现：直接把输入框左上角当基线
        old = Shape(kind="text", text="TEST", pos=QPoint(e.pos()),
                    font_size=fs, color=QColor(s.color))
        b_old = shape_pixels(old, 600, 400, base)
        rows.append((fs, off, b_edit, b_new,
                     b_edit[1] - b_old[1] if b_edit and b_old else 0))
        ov.close()
        ov.deleteLater()

    dys = [r[1].y() for r in rows]
    ok_x1 = (all(r[1].x() > 0 and r[1].y() >= r[0] * 0.6 for r in rows)
             and dys == sorted(dys) and dys[0] < dys[-1])
    record("X1 左上角→基线偏移随字号增长且非零", ok_x1,
           f"offsets={[(r[0], r[1].x(), r[1].y()) for r in rows]}")

    ok_x2 = all(aligned(r[2], r[3], 2) for r in rows)
    record("X2 各字号输入框文字与提交后绘制像素重合", ok_x2,
           f"pairs={[(r[0], r[2], r[3]) for r in rows]}")

    ok_x3 = all(r[4] >= 15 for r in rows)
    record("X3 回归锁定：旧写法会让文字上跳 ≥15px", ok_x3,
           f"jumps={[(r[0], r[4]) for r in rows]}")

    # ---------------- X4 Overlay 双击编辑：反放输入框、位置不漂移 ----------------
    base = make_image(600, 400, (255, 255, 255))
    ov = Overlay(base, dpr=1.0)
    ov._font_size = 34
    s = Shape(kind="text", text="HELLO", pos=QPoint(150, 220))
    s.font_size = 34
    s.color = QColor(255, 59, 48)
    ov.shapes.append(s)
    ov._selected = s
    b_before = shape_pixels(s, 600, 400, base)
    ov._begin_text(QPoint(0, 0), existing=s)
    e = ov._text_edit
    off = text_edit_baseline_offset(e)
    # 双击编辑默认全选文本（蓝底白字），先取消选区才能比对字形颜色
    e.deselect()
    b_edit4 = edit_pixels(e, 600, 400)
    placed = e.pos() == s.pos - off
    e.setText("WORLD")
    ov._commit_text()
    ok_x4 = (placed and s.pos == QPoint(150, 220) and s.text == "WORLD"
             and aligned(b_before, b_edit4, 2))
    record("X4 双击编辑时输入框盖在原字上、提交后坐标不变", ok_x4,
           f"placed={placed} pos={s.pos} bbox={b_before}/{b_edit4}")
    ov.close()
    ov.deleteLater()

    # ---------------- X5 Canvas 新建（1:1）像素对齐 ----------------
    base = make_image(900, 600, (255, 255, 255))
    cv = Canvas(base, [], None)
    cv.resize(1000, 700)
    cv._fit()
    cv._set_view_scale(1.0)
    cv._font_size = 30
    cv._set_tool("text")
    cv._begin_text(QPoint(200, 240))
    e = cv._text_edit
    e.setText("TEST")
    b_edit5 = edit_pixels(e, cv.width(), cv.height())
    want5 = cv._to_image(e.pos() + text_edit_baseline_offset(e))
    cv._commit_text()
    s5 = cv.shapes[-1]
    b_new5 = shape_pixels_screen(cv, s5, base)
    ok_x5 = s5.pos == want5 and aligned(b_edit5, b_new5, 4)
    record("X5 窗口编辑器 1:1 视图：提交后文字像素不位移", ok_x5,
           f"pos={s5.pos} want={want5} bbox={b_edit5}/{b_new5}")

    # ---------------- X6 Canvas 缩放视图 ----------------
    zoom = []
    for vs in (0.75, 1.5, 0.5):
        c = Canvas(base, [], None)
        c.resize(1000, 700)
        c._fit()
        c._set_view_scale(vs)
        c._font_size = 30
        c._set_tool("text")
        c._begin_text(QPoint(200, 240))
        ed = c._text_edit
        ed.setText("TEST")
        b_e = edit_pixels(ed, c.width(), c.height())
        want = c._to_image(ed.pos() + text_edit_baseline_offset(ed))
        c._commit_text()
        sh = c.shapes[-1]
        b_s = shape_pixels_screen(c, sh, base)
        zoom.append((vs, sh.pos == want, aligned(b_e, b_s, 6)))
        c.close()
        c.deleteLater()
    ok_x6 = all(a and b for _, a, b in zoom)
    record("X6 放大 / 缩小视图下按屏幕字号换算仍对齐", ok_x6, f"scales={zoom}")

    # ---------------- X7 Canvas 双击编辑（含旋转文字）往返 ----------------
    cv7 = Canvas(base, [], None)
    cv7.resize(1000, 700)
    cv7._fit()
    s7 = Shape(kind="text", text="HELLO", pos=QPoint(300, 260))
    s7.font_size = 28
    s7.color = QColor(255, 59, 48)
    cv7.shapes = [s7]
    cv7._selected = s7
    roundtrip = []
    for ang in (0.0, 90.0, -35.0):
        s7.angle = ang
        before = QPoint(s7.pos)
        cv7._begin_text(QPoint(0, 0), existing=s7)
        ed = cv7._text_edit
        off = text_edit_baseline_offset(ed)
        want = cv7._to_screen(shape_rotate_point(s7, before)) - off
        placed7 = ed.pos() == want
        ed.setText("EDIT")
        cv7._commit_text()
        roundtrip.append((ang, placed7, s7.pos == before))
    ok_x7 = all(a and b for _, a, b in roundtrip)
    record("X7 双击编辑（含旋转文字）输入框落点正确、坐标不漂移", ok_x7,
           f"roundtrip={roundtrip}")
    cv7.close()
    cv7.deleteLater()

    # ---------------- X8 高 DPI 遮罩 ----------------
    ov8 = Overlay(make_image(600, 400, (255, 255, 255)), dpr=2.0)
    ov8._font_size = 28
    ov8._begin_text(QPoint(100, 150))
    ed8 = ov8._text_edit
    ed8.setText("TEST")
    target8 = ed8.pos() + text_edit_baseline_offset(ed8)
    ov8._commit_text()
    s8 = ov8.shapes[-1]
    phys = ov8.to_phys(QRect(s8.pos.x(), s8.pos.y(), 1, 1)).topLeft()
    ok_x8 = (s8.pos == target8
             and abs(phys.x() - target8.x() * 2) <= 1
             and abs(phys.y() - target8.y() * 2) <= 1)
    record("X8 高 DPI 遮罩逻辑坐标 / 物理坐标换算不丢偏移", ok_x8,
           f"pos={s8.pos} phys={phys}")
    ov8.close()
    ov8.deleteLater()

    # ---------------- X9 连续输入与撤销 ----------------
    cv9 = Canvas(base, [], None)
    cv9.resize(1000, 700)
    cv9._fit()
    cv9._set_tool("text")
    want9 = []
    for pt in (QPoint(120, 120), QPoint(360, 280)):
        cv9._begin_text(pt)
        ed = cv9._text_edit
        ed.setText("AB")
        want9.append(cv9._to_image(ed.pos() + text_edit_baseline_offset(ed)))
        cv9._commit_text()
    ok_before = len(cv9.shapes) == 2 and cv9.shapes[0].pos == want9[0] \
        and cv9.shapes[1].pos == want9[1]
    cv9.undo()
    ok_x9 = (ok_before and len(cv9.shapes) == 1
             and cv9.shapes[0].pos == want9[0])
    record("X9 连续输入互不干扰、撤销恢复正确位置", ok_x9,
           f"positions={want9} undo_count={len(cv9.shapes)}")
    cv9.close()
    cv9.deleteLater()
    cv.close()
    cv.deleteLater()

    # ---------------- X10 文档同步 ----------------
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "where you typed", "ja": "入力した位置",
        "ko": "입력한 위치", "fr": "position saisie",
        "de": "eingegebenen Position", "es": "posición escrita",
        "zh_TW": "輸入的位置",
    }
    missing = [code for code, mark in markers.items()
               if mark not in help_html(code)]
    ok_x10 = ("v24" in readme and "文字输入位置" in readme
              and "输入位置" in HELP_HTML and not missing)
    record("X10 README / 中文帮助 / 7 语言帮助同步输入位置修复", ok_x10,
           f"missing={missing}")


def test_v25_bundle_size() -> None:
    """Stage Y：v25 绿色版瘦身只改打包配置，锁住过滤规则与 optimize 设置。"""
    import re
    from pathlib import Path

    spec = Path(__file__).with_name("SnapTool.spec").read_text(encoding="utf-8")
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")

    # ---------------- Y1 冗余文件过滤规则仍在 ----------------
    must_drop = (
        "opencv_videoio_ffmpeg", "opengl32sw.dll", "qt6qml",
        "qt6virtualkeyboard", "qt6opengl", "qt6svg",
        "plugins/platforms/qdirect2d", "plugins/imageformats/qgif",
        "plugins/tls/", "pil/_avif", "cryptography/hazmat/bindings/_rust",
        "onnxruntime/datasets/", "onnxruntime/tools/", ".dist-info/",
        "chardet/models/", "certifi/cacert.pem",
    )
    missing = [k for k in must_drop if k not in spec]
    record("Y1 spec 保留冗余文件过滤规则", not missing, f"missing={missing}")

    # ---------------- Y2 过滤名单不能误伤必需文件 ----------------
    def tuple_items(var: str) -> list[str]:
        m = re.search(var + r"\s*=\s*\((.*?)\n\)", spec, re.S)
        return re.findall(r"'([^']+)'", m.group(1)) if m else []

    items = [x.lower() for x in tuple_items("_drop_binaries")
             + tuple_items("_drop_datas")]
    forbidden = (
        "cv2/cv2", "pp-ocrv6", "onnxruntime/capi", "qt6core", "qt6gui",
        "qt6widgets", "qwindows", "qico", "qjpeg", "qwebp",
        "ocr_test", "app.ico", "avatar",
    )
    bad = [(k, f) for k in items for f in forbidden if f in k]
    # VA56.1 离线瘦身：QtNetwork 与 OpenSSL 运行库已改为刻意剔除
    slim_drop = all(
        any(key in k for k in items)
        for key in ("qt6network", "libcrypto", "libssl")
    )
    record("Y2 过滤规则不误伤必需依赖", bool(items) and not bad and slim_drop,
           f"rules={len(items)} bad={bad} slim_drop={slim_drop}")

    # ---------------- Y3 optimize 必须保持 0 ----------------
    ok_y3 = (re.search(r"optimize\s*=\s*0\s*,", spec) is not None
             and "numpy" in spec and "docstring" in spec)
    record("Y3 optimize=0（numpy docstring 回归锁定）", ok_y3,
           f"optimize0={bool(re.search(r'optimize\s*=\s*0\s*,', spec))}")

    # ---------------- Y4 README 体积数字同步 ----------------
    marks = ("v25", "265 MB", "117 MB", "238 项")
    absent = [m for m in marks if m not in readme]
    record("Y4 README 同步 v25 体积数字", not absent, f"absent={absent}")

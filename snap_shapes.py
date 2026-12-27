# -*- coding: utf-8 -*-
"""snap_shapes.py —— Shape 标注数据结构、多边形/形状渲染与文字基线辅助。

从 snapeditor.py 拆出；snapeditor 会重新导出这里的全部名字。"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPolygonF,
)
from PySide6.QtWidgets import QLineEdit, QStyle, QStyleOptionFrame

from snap_geom import (
    DEFAULT_PEN,
    FONT_SIZE,
    PEN_WIDTH,
    TEXT_BG_RADIUS,
    shape_rotation_transform,
    shape_text_box,
)

__all__ = [
    'Shape', 'poly_ring_bounds', 'poly_next_vertex', 'poly_prev_vertex',
    'polygon_path', 'shape_outline_path', '_pixelated', 'LINE_STYLES',
    '_make_pen', '_unit_dir', '_path_arclengths', '_point_at_arclen',
    '_pen_tangent', 'effective_barb', '_arrow_head', '_stroke_seg',
    '_draw_line_arrows', 'PEN_SMOOTH_LEVELS', 'PEN_SMOOTH_LABELS', 'PEN_SMOOTH_RADIUS',
    'PEN_SMOOTH_DEFAULT', '_pen_smooth', 'PEN_ARROW_BITE', 'PEN_ARROW_BARB',
    'get_pen_smooth', 'set_pen_smooth', 'pen_smooth_min_step', '_moving_average',
    '_smooth_polyline', '_draw_pen_arrows', 'draw_shape', '_draw_shape_raw',
    'PRESET_COLORS', '_text_edit_color', 'LINE_EDIT_INNER_MARGIN', 'text_edit_baseline_offset',
]


@dataclass
class Shape:
    """一条标注。用 kind 区分，未用到的字段留空。

    所有标注都支持：color（线条色/文字色）、width（粗细）、line_style（线型）。
    封闭图形（rect/ellipse/mosaic）的边框用 color，额外支持 fill_color（填充色）。
    文字额外支持 font_size、bg_color（背景色，带 alpha 可调透明度）；
    背景框还能描边：bg_border / bg_border_color / bg_border_width /
    bg_border_style，边框色可设为全透明（等于不描边）。
    画笔（pen）额外支持 pen_arrow_start / pen_arrow_end：在路径起点 / 终点画箭头。
    矩形 / 椭圆 / 文字额外支持 angle：绕自身中心的旋转角度（度，顺时针为正）。
    """

    kind: str
    color: QColor = field(default_factory=lambda: QColor(DEFAULT_PEN))
    width: int = PEN_WIDTH
    line_style: str = "solid"                 # solid | dash | dot
    rect: QRect | None = None                 # rect / ellipse / mosaic
    start: QPoint | None = None               # arrow
    end: QPoint | None = None                 # arrow
    points: list[QPoint] = field(default_factory=list)   # pen
    text: str = ""                            # text
    pos: QPoint | None = None                 # text
    font_size: int = FONT_SIZE
    bold: bool = False                        # text 加粗
    bg_color: QColor | None = None            # text 背景色（None=透明背景，alpha 可调）
    bg_border: bool = False                   # text 背景框是否描边
    bg_border_color: QColor | None = field(   # text 背景框边框色（alpha=0 = 透明）
        default_factory=lambda: QColor("#ff000000"))
    bg_border_width: int = 2                  # text 背景框边框线宽
    bg_border_style: str = "solid"            # text 背景框边框线型 solid/dash/dot
    fill_color: QColor | None = None          # 封闭图形填充色（None=不填充）
    pen_arrow_start: bool = False             # pen 路径起点箭头
    pen_arrow_end: bool = False               # pen 路径终点箭头
    angle: float = 0.0                        # rect / ellipse / text 绕中心旋转（度）
    # VA54：polygon 专用字段全部带默认值，老构造点不必改。
    closed: bool = True                       # 多边形是否闭合
    smooth_flags: list[bool] = field(default_factory=list)   # 每点：平滑 / 尖角
    curved_edges: dict[int, tuple[QPointF, QPointF]] = field(
        default_factory=dict)                 # 边序号 -> (控制点1, 控制点2)
    # 布尔运算结果：按子路径拆成多个顶点环（外环 + 挖孔环），
    # 顶点 / 边仍可像普通多边形一样编辑；rings 为空表示单环。
    rings: list[int] = field(default_factory=list)
    # 兼容旧路径表示：非 None 时优先按整条 path 绘制（不再由布尔运算产生）。
    path: QPainterPath | None = None


def poly_ring_bounds(s: Shape) -> list[tuple[int, int]]:
    """返回 [(环起点偏移, 环点数), ...]；rings 为空时把全部点视作单环。"""
    sizes = list(getattr(s, "rings", ()) or ())
    if not sizes:
        if not s.points:
            return []
        sizes = [len(s.points)]
    out: list[tuple[int, int]] = []
    off = 0
    for n in sizes:
        out.append((off, int(n)))
        off += int(n)
    return out


def poly_next_vertex(s: Shape, i: int) -> int:
    """顶点 i 在其所在环内的下一个顶点下标（多环感知，环内首尾相连）。"""
    for start, n in poly_ring_bounds(s):
        if start <= i < start + n:
            return start + (i - start + 1) % n
    return (i + 1) % len(s.points) if s.points else i


def poly_prev_vertex(s: Shape, i: int) -> int:
    """顶点 i 在其所在环内的上一个顶点下标（多环感知）。"""
    for start, n in poly_ring_bounds(s):
        if start <= i < start + n:
            return start + (i - start - 1) % n
    return (i - 1) % len(s.points) if s.points else i


def polygon_path(s: Shape) -> QPainterPath:
    """VA54：按顶点 / 曲线控制点构造多边形 QPainterPath（逻辑坐标）。

    多环（布尔运算结果：外环 + 挖孔环）时按 OddEven 填充规则逐环构造，
    挖孔环会在填充时形成孔洞；描边仍沿每个环的边界走一圈。
    """
    pts = list(getattr(s, "points", ()) or ())
    path = QPainterPath()
    if len(pts) < 2:
        return path
    closed = bool(getattr(s, "closed", True))
    rings = poly_ring_bounds(s)
    edges = getattr(s, "curved_edges", {}) or {}
    for start, n in rings:
        if n < 2:
            continue
        path.moveTo(QPointF(pts[start]))
        count = n if closed else n - 1
        for j in range(start, start + count):
            ctrl = edges.get(j)
            end = QPointF(pts[poly_next_vertex(s, j)])
            if ctrl and len(ctrl) == 2:
                path.cubicTo(QPointF(ctrl[0]), QPointF(ctrl[1]), end)
            else:
                path.lineTo(end)
        if closed:
            path.closeSubpath()
    if len(rings) > 1:
        path.setFillRule(Qt.OddEvenFill)
    return path


def shape_outline_path(s: Shape) -> QPainterPath:
    """封闭图形 -> 用于布尔运算的 QPainterPath（逻辑坐标，旋转已烘焙）。

    rect / ellipse / polygon 直接构造；布尔运算结果自带 path（可能含孔洞），
    直接复用，避免「转多边形」时丢失曲线与挖空区域。
    """
    sp = getattr(s, "path", None)
    if sp is not None and not sp.isEmpty():
        path = QPainterPath(sp)
    elif s.kind == "rect" and s.rect is not None:
        path = QPainterPath()
        path.addRect(QRectF(s.rect))
    elif s.kind == "ellipse" and s.rect is not None:
        path = QPainterPath()
        path.addEllipse(QRectF(s.rect))
    elif s.kind == "polygon":
        path = polygon_path(s)
    else:
        return QPainterPath()
    tf = shape_rotation_transform(s)
    if not tf.isIdentity():
        path = tf.map(path)
    return path


def _pixelated(src: QImage, block: int = 12) -> QImage:
    """把图片按 block 像素块做马赛克。"""
    w, h = src.width(), src.height()
    if w < 2 or h < 2:
        return src
    bw, bh = max(1, w // block), max(1, h // block)
    small = src.scaled(bw, bh, Qt.IgnoreAspectRatio, Qt.FastTransformation)
    return small.scaled(w, h, Qt.IgnoreAspectRatio, Qt.FastTransformation)


LINE_STYLES = {
    "solid": Qt.SolidLine,
    "dash": Qt.DashLine,
    "dot": Qt.DotLine,
}


def _make_pen(s: Shape) -> QPen:
    """根据标注的线型/颜色/粗细生成画笔。"""
    pen = QPen(s.color)
    pen.setWidth(s.width)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    pen.setStyle(LINE_STYLES.get(s.line_style, Qt.SolidLine))
    return pen


def _unit_dir(a: QPoint, b: QPoint, fallback=(0.0, -1.0)) -> tuple[float, float]:
    """从 a 指向 b 的单位方向向量；两点重合时退回默认方向。"""
    import math

    dx, dy = b.x() - a.x(), b.y() - a.y()
    n = math.hypot(dx, dy)
    if n < 1:
        return fallback
    return dx / n, dy / n


def _path_arclengths(points) -> list[float]:
    """累计弧长表：cum[i] = points[0] 沿路径到 points[i] 的长度。"""
    import math

    cum = [0.0]
    for i in range(1, len(points)):
        cum.append(cum[-1] + math.hypot(
            points[i].x() - points[i - 1].x(),
            points[i].y() - points[i - 1].y(),
        ))
    return cum


def _point_at_arclen(points, cum, s: float) -> QPointF:
    """按累计弧长 s 在折线路径上取点（段内线性插值），s 会夹到 [0, 总长]。"""
    import bisect

    total = cum[-1]
    s = max(0.0, min(float(s), total))
    # bisect_right 能在有重复点（cum 值相同）时跳到最后一个可用段
    i = bisect.bisect_right(cum, s) - 1
    i = max(0, min(i, len(points) - 2))
    seg = cum[i + 1] - cum[i]
    if seg <= 1e-9:
        return QPointF(points[i + 1])
    t = (s - cum[i]) / seg
    a, b = points[i], points[i + 1]
    return QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t)


def _pen_tangent(points, cum, at_start: bool, span: float) -> tuple[float, float]:
    """曲线端点处「朝端点外侧」的稳定切线方向（单位向量）。

    不能只用最后两个采样点算方向：鼠标采样很密时相邻两点常常只差 1~2px
    甚至完全重合，算出来的方向会剧烈抖动，或者退化成写死的水平方向，
    看上去就是「箭头方向和曲线走向对不上」。这里沿路径回溯 span 弧长取
    一个参考点，用「参考点 → 端点」的方向，反映端点附近这一小段的走势。
    """
    total = cum[-1]
    if total <= 0:
        return (-1.0, 0.0) if at_start else (1.0, 0.0)
    L = min(span, total * 0.5)
    s = L if at_start else total - L
    ref = _point_at_arclen(points, cum, s)
    tip = points[0] if at_start else points[-1]
    return _unit_dir(ref, tip, (-1.0, 0.0) if at_start else (1.0, 0.0))


def effective_barb(width: int, head: float, barb: float) -> float:
    """实际使用的燕尾深度：不超过箭头长度的 30%。

    极短线段时箭头本身会被收缩，燕尾必须跟着收，否则底边会比箭头还大、
    变成一个歪团。单独抽出来便于自测直接校验这个上限。
    """
    if barb <= 0 or head <= 0:
        return 0.0
    return min(barb, head * 0.30)


def _arrow_head(p: QPainter, tipx: float, tipy: float, ux: float, uy: float,
                color: QColor, width: int, head_override: float | None = None,
                barb: float = 0.0) -> None:
    """在 (tipx,tipy) 处画一个指向 (ux,uy) 方向的实心箭头。

    大小随线宽合理缩放（head≈线宽×3，并设下限），半张角固定约 22.8°，
    且底边不小于线宽，保证粗线时依然尖锐、不露圆头。head_override 用于
    极短线段时按已收缩后的长度绘制，避免箭头盖住整条线。

    barb>0 时底边中心再沿反方向退出 barb 像素，把底边做成向后凸的「燕尾」，
    让两条翼的内侧斜边贴着笔画两侧包过去——画笔曲线与箭头交接处那种白色
    凹缝就是「笔画边缘」与「翼边」相交的夹角，燕尾正好把这块填掉。直线/
    箭头工具不传 barb，保持原来的平底三角。
    """
    head = head_override if head_override is not None else max(12.0, width * 3.0)
    wing = max(head * 0.42, width * 0.62)
    t = QPointF(tipx, tipy)
    bx, by = tipx - ux * head, tipy - uy * head
    lx, ly = bx - uy * wing, by + ux * wing
    rx, ry = bx + uy * wing, by - ux * wing
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(color))
    if barb > 0:
        # 极短线段时箭头本身会被收缩，燕尾也跟着收，避免底边比箭头还长
        barb = effective_barb(width, head, barb)
        # 底边中点向后退出 barb，多边形变成燕尾（仍然是实心的，尖角不变）
        cx, cy = bx - ux * barb, by - uy * barb
        p.drawPolygon(QPolygonF(
            [t, QPointF(lx, ly), QPointF(cx, cy), QPointF(rx, ry)]))
        return
    p.drawPolygon(QPolygonF([t, QPointF(lx, ly), QPointF(rx, ry)]))


def _stroke_seg(p, ax, ay, bx, by, color, width, line_style, cap) -> None:
    lp = QPen(color)
    lp.setWidth(width)
    lp.setJoinStyle(Qt.RoundJoin)
    lp.setCapStyle(cap)
    lp.setStyle(LINE_STYLES.get(line_style, Qt.SolidLine))
    p.setPen(lp)
    p.setBrush(Qt.NoBrush)
    p.drawLine(QPointF(ax, ay), QPointF(bx, by))


def _draw_line_arrows(p, a, b, color, width, line_style, with_start, with_end) -> None:
    """画一条带（可选）两端箭头的直线段。

    线在箭头根部截断并改用平头（FlatCap），让箭头始终尖锐；箭头方向沿线段
    指向两个端点（起点箭头朝外、终点箭头朝外）。两端箭头过长时按比例收缩，
    避免交叉。
    """
    import math

    dx, dy = b.x() - a.x(), b.y() - a.y()
    length = math.hypot(dx, dy)
    ux, uy = 0.0, 0.0
    if length >= 1:
        ux, uy = dx / length, dy / length
    head = max(12.0, width * 3.0)
    max_total = length * 0.8
    total = (head if with_start else 0) + (head if with_end else 0)
    scale = (max_total / total) if (total > max_total and total > 0) else 1.0
    hs = head * scale if with_start else 0.0
    he = head * scale if with_end else 0.0
    ax, ay = a.x() + ux * hs, a.y() + uy * hs
    bx, by = b.x() - ux * he, b.y() - uy * he
    _stroke_seg(p, ax, ay, bx, by, color, width, line_style, Qt.FlatCap)
    if with_end:
        _arrow_head(p, b.x(), b.y(), ux, uy, color, width, head * scale,
                    barb=width * PEN_ARROW_BARB)
    if with_start:
        _arrow_head(p, a.x(), a.y(), -ux, -uy, color, width, head * scale,
                    barb=width * PEN_ARROW_BARB)


# 画笔平滑档位：off 原始折线 / low 轻度 / medium 中等（默认）/ high 强。
# 数字是绘制前对每个采样点做移动平均的半径（0=不平均），越大越平滑。
PEN_SMOOTH_LEVELS = ("off", "low", "medium", "high")
PEN_SMOOTH_LABELS = {
    "off": "关闭（原始线条）", "low": "轻度", "medium": "中等", "high": "强",
}
PEN_SMOOTH_RADIUS = {"off": 0, "low": 0, "medium": 1, "high": 2}
PEN_SMOOTH_DEFAULT = "medium"
_pen_smooth = PEN_SMOOTH_DEFAULT   # 模块级当前档位，由设置菜单在启动时载入

# 画笔端点箭头与笔画的衔接深度（占箭头长度的比例）。
# 笔画末端不是停在箭头底边上，而是再往三角形里探进这个比例：箭头方向取自
# 「平均切线」、笔画末端取自「实际局部走向」，急弯处两者有夹角，正好停在底边
# 上会在夹角一侧露出白色楔形空档；探进去就必然穿过底边，缺口被封住。
PEN_ARROW_BITE = 0.35

# 直线 / 箭头工具箭头底边向后微凸的深度（× 线宽）：让箭头的两条翼内边贴住
# 线的两侧，把「单独拉一个箭头贴着笔画末端」时那一小块白色接缝吃掉。直杆在场
# 时这块凸起被同色线条盖住，看不出形态变化。
# 画笔（pen）不用燕尾：它的接缝由 PEN_ARROW_BITE 探入解决，粗笔画上再加燕尾
# 会在笔画边缘外多出一个台阶，反而更难看。
PEN_ARROW_BARB = 0.5


def get_pen_smooth() -> str:
    """当前画笔平滑档位。"""
    return _pen_smooth


def set_pen_smooth(level: str) -> bool:
    """设置画笔平滑档位；非法值回退到默认并返回 False。"""
    global _pen_smooth
    if level not in PEN_SMOOTH_LEVELS:
        _pen_smooth = PEN_SMOOTH_DEFAULT
        return False
    _pen_smooth = level
    return True


def pen_smooth_min_step() -> int:
    """采集端丢弃重合点的最小曼哈顿距离；关闭档=1（不丢点，保留原始线条）。"""
    return 1 if _pen_smooth == "off" else 2


def _moving_average(points, radius: int) -> list[QPointF]:
    """对采样点做移动平均去抖；首尾点强制保留，曲线端点不内缩。"""
    pts = [QPointF(p) for p in points]
    if radius <= 0 or len(pts) < 3:
        return pts
    out = []
    n = len(pts)
    for i in range(n):
        lo, hi = max(0, i - radius), min(n, i + radius + 1)
        sx = sum(pts[j].x() for j in range(lo, hi))
        sy = sum(pts[j].y() for j in range(lo, hi))
        out.append(QPointF(sx / (hi - lo), sy / (hi - lo)))
    out[0], out[-1] = QPointF(pts[0]), QPointF(pts[-1])
    return out


def _smooth_polyline(anchor_start, mid_points, anchor_end,
                     radius: int | None = None) -> QPainterPath:
    """把采样点连成平滑曲线：先按需移动平均去抖，再用二次贝塞尔连接。

    二次贝塞尔以采样点为控制点、相邻点中点为锚点，曲线经过中点，既削掉小
    尖角又贴合原始轨迹。radius 越大先做的移动平均越强（低档=0 直接贝塞尔，
    中/高档=1/2），首尾锚点始终精确保留，保证截取端点与箭头位置准确。
    radius=None 时按当前全局平滑档位取默认值。
    """
    if radius is None:
        radius = PEN_SMOOTH_RADIUS.get(_pen_smooth, PEN_SMOOTH_RADIUS[PEN_SMOOTH_DEFAULT])
    path = QPainterPath(QPointF(anchor_start))
    if radius > 0 and len(mid_points) >= 3:
        mid_points = _moving_average(
            [QPointF(anchor_start)] + [QPointF(p) for p in mid_points] + [QPointF(anchor_end)],
            radius,
        )[1:-1]
    pts = ([QPointF(anchor_start)] + [QPointF(pt) for pt in mid_points]
           + [QPointF(anchor_end)])
    if len(pts) <= 2:
        path.lineTo(QPointF(anchor_end))
        return path
    for i in range(1, len(pts) - 1):
        ctrl = pts[i]
        nxt = pts[i + 1]
        path.quadTo(ctrl, QPointF(
            (ctrl.x() + nxt.x()) * 0.5, (ctrl.y() + nxt.y()) * 0.5))
    path.lineTo(QPointF(anchor_end))
    return path


def _draw_pen_arrows(p, points, color, width, line_style, with_start, with_end) -> None:
    """画画笔路径，并在两端（可选）加箭头。

    箭头方向取端点附近一小段弧长的「稳定切线」，不用最后两个采样点：鼠标
    采样很密时那一段可能只有 1~2px 甚至重合，方向会乱转，看起来与曲线
    走向不一致。线也沿同一方向截断到箭头根部并改用平头，保证粗线时箭头
    依然尖锐、且线不会在箭头根部突然拐一下。无箭头时保持圆头自由笔触。
    """
    n = len(points)
    if n == 1:
        p.setPen(QPen(color))
        p.setBrush(Qt.NoBrush)
        p.drawPoint(QPointF(points[0]))
        return
    if n < 2:
        return

    cum = _path_arclengths(points)
    total = cum[-1]
    if total < 1:
        # 采样点几乎重合，没形成线：只画点，别画出乱指的箭头
        p.setPen(QPen(color))
        p.setBrush(Qt.NoBrush)
        p.drawPoint(QPointF(points[0]))
        return

    head = max(12.0, width * 3.0)
    # 两端箭头加起来不超过路径的 80%，极短曲线时按比例收缩
    max_total = total * 0.8
    raw = (head if with_start else 0.0) + (head if with_end else 0.0)
    scale = (max_total / raw) if (raw > max_total and raw > 0) else 1.0
    hs = head * scale if with_start else 0.0
    he = head * scale if with_end else 0.0

    # 回溯约一个箭头长度（路径很短时最多取一半），得到端点处的稳定切线
    span = min(max(head, 12.0), total * 0.5)
    us = _pen_tangent(points, cum, True, span) if with_start else None
    ue = _pen_tangent(points, cum, False, span) if with_end else None

    # 截断端点：从端点沿「朝外方向」回退，越过箭头底边再往三角形里探进
    # PEN_ARROW_BITE（占箭头长度的比例）。
    #
    # 为什么不能正好停在底边中心：箭头方向是「回溯一段弧长的平均切线」，
    # 笔画末端的走向是「路径的实际局部走向」，急弯处两者能差二三十度。于是
    # 笔画的平头切口与三角底边像两把刀斜着交叉，夹角一侧必然露出一块白色
    # 楔形空档——这就是「箭头和曲线衔接处断开」的成因。
    # 让笔画末端探到三角形内部，笔画就必然穿过底边，缺口被封住；多出来的
    # 一小段落在实心箭头里，看不见（探入深度按线宽与三角半宽核算过，不侧漏）。
    keep = max(0.0, min(1.0, 1.0 - PEN_ARROW_BITE))
    s0 = (QPointF(points[0].x() - us[0] * hs * keep,
                  points[0].y() - us[1] * hs * keep)
          if with_start else QPointF(points[0]))
    e0 = (QPointF(points[-1].x() - ue[0] * he * keep,
                  points[-1].y() - ue[1] * he * keep)
          if with_end else QPointF(points[-1]))

    lp = QPen(color)
    lp.setWidth(width)
    lp.setJoinStyle(Qt.RoundJoin)
    lp.setStyle(LINE_STYLES.get(line_style, Qt.SolidLine))
    # 有箭头时用圆头：末端藏在实心箭头内部，圆头即使因夹角略微侧偏也不会
    # 从三角形侧边戳出尖角；无箭头仍是圆头自由笔触。
    lp.setCapStyle(Qt.RoundCap)
    # 只保留落在两个截断点之间的原始采样点；被裁掉的尾部不再画，
    # 避免「最后一段很短、却要从它硬连到截断点」造成方向突然折一下
    lo = hs if with_start else 0.0
    hi = (total - he) if with_end else total
    mid = [points[i] for i in range(1, n - 1) if lo < cum[i] < hi]
    if _pen_smooth == "off":
        # 关闭档：原始折线，不去抖也不平滑（保留旧版行为供对比）
        # 起点用 s0 而不是 points[0]：起点有箭头时笔画不能从箭尖开始，
        # 否则圆头会从箭头尖端探出去，同样接不上。
        path = QPainterPath(QPointF(s0))
        for pt in mid:
            path.lineTo(QPointF(pt))
        path.lineTo(e0)
    else:
        # 中点平滑 + 按档位移动平均，消除手抖带来的小锯齿
        path = _smooth_polyline(s0, mid, e0)
    p.setPen(lp)
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)

    if with_end:
        _arrow_head(p, points[-1].x(), points[-1].y(), ue[0], ue[1],
                    color, width, head * scale)
    if with_start:
        _arrow_head(p, points[0].x(), points[0].y(), us[0], us[1],
                    color, width, head * scale)


def draw_shape(p: QPainter, s: Shape, base_image: QImage, dpr: float) -> None:
    """
    在已设置好坐标变换的 painter 上绘制一条标注。

    矩形 / 椭圆 / 文字若带 angle，会先叠一层「绕自身中心旋转」的变换；
    数据本身仍是未旋转的局部几何，导出与交互因此可以共用同一份坐标。
    base_image 为物理像素的原图，供马赛克取样；dpr 用于逻辑↔物理换算。
    """
    tf = shape_rotation_transform(s)
    if tf.isIdentity():
        _draw_shape_raw(p, s, base_image, dpr)
        return
    p.save()
    p.setTransform(tf, True)
    # Qt6 的 drawText(QPoint, str) 在带旋转的 world transform 下会把基线
    # 额外平移（实测约 2×ascent），导致旋转文字偏离 shape_text_box() 的
    # 中心；转成字形路径后填充可严格按变换映射。矩形 / 椭圆不受影响。
    _draw_shape_raw(p, s, base_image, dpr, rotated_text=True)
    p.restore()


def _draw_shape_raw(p: QPainter, s: Shape, base_image: QImage, dpr: float,
                    rotated_text: bool = False) -> None:
    """在局部（未旋转）坐标系里绘制一条标注。

    rotated_text=True 时文字改用 QPainterPath 绘制，用于旋转变换下的
    精确对位；未旋转时仍走 drawText()，保持原有字形与基线一致。
    """
    pen = _make_pen(s)

    if s.kind in ("rect", "ellipse"):
        if not s.rect:
            return
        bpen = QPen(s.color)
        bpen.setWidth(s.width)
        bpen.setJoinStyle(Qt.RoundJoin)
        bpen.setStyle(LINE_STYLES.get(s.line_style, Qt.SolidLine))
        p.setPen(bpen)
        if s.fill_color is not None and s.fill_color.alpha() > 0:
            p.setBrush(QBrush(s.fill_color))
        else:
            p.setBrush(Qt.NoBrush)
        if s.kind == "rect":
            p.drawRect(s.rect)
        else:
            p.drawEllipse(s.rect)

    elif s.kind == "arrow":
        if not s.start or not s.end:
            return
        # 箭头工具：固定终点带箭头，方向从起点指向终点
        _draw_line_arrows(p, s.start, s.end, s.color, s.width, s.line_style, False, True)

    elif s.kind == "line":
        if not s.start or not s.end:
            return
        # 直线工具：两端箭头可在样式面板里分别开关
        _draw_line_arrows(
            p, s.start, s.end, s.color, s.width, s.line_style,
            bool(getattr(s, "pen_arrow_start", False)),
            bool(getattr(s, "pen_arrow_end", False)),
        )

    elif s.kind == "pen":
        if not s.points:
            return
        _draw_pen_arrows(
            p, s.points, s.color, s.width, s.line_style,
            bool(getattr(s, "pen_arrow_start", False)),
            bool(getattr(s, "pen_arrow_end", False)),
        )

    elif s.kind == "polygon":
        # 布尔运算结果自带 path（含可能的孔洞）；普通多边形仍按顶点构造
        sp = getattr(s, "path", None)
        if sp is not None and not sp.isEmpty():
            path = sp
        else:
            if len(s.points) < 2:
                return
            path = polygon_path(s)
        bpen = QPen(s.color)
        bpen.setWidth(s.width)
        bpen.setJoinStyle(Qt.RoundJoin)
        bpen.setStyle(LINE_STYLES.get(s.line_style, Qt.SolidLine))
        p.setPen(bpen)
        if s.fill_color is not None and s.fill_color.alpha() > 0:
            p.setBrush(QBrush(s.fill_color))
        else:
            p.setBrush(Qt.NoBrush)
        p.drawPath(path)

    elif s.kind == "mosaic":
        if not s.rect or s.rect.width() < 2 or s.rect.height() < 2:
            return
        phys = QRect(
            int(round(s.rect.x() * dpr)),
            int(round(s.rect.y() * dpr)),
            max(1, int(round(s.rect.width() * dpr))),
            max(1, int(round(s.rect.height() * dpr))),
        )
        phys = phys.intersected(QRect(0, 0, base_image.width(), base_image.height()))
        if phys.isEmpty():
            return
        # 像素化结果按矩形缓存：原图在一次截图会话内不变，只有拖动改变矩形时
        # 才需要重算，避免每帧都对整块做两次缩放。
        key = (phys.x(), phys.y(), phys.width(), phys.height())
        cached = getattr(s, "_mosaic_cache", None)
        if cached is None or cached[0] != key:
            cached = (key, _pixelated(base_image.copy(phys)))
            s._mosaic_cache = cached
        p.drawImage(QRectF(s.rect), cached[1])

    elif s.kind == "text":
        if not s.pos or not s.text:
            return
        font = QFont()
        font.setPixelSize(s.font_size)
        font.setBold(s.bold)
        p.setFont(font)
        # 背景框用 shape_text_box() 计算，和旋转中心 / 命中框 / 旋转柄共用
        # 同一份几何；不能在这里用 p.fontMetrics()，带旋转变换时它会与
        # 局部坐标下的包围盒不一致。
        box = shape_text_box(s)
        want_bg = s.bg_color is not None and s.bg_color.alpha() > 0
        bc = getattr(s, "bg_border_color", None)
        want_border = (
            bool(getattr(s, "bg_border", False))
            and isinstance(bc, QColor) and bc.alpha() > 0
        )
        if not box.isNull() and (want_bg or want_border):
            if want_bg:
                p.setPen(Qt.NoPen)
                p.setBrush(QBrush(s.bg_color))
                p.drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)
            if want_border:
                bpen = QPen(bc)
                bpen.setWidth(max(1, int(getattr(s, "bg_border_width", 2))))
                bpen.setJoinStyle(Qt.RoundJoin)
                bpen.setStyle(LINE_STYLES.get(
                    getattr(s, "bg_border_style", "solid"), Qt.SolidLine))
                p.setPen(bpen)
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)
        if rotated_text:
            path = QPainterPath()
            path.addText(QPointF(s.pos), font, s.text)
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(pen.color()))
            p.drawPath(path)
        else:
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawText(s.pos, s.text)


# ---------------------------------------------------------------------------
# 预设颜色
# ---------------------------------------------------------------------------
PRESET_COLORS = [
    "#ff3b30", "#ff9500", "#ffcc00", "#34c759", "#00c7be",
    "#0a84ff", "#5856d6", "#af52de", "#ff2d55", "#ffffff",
    "#8e8e93", "#000000",
]


def _text_edit_color(c: QColor) -> str:
    """文字输入框的前景色：透明线条不能让正在输入的字也看不见。"""
    return c.name(QColor.HexRgb) if isinstance(c, QColor) and c.alpha() > 0 else "#ffffff"


# QLineEdit 在 SE_LineEditContents 内容区内还会再留 2px 水平边距（Qt 内部
# horizontalMargin，不计入 textMargins()）。像素自测 X2 会锁死这个常量。
LINE_EDIT_INNER_MARGIN = 2


def text_edit_baseline_offset(e: QLineEdit) -> QPoint:
    """QLineEdit 左上角 → 框内文字基线（也就是 Shape.pos）的偏移。

    Shape.pos 是 QPainter.drawText(QPoint, ...) 的基线起点，字形画在它上方；
    QLineEdit 却由 QStyle 在 SE_LineEditContents 区域里按字体行高垂直居中，
    字形画在输入框左上角下方。过去 _commit_text() 直接把 e.pos() 当作
    Shape.pos，提交后文字就会整体上跳约一个 ascent，看起来「位置跑了」。

    这里用同一套样式几何反算基线，让输入时看到的字与提交后绘制的字重合；
    两个编辑器共用，保证缩放视图下也按屏幕字号换算。返回值是屏幕/控件像素。
    """
    fm = QFontMetrics(e.font())
    opt = QStyleOptionFrame()
    e.initStyleOption(opt)
    cr = e.style().subElementRect(QStyle.SE_LineEditContents, opt, e)
    dx = cr.left() + LINE_EDIT_INNER_MARGIN
    dy = cr.top() + (cr.height() - fm.height()) / 2 + fm.ascent()
    return QPoint(int(dx), int(round(dy)))

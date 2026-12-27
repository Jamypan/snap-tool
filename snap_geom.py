# -*- coding: utf-8 -*-
"""snap_geom.py —— 标注外观常量、几何与旋转辅助函数。

从 snapeditor.py 拆出的纯函数层：不依赖控件类，Overlay 与窗口编辑器共用。"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QCursor,
    QFont,
    QFontMetrics,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)

if TYPE_CHECKING:
    from snap_shapes import Shape

__all__ = [
    'DIM_ALPHA', 'BORDER_COLOR', 'BORDER_SOFT', 'HANDLE_SIZE',
    'HANDLE_HIT', 'MIN_SELECT', 'ARROW_HANDLE_R', 'ARROW_HANDLE_HIT',
    'ARROW_MIN_LEN', 'DEFAULT_PEN', 'PEN_WIDTH', 'FONT_SIZE',
    'REPAINT_INTERVAL_MS', 'SHAPE_HANDLE_R', 'SHAPE_HANDLE_HIT', 'SHAPE_MIN_SIZE',
    'SHAPE_CORNERS', 'ROTATABLE_KINDS', 'ROTATE_HANDLE_DIST', 'ROTATE_HANDLE_R',
    'ROTATE_HANDLE_HIT', 'TEXT_BG_RADIUS', '_ROTATE_CURSOR', 'rotate_cursor',
    'ROTATE_SNAP_STEP', 'shape_corner_points', 'shape_hit_corner', 'shape_resize_rect',
    'shape_corner_cursor', 'paint_shape_corner_handles', 'normalize_angle', 'shape_angle',
    'shape_text_box', 'shape_rotate_rect', 'shape_rotate_center', 'rotation_transform_about',
    'rotate_point_about', 'unrotate_point_about', 'shape_rotation_transform', 'shape_rotate_point',
    'shape_unrotate_point', 'shape_rotated_bbox', 'shape_rotated_corners', 'shape_hit_rotated_corner',
    'shape_rotate_handle_point', 'shape_hit_rotate_handle', 'rotate_angle_from_drag', 'paint_shape_rotate_handle',
]


# ---------------------------------------------------------------------------
# 外观常量
# ---------------------------------------------------------------------------
DIM_ALPHA = 132              # 选区外遮罩不透明度（近似 rgba(22,24,28,.52)）
BORDER_COLOR = QColor("#f97316")      # 选区描边：暖橙
BORDER_SOFT = QColor("#ffb27a")       # 选区外圈浅橙（设计稿 .sel 1.5px）
HANDLE_SIZE = 9
HANDLE_HIT = 8
MIN_SELECT = 6               # 小于这个尺寸视为误触
ARROW_HANDLE_R = 6           # 箭头两端控制柄的绘制半径
ARROW_HANDLE_HIT = 11        # 端点命中半径（略大于绘制半径，方便点中）
ARROW_MIN_LEN = 6            # 拉伸端点时允许的最小箭头长度
DEFAULT_PEN = QColor(255, 59, 48)
PEN_WIDTH = 3
FONT_SIZE = 18
# 连续拖动时的重绘节流（毫秒）。高刷鼠标每秒可产生数百个 move 事件，
# 每次都排队重绘会让 paint 事件积压、画面追不上鼠标；节流后不积压，
# 末尾用单次定时器补画最终状态，保证松手时画面是准确的。
REPAINT_INTERVAL_MS = 10.0

# 选中矩形 / 椭圆后的四角控制柄（Overlay 与窗口编辑器共用）
SHAPE_HANDLE_R = 5           # 绘制半径（屏幕像素，不随画布放缩变化）
SHAPE_HANDLE_HIT = 11        # 命中半径（屏幕像素；Canvas 会按 view_scale 反算）
SHAPE_MIN_SIZE = 8           # 拖角缩放时允许的最小宽 / 高
SHAPE_CORNERS = ("nw", "ne", "se", "sw")

# 可旋转的标注（矩形 / 椭圆 / 文字）；线条类本身靠端点改变方向，马赛克是像素块
ROTATABLE_KINDS = ("rect", "ellipse", "text")
ROTATE_HANDLE_DIST = 26      # 旋转柄离顶边的距离（图像/逻辑坐标）
ROTATE_HANDLE_R = 6          # 旋转柄绘制半径（屏幕像素）
ROTATE_HANDLE_HIT = 12       # 旋转柄命中半径（屏幕像素）
TEXT_BG_RADIUS = 14          # 文字标注背景 / 边框的圆角半径（v41 再加大）

_ROTATE_CURSOR = None


def rotate_cursor() -> QCursor:
    """旋转柄悬停用的环形箭头光标：一眼看出这里可以转。"""
    global _ROTATE_CURSOR
    if _ROTATE_CURSOR is None:
        pm = QPixmap(32, 32)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        pen = QPen(QColor("#1c1c1e"), 2.0)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(6, 6, 20, 20), -70 * 16, 300 * 16)
        # 弧末端的箭头（约 230°，切线朝右上）
        a = math.radians(230)
        ex, ey = 16 + 10 * math.cos(a), 16 + 10 * math.sin(a)
        t = math.radians(230 + 90)
        tx, ty = math.cos(t), math.sin(t)
        nx, ny = -ty, tx
        p.setBrush(QBrush(QColor("#1c1c1e")))
        p.setPen(Qt.NoPen)
        p.drawPolygon(QPolygonF([
            QPointF(ex + tx * 6, ey + ty * 6),
            QPointF(ex - tx * 2 + nx * 4, ey - ty * 2 + ny * 4),
            QPointF(ex - tx * 2 - nx * 4, ey - ty * 2 - ny * 4),
        ]))
        p.end()
        _ROTATE_CURSOR = QCursor(pm, 16, 16)
    return _ROTATE_CURSOR

ROTATE_SNAP_STEP = 15        # 按住 Shift 拖动时吸附的角度步长


def shape_corner_points(r: QRect) -> list[tuple[str, QPoint]]:
    """矩形四个角的 (角名, 坐标)：nw → ne → se → sw。"""
    return [
        ("nw", QPoint(r.left(), r.top())),
        ("ne", QPoint(r.right(), r.top())),
        ("se", QPoint(r.right(), r.bottom())),
        ("sw", QPoint(r.left(), r.bottom())),
    ]


def shape_hit_corner(r: QRect, pos: QPoint, hit: int = SHAPE_HANDLE_HIT) -> str:
    """命中四个角之一返回角名，否则返回空串。距离以传入坐标系为准。"""
    if not r or r.isNull():
        return ""
    best, best_d2 = "", hit * hit
    for name, pt in shape_corner_points(r):
        d = pos - pt
        d2 = d.x() * d.x() + d.y() * d.y()
        if d2 <= best_d2:
            best, best_d2 = name, d2
    return best


def shape_resize_rect(base: QRect, corner: str, pos: QPoint,
                      min_size: int = SHAPE_MIN_SIZE) -> QRect:
    """拖动 corner 角缩放矩形：对角固定、该角跟随 pos。

    允许拖过对角（自动 normalized，等于水平 / 垂直翻转）；宽高不小于
    min_size，避免图形被拖成一条线后无法再选中。base 始终是拖动开始时的
    快照，所以连续移动不会累积误差。
    """
    if corner not in SHAPE_CORNERS:
        return QRect(base)
    anchor = {
        "nw": QPoint(base.right(), base.bottom()),
        "ne": QPoint(base.left(), base.bottom()),
        "se": QPoint(base.left(), base.top()),
        "sw": QPoint(base.right(), base.top()),
    }[corner]
    x, y = pos.x(), pos.y()
    if abs(x - anchor.x()) < min_size:
        x = anchor.x() + (min_size if x >= anchor.x() else -min_size)
    if abs(y - anchor.y()) < min_size:
        y = anchor.y() + (min_size if y >= anchor.y() else -min_size)
    # 显式取 min/max，不用 QRect.normalized()：后者对负宽高会整体偏 1px，
    # 拖过对角翻转时固定角会悄悄移动。
    return QRect(
        QPoint(min(anchor.x(), x), min(anchor.y(), y)),
        QPoint(max(anchor.x(), x), max(anchor.y(), y)),
    )


def shape_corner_cursor(corner: str):
    """四角对应的斜向缩放光标；无效角返回 None。"""
    return {
        "nw": Qt.SizeFDiagCursor,
        "se": Qt.SizeFDiagCursor,
        "ne": Qt.SizeBDiagCursor,
        "sw": Qt.SizeBDiagCursor,
    }.get(corner)


def paint_shape_corner_handles(p: QPainter, pts: list[QPoint],
                               radius: int = SHAPE_HANDLE_R) -> None:
    """在画布（屏幕）坐标处画四角控制柄：白描边 + 蓝底圆点。"""
    if not pts:
        return
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    p.setPen(QPen(QColor(255, 255, 255), 2))
    p.setBrush(QBrush(BORDER_COLOR))
    for pt in pts:
        p.drawEllipse(QRectF(pt.x() - radius, pt.y() - radius,
                             2 * radius, 2 * radius))
    p.restore()


# ---------------------------------------------------------------------------
# 形状旋转（矩形 / 椭圆 / 文字共用，Overlay 与窗口编辑器复用）
#
# 约定：形状自身的数据始终是「未旋转的局部几何」（rect / pos），angle 只影响
# 绘制与交互时的坐标变换。于是导出、拖动、四角缩放、整图变换都能在同一套
# 数据上工作，不需要把角度烘焙进坐标。
# ---------------------------------------------------------------------------
def normalize_angle(angle: float) -> float:
    """把角度收敛到 (-180, 180]，避免连续旋转后数值无限增长。"""
    a = (float(angle) + 180.0) % 360.0 - 180.0
    if a <= -180.0:            # 把 -180 显示成更自然的 180
        a += 360.0
    return 0.0 if abs(a) < 1e-6 else round(a, 3)


def shape_angle(s: Shape) -> float:
    """可旋转标注的角度；其它标注恒为 0。"""
    if s is None or s.kind not in ROTATABLE_KINDS:
        return 0.0
    return float(getattr(s, "angle", 0.0) or 0.0)


def shape_text_box(s: Shape) -> QRect:
    """文字标注的局部包围盒（与 draw_shape 的字体设置一致）。

    没有 QGuiApplication 时（例如纯数据自检 / 后台脚本）字体度量不可用，
    退回按字号估算，保证纯函数不依赖 GUI 实例也能安全调用。
    """
    if s is None or s.kind != "text" or s.pos is None:
        return QRect()
    from PySide6.QtGui import QGuiApplication

    if QGuiApplication.instance() is None:
        fs = max(1, int(s.font_size))
        tw = max(40, int(len(s.text or "") * fs * 0.62)) + 8
        th = int(fs * 1.4) + 4
        top = s.pos.y() - int(fs * 0.8) - 2
        return QRect(s.pos.x() - 4, int(top), int(tw), int(th))
    f = QFont()
    f.setPixelSize(s.font_size)
    f.setBold(s.bold)
    fm = QFontMetrics(f)
    tw = max(40, fm.horizontalAdvance(s.text or "")) + 8
    th = fm.height() + 4
    top = s.pos.y() - fm.ascent() - 2
    return QRect(s.pos.x() - 4, int(top), int(tw), int(th))


def shape_rotate_rect(s: Shape) -> QRect:
    """旋转变换所围绕的局部外接矩形；不可旋转时返回空矩形。"""
    if s is None or s.kind not in ROTATABLE_KINDS:
        return QRect()
    if s.kind == "text":
        return shape_text_box(s)
    return s.rect.normalized() if s.rect else QRect()


def shape_rotate_center(s: Shape) -> QPointF:
    """旋转中心（局部几何的中心，旋转不改变它）。"""
    r = shape_rotate_rect(s)
    return QRectF(r).center() if not r.isNull() else QPointF()


def rotation_transform_about(center: QPointF, angle: float) -> QTransform:
    """绕指定中心的旋转变换（角度为 0 时是单位变换）。"""
    tf = QTransform()
    if abs(float(angle)) < 1e-6:
        return tf
    tf.translate(center.x(), center.y())
    tf.rotate(angle)
    tf.translate(-center.x(), -center.y())
    return tf


def rotate_point_about(pt: QPointF | QPoint, center: QPointF,
                       angle: float) -> QPointF:
    return rotation_transform_about(center, angle).map(QPointF(pt))


def unrotate_point_about(pt: QPointF | QPoint, center: QPointF,
                         angle: float) -> QPointF:
    tf = rotation_transform_about(center, angle)
    if tf.isIdentity():
        return QPointF(pt)
    inv, ok = tf.inverted()
    return inv.map(QPointF(pt)) if ok else QPointF(pt)


def shape_rotation_transform(s: Shape) -> QTransform:
    """把「局部坐标」映射到「旋转后坐标」的变换。

    不可旋转 / 角度为 0 时返回单位变换；Qt 的正角度是顺时针（y 轴向下），
    与鼠标 atan2 的方向一致。
    """
    return rotation_transform_about(shape_rotate_center(s), shape_angle(s))


def shape_rotate_point(s: Shape, pt: QPointF | QPoint) -> QPoint:
    """局部点 → 旋转后的点。"""
    return rotate_point_about(pt, shape_rotate_center(s), shape_angle(s)).toPoint()


def shape_unrotate_point(s: Shape, pt: QPointF | QPoint) -> QPointF:
    """旋转后的点 → 局部点（命中检测、拖角缩放时用）。"""
    return unrotate_point_about(pt, shape_rotate_center(s), shape_angle(s))


def shape_rotated_bbox(s: Shape) -> QRect:
    """旋转后四角的外接矩形（选中高亮框用）。"""
    pts = shape_rotated_corners(s)
    if not pts:
        return QRect()
    r = QRect(pts[0], pts[0])
    for p in pts:
        r = r.united(QRect(p, p))
    return r


def shape_rotated_corners(s: Shape) -> list[QPoint]:
    """局部外接矩形四角旋转后的位置（绘制 / 命中四角柄）。"""
    r = shape_rotate_rect(s)
    if r.isNull():
        return []
    return [shape_rotate_point(s, pt) for _, pt in shape_corner_points(r)]


def shape_hit_rotated_corner(s: Shape, pos: QPoint, hit: int = SHAPE_HANDLE_HIT) -> str:
    """命中旋转后的四角之一；返回角名，未命中返回空串。"""
    if s is None or s.kind not in ("rect", "ellipse"):
        return ""
    best, best_d2 = "", float(hit) * float(hit)
    for name, pt in zip(SHAPE_CORNERS, shape_rotated_corners(s)):
        d = QPointF(pos) - QPointF(pt)
        d2 = d.x() * d.x() + d.y() * d.y()
        if d2 <= best_d2:
            best, best_d2 = name, d2
    return best


def shape_rotate_handle_point(s: Shape, dist: int = ROTATE_HANDLE_DIST) -> QPoint:
    """旋转柄位置：局部顶边中点上方 dist，再随形状一起旋转。"""
    r = shape_rotate_rect(s)
    if r.isNull():
        return QPoint()
    local = QPointF(QRectF(r).center().x(), r.top() - dist)
    return shape_rotation_transform(s).map(local).toPoint()


def shape_hit_rotate_handle(s: Shape, pos: QPoint,
                            hit: int = ROTATE_HANDLE_HIT) -> bool:
    if s is None or s.kind not in ROTATABLE_KINDS:
        return False
    h = shape_rotate_handle_point(s)
    d = QPointF(pos) - QPointF(h)
    return d.x() * d.x() + d.y() * d.y() <= float(hit) * float(hit)


def rotate_angle_from_drag(base_angle: float, center: QPointF,
                           start: QPoint, cur: QPoint,
                           snap: bool = False) -> float:
    """按鼠标绕中心的转角差计算新角度；snap=True 时吸附到 15° 整数倍。"""
    a0 = math.degrees(math.atan2(start.y() - center.y(), start.x() - center.x()))
    a1 = math.degrees(math.atan2(cur.y() - center.y(), cur.x() - center.x()))
    delta = a1 - a0
    if delta > 180.0:
        delta -= 360.0
    elif delta < -180.0:
        delta += 360.0
    angle = float(base_angle) + delta
    if snap:
        angle = round(angle / ROTATE_SNAP_STEP) * ROTATE_SNAP_STEP
    return normalize_angle(angle)


def paint_shape_rotate_handle(p: QPainter, s: Shape,
                              dist: int = ROTATE_HANDLE_DIST,
                              map_point=None) -> None:
    """画旋转柄：从顶边中点伸出一条虚线，末端是白边蓝底的圆点。

    map_point 可传入「图像坐标 → 屏幕坐标」的换算函数（窗口编辑器放缩时用），
    这样圆点半径始终是固定屏幕像素，不会被画布缩放放大。
    """
    if s is None or s.kind not in ROTATABLE_KINDS:
        return
    r = shape_rotate_rect(s)
    if r.isNull():
        return
    top = shape_rotate_point(s, QPointF(QRectF(r).center().x(), r.top()))
    h = shape_rotate_handle_point(s, dist)
    if map_point is not None:
        top, h = map_point(top), map_point(h)
    rad = ROTATE_HANDLE_R
    p.save()
    p.setRenderHint(QPainter.Antialiasing, True)
    ln = QPen(QColor(255, 255, 255, 210), 1)
    ln.setStyle(Qt.DashLine)
    p.setPen(ln)
    p.drawLine(QPointF(top), QPointF(h))
    p.setPen(QPen(QColor(255, 255, 255), 2))
    p.setBrush(QBrush(BORDER_COLOR))
    p.drawEllipse(QRectF(h.x() - rad, h.y() - rad, 2 * rad, 2 * rad))
    p.restore()

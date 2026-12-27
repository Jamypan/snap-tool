# -*- coding: utf-8 -*-
"""snap_icons.py —— 工具栏矢量图标（程序绘制，不依赖图片资源）。

从 snapeditor.py 拆出；snapeditor 会重新导出这里的全部名字。"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QIcon,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

__all__ = [
    '_ICON_SIZE', '_ICON_INK', '_icon_pen', '_arrow_at',
    '_ROT_ARROW_SIZE', '_ROT_ARROW_WING', '_arc_arrow', '_draw_mirror_icon',
    '_draw_pro_dot', '_draw_drop_caret', '_draw_icon', '_ICONS',
    '_icon_pixmap', 'toolbar_icon',
]


# ---------------------------------------------------------------------------
# 工具栏图标（矢量绘制，避免依赖外部图片资源）
# ---------------------------------------------------------------------------
_ICON_SIZE = 26


_ICON_INK = QColor(245, 247, 250)


def _icon_pen(lw: int = 2) -> QPen:
    pen = QPen(QColor(_ICON_INK))
    pen.setWidth(lw)
    pen.setJoinStyle(Qt.RoundJoin)
    pen.setCapStyle(Qt.RoundCap)
    return pen


def _arrow_at(p: QPainter, x: float, y: float, tx: float, ty: float,
              size: float = 6.0, wing_ratio: float = 0.62) -> None:
    """在 (x,y) 处画一个指向 (tx,ty) 方向（不必归一化）的实心小箭头。

    wing_ratio = 半宽/长度，即半张角的正切值：越小箭头越尖。
    默认 0.62（半张角约 32°）用于普通图标；旋转图标用更小的值。
    """
    import math

    n = math.hypot(tx, ty) or 1.0
    tx, ty = tx / n, ty / n
    nx, ny = -ty, tx
    bx, by = x - tx * size, y - ty * size
    w = size * wing_ratio
    p.setPen(Qt.NoPen)
    # v41：箭头头部改用当前描边色，不再写死近白色——浅色 Dock 上旧版
    # 箭头头部几乎看不见，与「直线」图标糊在一起。镜像图标另用自己的
    # 淡白三角表达「原件/镜像」，不受此处影响。
    p.setBrush(QBrush(QColor(_ICON_INK)))
    p.drawPolygon(
        QPolygonF(
            [
                QPointF(x, y),
                QPointF(bx - nx * w, by - ny * w),
                QPointF(bx + nx * w, by + ny * w),
            ]
        )
    )


# 旋转图标的箭头：长而窄（半张角 atan(0.34)≈19°，旧版约 32°）
_ROT_ARROW_SIZE = 7.0
_ROT_ARROW_WING = 0.34


def _arc_arrow(p: QPainter, cx: float, cy: float, r: float,
               start_deg: float, sweep_deg: float) -> None:
    """画一段圆弧（带末端尖箭头），sweep_deg>0 顺时针、<0 逆时针（屏幕坐标）。

    圆弧末端沿弧长回退到箭头根部并改用「平头」收尾：旧版用圆头时，
    末端那个 1px 半圆会比箭头尖还突出，把尖盖成圆的。箭头本身是长窄
    三角形，底边半宽仍大于线宽，所以粗线下尖端也不会被糊掉。
    """
    import math

    sign = 1.0 if sweep_deg > 0 else -1.0
    a = math.radians(start_deg + sweep_deg)
    ex, ey = cx + r * math.cos(a), cy + r * math.sin(a)
    tx, ty = -math.sin(a) * sign, math.cos(a) * sign

    # 回退约半个箭头长的弧，让平头端面落在三角形内部（而非露在尖端外）
    back_deg = math.degrees((_ROT_ARROW_SIZE * 0.5) / r) if r > 0 else 0.0
    eff_sweep = sweep_deg - sign * back_deg
    pen = QPen(p.pen())
    pen.setCapStyle(Qt.FlatCap)
    p.setPen(pen)
    p.drawArc(int(cx - r), int(cy - r), int(2 * r), int(2 * r),
              int(start_deg * 16), int(eff_sweep * 16))

    # 尖端略前伸，保证它是整枚图标最靠前的像素，不被任何线头盖住
    tipx, tipy = ex + tx * 0.6, ey + ty * 0.6
    _arrow_at(p, tipx, tipy, tx, ty,
              size=_ROT_ARROW_SIZE, wing_ratio=_ROT_ARROW_WING)


def _draw_mirror_icon(p: QPainter) -> None:
    """画「左右镜像」基准图标：竖直虚线镜像轴 + 两侧互为镜像的实心三角。

    左三角＝原图，右三角略淡＝翻过去的镜像；三角尖朝外侧、底边贴近
    轴但留 2px 缝，避免和轴线糊成一片。上下镜像直接把这张图旋转 90°，
    两者天然严格成对。

    v45：三角颜色跟随当前图标墨色（_ICON_INK），不再写死近白——
    写死的话在金色 PRO 底、奶油白底上都几乎看不见，只剩一条虚线。
    """
    p.setPen(_icon_pen(1.5))
    p.setBrush(Qt.NoBrush)
    for a, b in ((3.0, 8.0), (11.0, 15.0), (18.0, 23.0)):
        p.drawLine(QPointF(13, a), QPointF(13, b))
    p.setPen(Qt.NoPen)
    ink = QColor(_ICON_INK)
    for tip, base, alpha in ((4.0, 11.0, 255), (22.0, 15.0, 170)):
        p.setBrush(QBrush(QColor(ink.red(), ink.green(), ink.blue(), alpha)))
        p.drawPolygon(
            QPolygonF(
                [
                    QPointF(tip, 13),
                    QPointF(base, 8),
                    QPointF(base, 18),
                ]
            )
        )


def _draw_pro_dot(p: QPainter) -> None:
    """VA54：高级功能图标右下角的小圆点（金色底上的深橙点）。"""
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor("#8a5a10")))
    p.drawEllipse(QRectF(19.5, 19.5, 5.5, 5.5))
    p.restore()


def _draw_drop_caret(p: QPainter) -> None:
    """图标右下角的下拉小三角：提示按钮点开会弹出菜单。"""
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor(_ICON_INK)))
    p.drawPolygon(QPolygonF([
        QPointF(18, 20), QPointF(24, 20), QPointF(21, 23.5),
    ]))
    p.restore()


def _draw_icon(name: str, p: QPainter) -> None:
    p.setBrush(Qt.NoBrush)
    p.setPen(_icon_pen(2))
    S = _ICON_SIZE
    # ---- 绘图工具 ----
    if name == "select":
        # 鼠标指针：选中/移动态
        path = QPainterPath(QPointF(6, 2.5))
        path.lineTo(6, 19)
        path.lineTo(10.4, 14.8)
        path.lineTo(13.4, 21.2)
        path.lineTo(16.2, 19.9)
        path.lineTo(13.2, 13.6)
        path.lineTo(18.8, 13.6)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "rect":
        p.drawRect(4, 4, S - 8, S - 8)
    elif name == "ellipse":
        p.drawEllipse(QRectF(4, 4, S - 8, S - 8))
    elif name == "polygon":
        # VA54：五边形轮廓（基础绘制工具）
        p.drawPolygon(QPolygonF([
            QPointF(13, 3.5), QPointF(22, 9.5), QPointF(18.8, 20.5),
            QPointF(7.2, 20.5), QPointF(4, 9.5),
        ]))
    elif name == "clip":
        # VA54：剪刀（高级 · 形状裁剪）
        p.drawEllipse(QRectF(3.5, 15.5, 6, 6))
        p.drawEllipse(QRectF(3.5, 5.5, 6, 6))
        p.drawLine(9, 8.5, 19, 18.5)
        p.drawLine(9, 18.5, 19, 8.5)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(_ICON_INK)))
        p.drawEllipse(QRectF(18.5, 3.5, 3, 3))
        p.drawEllipse(QRectF(18.5, 20, 3, 3))
        p.setBrush(Qt.NoBrush)
        p.setPen(_icon_pen(2))
        _draw_pro_dot(p)
    elif name == "matte":
        # VA54：魔棒（高级 · 智能抠图）
        p.drawLine(7, 19, 17, 9)
        p.drawLine(10, 20, 20, 10)
        p.drawLine(15.5, 5.5, 19, 3)
        p.drawLine(20.5, 7, 22.5, 4.5)
        p.setPen(_icon_pen(1.4))
        p.drawLine(4.5, 10, 4.5, 14)
        p.drawLine(2.5, 12, 6.5, 12)
        p.setPen(_icon_pen(2))
        _draw_pro_dot(p)
    elif name == "heal":
        # VA55.0：修复画笔——斜放的创可贴（高级）
        p.save()
        p.translate(S / 2, S / 2)
        p.rotate(-45)
        p.drawRoundedRect(QRectF(-10.5, -6, 21, 12), 6, 6)
        p.drawRect(QRectF(-3.5, -3, 7, 6))
        p.restore()
        _draw_pro_dot(p)
    elif name == "arrow":
        p.drawLine(5, S - 5, S - 6, 6)
        _arrow_at(p, S - 6, 6, 1.0, -1.0)
    elif name == "line":
        p.drawLine(5, S - 5, S - 6, 6)
    elif name == "pen":
        # 自由手绘笔触（波浪折线）
        pts = [(5, 18), (9, 11), (13, 16), (17, 9), (21, 13)]
        path = QPainterPath(QPointF(pts[0][0], pts[0][1]))
        for x, y in pts[1:]:
            path.lineTo(QPointF(x, y))
        p.drawPath(path)
    elif name == "mosaic":
        # 保留原来的 3×3 九宫格，只在部分格子里「不规则」填入实心方块，
        # 表达图像被打散成色块；块内缩留缝，网格线仍清晰可见。
        g = (S - 8) / 3
        p.drawRect(4, 4, S - 8, S - 8)
        p.drawLine(4 + g, 4, 4 + g, S - 4)
        p.drawLine(4 + 2 * g, 4, 4 + 2 * g, S - 4)
        p.drawLine(4, 4 + g, S - 4, 4 + g)
        p.drawLine(4, 4 + 2 * g, S - 4, 4 + 2 * g)
        p.setPen(Qt.NoPen)
        # 方块用略淡的白：与纯白网格线拉开层次，22px 下才不会糊成一整片
        p.setBrush(QBrush(QColor(_ICON_INK.red(), _ICON_INK.green(),
                                 _ICON_INK.blue(), 170)))
        pad = 1.0
        for r, c in ((0, 0), (0, 1), (1, 2), (2, 0), (2, 2)):
            p.drawRect(QRectF(4 + c * g + pad, 4 + r * g + pad,
                              g - 2 * pad, g - 2 * pad))
    elif name == "text":
        p.drawLine(S / 2, 4, S / 2, S - 4)
        p.drawLine(5, 4, S - 5, 4)
    # ---- VA54 布尔运算图标按钮组 ----
    elif name in ("bool_group", "bool_union", "bool_subtract",
                  "bool_intersect", "bool_xor"):
        # 两个左右交叠的圆：bool_group 只画轮廓（开关），其余按运算结果填充
        c1 = QRectF(3.5, 8.5, 12.5, 12.5)
        c2 = QRectF(10.0, 8.5, 12.5, 12.5)
        p1 = QPainterPath()
        p1.addEllipse(c1)
        p2 = QPainterPath()
        p2.addEllipse(c2)
        fill = {
            "bool_union": p1.united(p2),
            "bool_subtract": p1.subtracted(p2),
            "bool_intersect": p1.intersected(p2),
            "bool_xor": p1.subtracted(p2).united(p2.subtracted(p1)),
        }.get(name)
        if fill is not None:
            p.save()
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(QColor(_ICON_INK.red(), _ICON_INK.green(),
                                     _ICON_INK.blue(), 150)))
            p.drawPath(fill)
            p.restore()
            p.setBrush(Qt.NoBrush)
            p.setPen(_icon_pen(1.8))
        p.drawEllipse(c1)
        p.drawEllipse(c2)
    # ---- 动作 ----
    elif name == "撤销":
        # 折返路径：左下起笔 → 往右 → 往上 → 往左 → 终点加箭头。
        # 用一整条 path 画，三个拐角才是圆角连接；形状与旋转的「圆环绕方块」不同。
        path = QPainterPath(QPointF(5, 20))
        path.lineTo(20, 20)      # 从左下往右
        path.lineTo(20, 8)       # 再往上
        path.lineTo(8, 8)        # 再往左
        p.drawPath(path)
        _arrow_at(p, 6, 8, -1, 0, size=6.5)
    elif name == "样式":
        p.drawEllipse(QRectF(5, 7, 15, 15))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(_ICON_INK)))
        for dx, dy in ((9, 11), (15, 11), (12, 16.5)):
            p.drawEllipse(QRectF(dx - 1.6, dy - 1.6, 3.2, 3.2))
    elif name in ("顺旋", "逆旋"):
        # 「圆环绕着图片方块」＝整图旋转 90°；中心淡白实心块是视觉主体，
        # 与「撤销」的纯线稿折线拉开差距。顺/逆起点互为 180°-θ，严格水平镜像。
        cw = name == "顺旋"
        _arc_arrow(p, S / 2, S / 2, 8,
                   40 if cw else 140, 290 if cw else -290)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(_ICON_INK.red(), _ICON_INK.green(),
                                 _ICON_INK.blue(), 170)))
        p.drawRect(QRectF(9, 9, 8, 8))
    elif name in ("左右", "上下"):
        # 镜像 = 沿轴翻过去：虚线轴 + 两侧一大一小同形三角（纯白原件 /
        # 淡白镜像）。上下直接把左右整张图绕画布中心转 90°，严格成对。
        p.save()
        if name == "上下":
            c = _ICON_SIZE / 2
            p.translate(c, c)
            p.rotate(90)
            p.translate(-c, -c)
        _draw_mirror_icon(p)
        p.restore()
    elif name == "长截图":
        p.drawRoundedRect(8, 3, 10, 17, 2, 2)
        p.drawLine(10, 9, 16, 9)
        p.drawLine(10, 13, 16, 13)
        p.drawLine(10, 17, 16, 17)
        _arrow_at(p, S / 2, 23, 0, 1, size=5.0)
    elif name == "取字":
        p.drawEllipse(QRectF(5, 5, 13, 13))
        p.drawLine(15, 15, 21, 21)
        p.setPen(_icon_pen(1.5))
        p.drawLine(S / 2, 7, 8, 15)
        p.drawLine(S / 2, 7, 15, 15)
        p.drawLine(8.5, 12, 14.5, 12)
    elif name == "打开":
        # VA55.0：打开图片——文件夹轮廓 + 向上的取出箭头
        path = QPainterPath(QPointF(3.5, 8.5))
        path.lineTo(3.5, 19.5)
        path.quadTo(3.5, 21, 5, 21)
        path.lineTo(21, 21)
        path.quadTo(22.5, 21, 22.5, 19.5)
        path.lineTo(22.5, 11)
        path.quadTo(22.5, 9.5, 21, 9.5)
        path.lineTo(12.8, 9.5)
        path.lineTo(10.8, 6.5)
        path.lineTo(5, 6.5)
        path.quadTo(3.5, 6.5, 3.5, 8)
        p.drawPath(path)
        p.drawLine(13, 18.2, 13, 12.6)
        p.drawLine(10.4, 15, 13, 12.4)
        p.drawLine(15.6, 15, 13, 12.4)
    elif name == "保存":
        p.drawRect(5, 5, 16, 16)
        p.drawRect(9, 5, 8, 5)
        p.drawRect(9, 12, 8, 6)
    elif name == "复制":
        p.drawRect(6, 6, 12, 12)
        p.drawRect(11, 11, 12, 12)
    elif name == "钉在桌面":
        # 图钉：帽 + 针身 + 尖
        p.drawLine(8, 6, 18, 6)
        p.drawLine(13, 6, 13, 14)
        p.drawEllipse(9, 4, 8, 4)
        p.drawLine(13, 14, 10, 19)
        p.drawLine(13, 14, 16, 19)
    elif name == "确定":
        p.drawLine(7, 14, 11, 18)
        p.drawLine(11, 18, 19, 8)
    elif name == "✕":
        p.drawLine(7, 7, 19, 19)
        p.drawLine(19, 7, 7, 19)
    elif name == "变换":
        # 方框 + 环绕弧箭头：整图旋转 / 镜像的入口
        p.drawRect(QRectF(6, 6, 11, 11))
        _arc_arrow(p, S / 2 - 1, S / 2 - 1, 9.5, 300, 285)
        _draw_drop_caret(p)
    elif name == "缩放":
        # 放大镜：圆形镜片 + 手柄（放缩下拉按钮的图案）
        p.drawEllipse(QRectF(3.5, 3.5, 12, 12))
        p.drawLine(13.5, 13.5, 20, 20)
        p.setPen(_icon_pen(1.5))
        p.drawLine(9.5, 6.5, 9.5, 12.5)
        p.drawLine(6.5, 9.5, 12.5, 9.5)
        _draw_drop_caret(p)
    elif name in ("放大", "缩小", "实际大小", "适应窗口"):
        # v41：缩放下拉四项各自的图标，让下拉命令一眼可辨
        if name in ("放大", "缩小"):
            p.drawEllipse(QRectF(3, 3, 12, 12))
            p.drawLine(13, 13, 20.5, 20.5)
            p.setPen(_icon_pen(1.8))
            p.drawLine(6.5, 9, 11.5, 9)
            if name == "放大":
                p.drawLine(9, 6.5, 9, 11.5)
        elif name == "实际大小":
            # 1:1 —— 圆角方框内用字体渲染「1:1」，比手画字形清晰
            p.drawRoundedRect(QRectF(2, 5.5, 20, 14), 3, 3)
            f = QFont("Microsoft YaHei UI")
            f.setPixelSize(9)
            f.setBold(True)
            p.setFont(f)
            p.drawText(QRectF(2, 5.5, 20, 14), Qt.AlignCenter, "1:1")
        else:  # 适应窗口：四角向外箭头
            p.drawLine(4, 9, 4, 4)
            p.drawLine(4, 4, 9, 4)
            p.drawLine(15, 4, 20, 4)
            p.drawLine(20, 4, 20, 9)
            p.drawLine(4, 15, 4, 20)
            p.drawLine(4, 20, 9, 20)
            p.drawLine(15, 20, 20, 20)
            p.drawLine(20, 20, 20, 15)


_ICONS: dict[tuple[str, str, str], QIcon] = {}


def _icon_pixmap(name: str, color: str) -> QPixmap:
    global _ICON_INK
    old = _ICON_INK
    _ICON_INK = QColor(color)
    pm = QPixmap(_ICON_SIZE, _ICON_SIZE)
    pm.fill(QColor(0, 0, 0, 0))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    _draw_icon(name, p)
    p.end()
    _ICON_INK = old
    return pm


def toolbar_icon(name: str, color: str | None = None,
                 active: str | None = None) -> QIcon:
    """返回工具栏矢量图标。

    color  —— 常规状态线条色（默认深灰，适配奶油白底的工具条）
    active —— 选中状态线条色（QPushButton checked 时 Qt 取 State.On 图标）
    """
    ink = color or "#6b6660"
    on = active or "#ffffff"
    key = (name, ink, on)
    if key in _ICONS:
        return _ICONS[key]
    icon = QIcon()
    icon.addPixmap(_icon_pixmap(name, ink), QIcon.Normal, QIcon.Off)
    icon.addPixmap(_icon_pixmap(name, on), QIcon.Normal, QIcon.On)
    icon.addPixmap(_icon_pixmap(name, on), QIcon.Active, QIcon.On)
    icon.addPixmap(_icon_pixmap(name, "#c9c1b6"), QIcon.Disabled, QIcon.Off)
    _ICONS[key] = icon
    return icon

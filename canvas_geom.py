# -*- coding: utf-8 -*-
"""canvas_geom.py —— 窗口编辑器画布的几何/多边形/旋转/整图变换辅助。

从 snap_editor.py 的 Canvas 拆出的 mixin：只操作 self 上的画布状态，
由 Canvas 继承获得，不单独实例化。
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF
from PySide6.QtGui import QPainterPath, QTransform

from lic_gate import require_pro
from snapeditor import (
    ARROW_HANDLE_HIT,
    ROTATABLE_KINDS,
    ROTATE_HANDLE_DIST,
    ROTATE_HANDLE_HIT,
    SHAPE_HANDLE_HIT,
    Shape,
    normalize_angle,
    poly_next_vertex,
    poly_prev_vertex,
    poly_ring_bounds,
    rotate_angle_from_drag,
    rotate_cursor,
    shape_angle,
    shape_hit_rotated_corner,
    shape_rotate_center,
    shape_rotate_handle_point,
    shape_rotated_corners,
    shape_text_box,
)

__all__ = ["CanvasGeomMixin"]


class CanvasGeomMixin:
    """坐标换算、多边形/形状几何、旋转手柄、整图变换。"""

    def _to_screen(self, ip: QPoint) -> QPoint:
        return QPoint(
            int(round(self.off_x + ip.x() * self.view_scale)),
            int(round(self.off_y + ip.y() * self.view_scale)),
        )

    def _to_image(self, sp: QPoint) -> QPoint:
        return QPoint(
            int(round((sp.x() - self.off_x) / self.view_scale)),
            int(round((sp.y() - self.off_y) / self.view_scale)),
        )

    @staticmethod
    def _bbox(s: Shape) -> QRect | None:
        sp = getattr(s, "path", None)
        if sp is not None and not sp.isEmpty():
            return sp.boundingRect().toRect()
        if s.kind in ("rect", "ellipse", "mosaic") and s.rect:
            return QRect(s.rect)
        if s.kind in ("arrow", "line") and s.start and s.end:
            return QRect(s.start, s.end).normalized()
        if s.kind in ("pen", "polygon") and len(s.points) >= 2:
            r = QRect(s.points[0], s.points[0])
            for p in s.points:
                r = r.united(QRect(p, p))
            return r
        if s.kind == "text" and s.pos:
            # 与 shape_text_box 保持一致（含 bold），旋转中心才准确
            return shape_text_box(s)
        return None

    @staticmethod
    def _poly_segments(s: Shape) -> list[tuple[QPoint, QPoint]]:
        """多边形所有边（多环感知）：返回 [(起点, 终点), ...]。"""
        segs: list[tuple[QPoint, QPoint]] = []
        for start, n in poly_ring_bounds(s):
            count = n if getattr(s, "closed", True) else n - 1
            for i in range(start, start + count):
                segs.append((s.points[i], s.points[poly_next_vertex(s, i)]))
        return segs

    @staticmethod
    def _dist_to_seg(p: QPoint, a: QPoint, b: QPoint) -> float:
        dx, dy = b.x() - a.x(), b.y() - a.y()
        if dx == 0 and dy == 0:
            return ((p.x() - a.x()) ** 2 + (p.y() - a.y()) ** 2) ** 0.5
        t = ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        cx, cy = a.x() + t * dx, a.y() + t * dy
        return ((p.x() - cx) ** 2 + (p.y() - cy) ** 2) ** 0.5

    def _near_seg(self, p: QPoint, a: QPoint, b: QPoint, tol: int) -> bool:
        return self._dist_to_seg(p, a, b) <= tol

    def _near_any_seg(self, p: QPoint, pts: list[QPoint], tol: int) -> bool:
        return any(
            self._near_seg(p, pts[i], pts[i + 1], tol) for i in range(len(pts) - 1)
        )

    def _hit_arrow_endpoint(self, pos: QPoint, selected_only: bool = False):
        cands = (
            [self._selected]
            if (selected_only and self._selected and self._selected.kind in ("arrow", "line"))
            else (
                ([self._selected] if (self._selected and self._selected.kind in ("arrow", "line")) else [])
                + [s for s in reversed(self.shapes) if s.kind in ("arrow", "line") and s is not self._selected]
            )
        )
        r2 = (ARROW_HANDLE_HIT / max(self.view_scale, 1e-3)) ** 2
        for s in cands:
            if s is None:
                continue
            for which in ("start", "end"):
                pt = s.start if which == "start" else s.end
                if pt is None:
                    continue
                d = pos - pt
                if d.x() * d.x() + d.y() * d.y() <= r2:
                    return (s, which)
        return None

    # ------------------------------------------------------------ VA54 多边形锚点
    def _poly_candidates(self) -> list[Shape]:
        cands: list[Shape] = []
        if self._selected is not None and self._selected.kind == "polygon":
            cands.append(self._selected)
        cands += [s for s in reversed(self.shapes)
                  if s.kind == "polygon" and s is not self._selected]
        return cands

    def _poly_hit_vertex(self, pos: QPoint):
        r = SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)
        for s in self._poly_candidates():
            for i, pt in enumerate(s.points):
                if self._dist_to_seg(pos, pt, pt) <= r:
                    return (s, i)
        return None

    @staticmethod
    def _poly_default_controls(s: Shape, i: int) -> tuple[QPointF, QPointF]:
        """边的默认控制点：先沿边均匀分布，拖控制柄再改曲率。"""
        pts = s.points
        a, b = QPointF(pts[i]), QPointF(pts[poly_next_vertex(s, i)])
        d = b - a
        return (a + d / 3.0, a + d * 2.0 / 3.0)

    @staticmethod
    def _poly_smooth_controls(s: Shape, i: int) -> tuple[QPointF, QPointF]:
        """平滑节点的控制点：用相邻点切线（Catmull-Rom 近似）。"""
        pts = s.points
        p0 = QPointF(pts[poly_prev_vertex(s, i)])
        p1 = QPointF(pts[i])
        p2 = QPointF(pts[poly_next_vertex(s, i)])
        p3 = QPointF(pts[poly_next_vertex(s, poly_next_vertex(s, i))])
        return (p1 + (p2 - p0) / 6.0, p2 - (p3 - p1) / 6.0)

    def _poly_controls(self, s: Shape, i: int) -> tuple[QPointF, QPointF]:
        ctrl = (getattr(s, "curved_edges", {}) or {}).get(i)
        if ctrl and len(ctrl) == 2:
            return (QPointF(ctrl[0]), QPointF(ctrl[1]))
        return self._poly_default_controls(s, i)

    def _poly_hit_handle(self, pos: QPoint):
        r = SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)
        for s in self._poly_candidates():
            edges = getattr(s, "curved_edges", {}) or {}
            for i in sorted(edges):
                for which, pt in enumerate(self._poly_controls(s, i)):
                    if self._dist_to_seg(pos, pt, pt) <= r:
                        return (s, i, which)
        return None

    def _poly_hit_edge(self, pos: QPoint):
        """双击边：返回多边形与最靠近的边序号（多环感知）。"""
        tol = max(8, SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3))
        best = None
        best_d = tol + 1
        for s in self._poly_candidates():
            for start, n in poly_ring_bounds(s):
                count = n if getattr(s, "closed", True) else n - 1
                for i in range(start, start + count):
                    a = s.points[i]
                    b = s.points[poly_next_vertex(s, i)]
                    d = self._dist_to_seg(pos, a, b)
                    if d < best_d:
                        best_d, best = d, (s, i)
        return best

    def set_poly_smooth(self, index: int, smooth: bool) -> bool:
        """样式面板：把第 index 个锚点设为平滑 / 尖角。"""
        s = self._selected
        if s is None or s.kind != "polygon" or index < 0 or index >= len(s.points):
            return False
        flags = list(getattr(s, "smooth_flags", []) or [])
        while len(flags) < len(s.points):
            flags.append(False)
        flags[index] = bool(smooth)
        s.smooth_flags = flags
        # 与该锚点相连的两条边（边键 = 边起点顶点的全局下标）
        for e in (poly_prev_vertex(s, index), index):
            if smooth:
                s.curved_edges[e] = self._poly_smooth_controls(s, e)
            elif not flags[e] and not flags[poly_next_vertex(s, e)]:
                s.curved_edges.pop(e, None)
        self.update()
        return True

    def curve_poly_edge(self, s: Shape, index: int, on: bool = True) -> bool:
        """双击边 / 面板按钮：把一条边转成曲线或还原直线。"""
        if s is None or s.kind != "polygon" or not s.points:
            return False
        if on:
            s.curved_edges[index] = self._poly_default_controls(s, index)
        else:
            s.curved_edges.pop(index, None)
        self.update()
        return True

    def curve_all_poly_edges(self, on: bool = True) -> bool:
        s = self._selected
        if s is None or s.kind != "polygon" or not s.points:
            return False
        for start, n in poly_ring_bounds(s):
            count = n if getattr(s, "closed", True) else n - 1
            for i in range(start, start + count):
                self.curve_poly_edge(s, i, on)
        return True

    # ------------------------------------------------------------ 形状四角
    def _hit_shape_corner(self, pos: QPoint) -> str:
        """pos 是图像坐标；四角按旋转后的位置命中，半径按显示比例反算。"""
        hit = max(1, int(SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)))
        return shape_hit_rotated_corner(self._selected, pos, hit)

    def _shape_corner_points(self) -> list[QPoint]:
        """四角控制柄的屏幕坐标（随形状旋转，半径固定为屏幕像素）。"""
        s = self._selected
        if s is None or s.kind not in ("rect", "ellipse"):
            return []
        return [self._to_screen(pt) for pt in shape_rotated_corners(s)]

    # ---------------------------------------------------------- 形状旋转
    def _rotate_handle_dist(self) -> int:
        """旋转柄与顶边的图像坐标距离：让屏幕上的距离大致恒定。"""
        return max(18, int(round(ROTATE_HANDLE_DIST / max(self.view_scale, 0.05))))

    def _rotate_handle_pos(self) -> QPoint:
        s = self._selected
        if s is None or s.kind not in ROTATABLE_KINDS:
            return QPoint()
        return shape_rotate_handle_point(s, self._rotate_handle_dist())

    def _hit_rotate_handle(self, pos: QPoint) -> bool:
        s = self._selected
        if s is None or s.kind not in ROTATABLE_KINDS:
            return False
        h = self._rotate_handle_pos()
        hit = ROTATE_HANDLE_HIT / max(self.view_scale, 1e-3)
        d = QPointF(pos) - QPointF(h)
        return d.x() * d.x() + d.y() * d.y() <= hit * hit

    def _begin_shape_rotate(self, pos: QPoint) -> None:
        s = self._selected
        self._mode = "rotating_shape"
        self._rotating_shape = s
        self._rotate_base_angle = shape_angle(s)
        self._rotate_start_pos = QPoint(pos)
        self._rotate_center = shape_rotate_center(s)
        self.setCursor(rotate_cursor())

    def _apply_shape_rotate(self, pos: QPoint, snap: bool = False) -> None:
        s = self._rotating_shape
        if s is None:
            return
        s.angle = rotate_angle_from_drag(
            self._rotate_base_angle, self._rotate_center,
            self._rotate_start_pos, pos, snap,
        )
        self._repaint()

    def rotate_selected(self, degrees: float) -> bool:
        """菜单 / 快捷键：把选中形状按 90° 步进旋转。"""
        s = self._selected
        if s is None or s.kind not in ROTATABLE_KINDS:
            return False
        s.angle = normalize_angle(shape_angle(s) + float(degrees))
        self._refresh_style_panel()
        self.update()
        return True

    # ------------------------------------------------------------ 几何辅助
    @staticmethod
    def _shape_geometry(s: Shape) -> dict:
        return {
            "rect": QRect(s.rect) if s.rect else None,
            "start": QPoint(s.start) if s.start else None,
            "end": QPoint(s.end) if s.end else None,
            "points": list(s.points) if s.points else [],
            "pos": QPoint(s.pos) if s.pos else None,
            "curved_edges": {
                i: (QPointF(c[0]), QPointF(c[1]))
                for i, c in (getattr(s, "curved_edges", {}) or {}).items()
            },
            "smooth_flags": list(getattr(s, "smooth_flags", []) or []),
            "path": (QPainterPath(s.path)
                     if getattr(s, "path", None) is not None else None),
        }

    @staticmethod
    def _translate_shape(s: Shape, delta: QPoint) -> None:
        sp = getattr(s, "path", None)
        if sp is not None and not sp.isEmpty():
            sp.translate(delta)
            return
        if s.kind in ("rect", "ellipse", "mosaic") and s.rect:
            s.rect.translate(delta)
        elif s.kind in ("arrow", "line") and s.start and s.end:
            s.start += delta
            s.end += delta
        elif s.kind == "pen" and s.points:
            s.points = [p + delta for p in s.points]
        elif s.kind == "polygon" and s.points:
            d = QPointF(delta)
            s.points = [p + delta for p in s.points]
            s.curved_edges = {
                i: (c[0] + d, c[1] + d)
                for i, c in (getattr(s, "curved_edges", {}) or {}).items()
            }
        elif s.kind == "text" and s.pos:
            s.pos += delta

    @staticmethod
    def _restore_shape_geometry(s: Shape, snap: dict) -> None:
        if snap.get("rect") is not None:
            s.rect = QRect(snap["rect"])
        if snap.get("start") is not None:
            s.start = QPoint(snap["start"])
        if snap.get("end") is not None:
            s.end = QPoint(snap["end"])
        if snap.get("points") is not None:
            s.points = list(snap["points"])
        if snap.get("pos") is not None:
            s.pos = QPoint(snap["pos"])
        if "curved_edges" in snap and s.kind == "polygon":
            s.curved_edges = dict(snap["curved_edges"])
        if "smooth_flags" in snap and s.kind == "polygon":
            s.smooth_flags = list(snap["smooth_flags"])
        if snap.get("path") is not None:
            s.path = QPainterPath(snap["path"])

    def _begin_arrow_reshape(self, hit) -> None:
        s, which = hit
        if s is not self._selected:
            self._selected = s
            self._on_select_changed()
        self._mode = "reshaping_arrow"
        self._reshape_arrow = s
        self._reshape_which = which

    # ------------------------------------------------------------ 整图变换
    @staticmethod
    def _map_point(pt: QPoint, mode: str, w: int, h: int) -> QPoint:
        """物理像素坐标 → 变换后坐标（w/h 为变换前的图尺寸）。"""
        x, y = pt.x(), pt.y()
        # 点/端点按像素中心换算（减 1），与 QImage 的旋转结果严格对齐；
        # 矩形另用 _map_rect 的边界换算，两者差 1px 是正常的。
        if mode == "cw":
            return QPoint(h - 1 - y, x)
        if mode == "ccw":
            return QPoint(y, w - 1 - x)
        if mode == "flip_h":
            return QPoint(w - 1 - x, y)
        return QPoint(x, h - 1 - y)                        # flip_v

    @staticmethod
    def _map_point_f(pt: QPointF, mode: str, w: int, h: int) -> QPointF:
        """浮点版坐标映射：文字包围盒中心用它换算，避免基线起点取整偏差。"""
        x, y = pt.x(), pt.y()
        if mode == "cw":
            return QPointF(h - 1 - y, x)
        if mode == "ccw":
            return QPointF(y, w - 1 - x)
        if mode == "flip_h":
            return QPointF(w - 1 - x, y)
        return QPointF(x, h - 1 - y)                    # flip_v

    @classmethod
    def _map_rect(cls, r: QRect, mode: str, w: int, h: int) -> QRect:
        """矩形随整图变换；旋转 90° 时宽高互换。"""
        x, y, rw, rh = r.x(), r.y(), r.width(), r.height()
        if mode == "cw":
            return QRect(int(round(h - y - rh)), int(round(x)), int(round(rh)), int(round(rw)))
        if mode == "ccw":
            return QRect(int(round(y)), int(round(w - x - rw)), int(round(rh)), int(round(rw)))
        if mode == "flip_h":
            return QRect(int(round(w - x - rw)), int(round(y)), int(round(rw)), int(round(rh)))
        return QRect(int(round(x)), int(round(h - y - rh)), int(round(rw)), int(round(rh)))

    def transform_image(self, mode: str) -> None:
        """整图变换：底图 + 全部标注坐标一起变，导出仍是全分辨率。

        mode: cw 顺时针 90° / ccw 逆时针 90° / flip_h 左右镜像 / flip_v 上下镜像。
        变换进撤销栈，Ctrl+Z 可恢复。文字标注跟着底图一起旋转（不再保持水平），
        矩形 / 椭圆自身的角度保持不变——它们的几何已由外接矩形映射完成旋转。
        """
        if self.base.isNull() or mode not in ("cw", "ccw", "flip_h", "flip_v"):
            return
        if not require_pro(self):
            return
        if self._ocr_active():
            self._hide_ocr_panel()
        self._commit_text()
        self._draft = None
        self._mode = "idle"
        self._selected = None
        self.style_panel.hide()
        self._heal_clear_mask(reset_status=False)
        self._heal_cursor = None
        # VA56.2：整图旋转/镜像后，之前的抠图选区与套索草稿都失效，必须清掉
        self._matte_reset_session()

        w, h = self.base.width(), self.base.height()
        self._transform_snapshots.append(
            (self.base.copy(), [self._clone(s) for s in self.shapes])
        )
        self._op_stack.append("transform")

        if mode == "cw":
            tf = QTransform().rotate(90)
        elif mode == "ccw":
            tf = QTransform().rotate(-90)
        elif mode == "flip_h":
            tf = QTransform(-1, 0, 0, 1, w, 0)
        else:
            tf = QTransform(1, 0, 0, -1, 0, h)
        self.base = self.base.transformed(tf)

        # 布尔结果自带 path：用与 _map_point_f 完全一致的仿射变换映射，
        # 保证与底图/其它标注严格对齐（含 1px 的像素中心偏移）。
        if mode == "cw":
            ptf = QTransform(0, 1, -1, 0, h - 1, 0)
        elif mode == "ccw":
            ptf = QTransform(0, -1, 1, 0, 0, w - 1)
        elif mode == "flip_h":
            ptf = QTransform(-1, 0, 0, 1, w - 1, 0)
        else:
            ptf = QTransform(1, 0, 0, -1, 0, h - 1)

        for s in self.shapes:
            sp = getattr(s, "path", None)
            if sp is not None and not sp.isEmpty():
                s.path = ptf.map(sp)
            if s.rect is not None and s.kind in ("rect", "ellipse", "mosaic"):
                s.rect = self._map_rect(s.rect, mode, w, h)
            if s.start is not None:
                s.start = self._map_point(s.start, mode, w, h)
            if s.end is not None:
                s.end = self._map_point(s.end, mode, w, h)
            if s.points:
                s.points = [self._map_point(p, mode, w, h) for p in s.points]
            if s.pos is not None:
                if s.kind == "text":
                    # 文字：按「包围盒中心」映射，字形再跟着底图转 90°。
                    # 只搬基线起点会让旋转后的文字偏离原位置；以中心为基准
                    # 旋转不改变中心，所以映射中心 + 保持相对偏移最稳。
                    box = shape_text_box(s)
                    c = QRectF(box).center()
                    offset = QPointF(s.pos) - c
                    s.pos = (self._map_point_f(c, mode, w, h) + offset).toPoint()
                    old = shape_angle(s)
                    if mode == "cw":
                        s.angle = normalize_angle(old + 90)
                    elif mode == "ccw":
                        s.angle = normalize_angle(old - 90)
                    else:
                        # 镜像：字形不做反字（仍可读），只把方向按镜像取负
                        s.angle = normalize_angle(-old)
                else:
                    s.pos = self._map_point(s.pos, mode, w, h)
            # 马赛克缓存取自旧图，变换后必须丢弃重算
            if hasattr(s, "_mosaic_cache"):
                delattr(s, "_mosaic_cache")

        self._fit()
        self._place_toolbar()
        self.update()

    def _push_image_snapshot(self) -> None:
        """整图变换（裁剪 / 抠图）进撤销栈，Ctrl+Z 可恢复。"""
        self._commit_text()
        self._draft = None
        self._mode = "idle"
        self._selected = None
        self.style_panel.hide()
        self._transform_snapshots.append(
            (self.base.copy(), [self._clone(s) for s in self.shapes])
        )
        self._op_stack.append("transform")

# -*- coding: utf-8 -*-
"""canvas_matte.py —— 窗口编辑器画布的智能抠图（选区笔刷 / 引导识别 / 确认应用）。

从 snap_editor.py 的 Canvas 拆出的 mixin，由 Canvas 继承获得。
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPoint, Qt

from lic_gate import require_pro

__all__ = ["CanvasMatteMixin"]


class CanvasMatteMixin:
    """抠图选区绘制、GrabCut/识别引导、自动边缘更新与确认应用。"""

    def _matte_paint(self, pos: QPoint) -> None:
        """抠图笔刷：确认抠图后直接改 alpha；一阶段画选区种子。"""
        if self._matte_active:
            import matting
            self.base = matting.brush_alpha(
                self.base, pos.x(), pos.y(), self._matte_size,
                255 if self._matte_brush == "keep" else 0)
            self.update()
        else:
            self._matte_paint_seed(pos)

    # ------------------------------------------ VA54.1 抠图选区（PS 选择主体式）
    def _matte_clear_sel(self) -> None:
        self._matte_gc = None
        self._matte_preview = None
        self._matte_soft = None
        self._matte_engine = ""
        self._matte_add = None
        self._matte_rm = None
        self._matte_overlay = None
        self._matte_dirty = False
        self._matte_source = None
        self._matte_outline_pending = False
        self._matte_outline_pts = []
        self._matte_edge_map = None
        self._matte_outline_raw = None
        self._matte_outline_cursor = None
        self._matte_guide_ai_res = None
        self._matte_bool_mode = ""

    def _matte_seed_dab(self, mask: np.ndarray, pos: QPoint) -> None:
        """在种子掩码上画一个圆盘 dab（只动局部窗口，避免整图运算）。"""
        h, w = mask.shape
        r = max(2, self._matte_size // 2)
        x0 = max(0, pos.x() - r)
        x1 = min(w, pos.x() + r + 1)
        y0 = max(0, pos.y() - r)
        y1 = min(h, pos.y() + r + 1)
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        disk = ((xx - pos.x()) ** 2 + (yy - pos.y()) ** 2) <= r * r
        mask[y0:y1, x0:x1][disk] = 255

    def _matte_paint_seed(self, pos: QPoint) -> None:
        """一阶段精确笔刷：绿色加入主体 / 红色从主体剔除。

        只改鼠标经过的圆盘，AI 路径直接写回软 alpha，GrabCut 路径标记
        脏数据、松手后统一重算。
        """
        if self._matte_preview is None:
            return
        if self._matte_add is None:
            h, w = self._matte_preview.shape
            self._matte_add = np.zeros((h, w), dtype=np.uint8)
            self._matte_rm = np.zeros((h, w), dtype=np.uint8)
        keep = self._matte_brush != "erase"
        target = self._matte_add if keep else self._matte_rm
        self._matte_seed_dab(target, pos)
        if self._matte_engine == "ai":
            if keep:
                self._matte_seed_dab(self._matte_preview, pos)
                if self._matte_soft is not None:
                    self._matte_seed_dab(self._matte_soft, pos)
            else:
                self._matte_erase_dab(self._matte_preview, pos)
                if self._matte_soft is not None:
                    self._matte_erase_dab(self._matte_soft, pos)
            self._matte_dirty = False
        else:
            self._matte_dirty = True
        self._matte_rebuild_overlay()
        self.update()

    def _matte_erase_dab(self, mask: np.ndarray, pos: QPoint) -> None:
        """在掩码上擦掉一个圆盘（只动局部窗口）。"""
        h, w = mask.shape
        r = max(2, self._matte_size // 2)
        x0 = max(0, pos.x() - r)
        x1 = min(w, pos.x() + r + 1)
        y0 = max(0, pos.y() - r)
        y1 = min(h, pos.y() + r + 1)
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        disk = ((xx - pos.x()) ** 2 + (yy - pos.y()) ** 2) <= r * r
        mask[y0:y1, x0:x1][disk] = 0

    def _matte_rebuild_overlay(self) -> None:
        """把「选区外压暗 + 边缘高亮 + 种子标记」合成一张贴底图的遮罩层。"""
        import matting
        preview = self._matte_preview
        if preview is None:
            self._matte_overlay = None
            return
        h, w = preview.shape
        ov = np.zeros((h, w, 4), dtype=np.uint8)   # BGRA
        ov[preview == 0] = (15, 23, 42, 110)       # 选区外压暗
        edge = matting.mask_edge(preview)
        ov[edge > 0] = (74, 213, 255, 255)         # 边缘高亮（亮黄绿）
        if self._matte_add is not None:
            ov[self._matte_add > 0] = (94, 197, 34, 150)    # 加入=绿
            ov[self._matte_rm > 0] = (68, 68, 239, 150)     # 剔除=红
        self._matte_overlay = matting.bgra_to_qimage(ov)

    def _matte_detect(self, force: bool = False) -> None:
        """进入抠图工具 / 重新识别：本机识别主体，只出选区不抠图。

        VA54.2：优先用内置 u2netp（AI，边缘质量远好于 GrabCut）；
        模型缺失或推理失败时自动回退 GrabCut，功能不中断。
        """
        if self._matte_active:
            return
        if self._matte_preview is not None and not force:
            return
        from PySide6.QtWidgets import QApplication
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            import ai_matting
            res = ai_matting.segment(self.base) if ai_matting.available() else None
            if res is not None:
                self._matte_soft, self._matte_preview = res
                self._matte_gc = None
                self._matte_engine = "ai"
            else:
                import matting
                res = matting.detect_subject(self.base)
                if res is None:
                    self._matte_clear_sel()
                    return
                self._matte_gc, self._matte_preview = res
                self._matte_soft = None
                self._matte_engine = "grabcut"
            self._matte_add = None
            self._matte_rm = None
            self._matte_dirty = False
            self._matte_rebuild_overlay()
            if hasattr(self.style_panel, "set_matte_stage"):
                self.style_panel.set_matte_stage(False)
        finally:
            QApplication.restoreOverrideCursor()
        self.update()

    def _matte_guide_begin(self, bool_mode: str = "") -> None:
        """VA54.9：磁性套索——轮廓沿鼠标轨迹自动吸附。

        bool_mode 为 "" 时是套索识别（本来的行为）；为 "intersect"/"union"
        时是布尔后处理：用户再画一圈独立范围，闭合后与当前识别选区做交/并。
        识别模式下会先跑一次本机 AI，把 AI 主体边缘混进吸附图——AI 认对时
        更贴主体，认错时颜色边缘仍在兜底；AI 不可用自动退化成纯颜色边缘。
        """
        if self._matte_active:
            return
        import matting
        self._matte_bool_mode = bool_mode
        ai_soft = None
        self._matte_guide_ai_res = None
        if not bool_mode:
            # 只有套索识别需要 AI 辅助边缘；布尔后处理只按用户画的圈算。
            try:
                import ai_matting
                if ai_matting.available():
                    from PySide6.QtWidgets import QApplication
                    QApplication.setOverrideCursor(Qt.WaitCursor)
                    try:
                        self._matte_guide_ai_res = ai_matting.segment(self.base)
                    finally:
                        QApplication.restoreOverrideCursor()
                    if self._matte_guide_ai_res is not None:
                        ai_soft = self._matte_guide_ai_res[0]
            except Exception:
                self._matte_guide_ai_res = None
                ai_soft = None
        self._matte_edge_map = matting.build_edge_map(self.base, ai_soft=ai_soft)
        self._matte_outline_pending = True
        self._matte_outline_pts = []
        self._matte_outline_raw = None
        self._matte_outline_cursor = None
        self._mode = "matte_outline"
        self.setCursor(Qt.CrossCursor)
        self.update()

    def _matte_bool_begin(self, op: str) -> None:
        """VA54.9：点面板「取交集/取并集」——进入画独立范围的套索态。

        没有前置识别结果时先跑一次自动识别，保证布尔有对象可算。
        """
        if self._matte_active:
            return
        if self._matte_preview is None:
            self._matte_detect(force=True)
            if self._matte_preview is None:
                return
        self._matte_guide_begin(bool_mode=op)

    def _matte_outline_cancel(self) -> None:
        """VA54.8：放弃本次磁性套索描点（Esc），回到普通抠图态。"""
        self._matte_outline_pending = False
        self._mode = "idle"
        self.setCursor(Qt.ArrowCursor)
        self._matte_outline_pts = []
        self._matte_edge_map = None
        self._matte_outline_raw = None
        self._matte_outline_cursor = None
        self._matte_guide_ai_res = None
        self._matte_bool_mode = ""
        self.update()

    def _matte_guide_apply(self) -> None:
        """套索闭合：识别模式走 AI/GrabCut 取优；布尔模式与现有选区做交/并。"""
        self._matte_outline_pending = False
        self._mode = "idle"
        self.setCursor(Qt.ArrowCursor)
        pts = self._matte_outline_pts
        bool_mode = self._matte_bool_mode
        self._matte_outline_pts = []
        self._matte_edge_map = None
        self._matte_outline_raw = None
        self._matte_outline_cursor = None
        self._matte_bool_mode = ""
        if len(pts) < 3:
            self._matte_guide_ai_res = None
            self.update()
            return
        from PySide6.QtWidgets import QApplication
        import matting
        QApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            ol = matting.outline_to_mask(self.base.height(), self.base.width(), pts)
            if bool_mode:
                # 布尔后处理：在现有识别结果上取交集/并集，展示来源标签。
                if self._matte_preview is None:
                    self.update()
                    return
                prev, soft = matting.boolean_select(
                    self._matte_preview, ol, bool_mode,
                    soft=self._matte_soft)
                self._matte_preview, self._matte_soft = prev, soft
                if self._matte_gc is not None:
                    # GrabCut 路径同步更新底掩码，后续笔刷重算才不会丢掉布尔结果
                    import cv2
                    self._matte_gc = np.where(
                        prev > 0, cv2.GC_FGD, cv2.GC_BGD
                    ).astype(np.uint8)
                self._matte_add = None
                self._matte_rm = None
                self._matte_dirty = False
                self._matte_rebuild_overlay()
                if hasattr(self.style_panel, "set_matte_engine"):
                    self.style_panel.set_matte_engine("bool_" + bool_mode)
            else:
                # 识别模式：复用套索开始时算好的 AI 结果，避免推理两次。
                ai_res = self._matte_guide_ai_res
                result = matting.guide_by_outline(self.base, ol, ai_result=ai_res)
                if result is None:
                    self.update()
                    return
                prev, soft, gc, engine = result
                self._matte_preview, self._matte_soft = prev, soft
                self._matte_gc, self._matte_engine = gc, engine
                self._matte_add = None
                self._matte_rm = None
                self._matte_dirty = False
                self._matte_rebuild_overlay()
                if hasattr(self.style_panel, "set_matte_engine"):
                    self.style_panel.set_matte_engine(engine)
        finally:
            self._matte_guide_ai_res = None
            QApplication.restoreOverrideCursor()
        self.update()

    def _matte_update(self) -> None:
        """松开笔刷后自动重算：用种子迭代 GrabCut，刷新边缘高亮。"""
        if self._matte_gc is None or not self._matte_dirty:
            return
        import matting
        res = matting.refine_subject(
            self._matte_source or self.base, self._matte_gc,
            self._matte_add, self._matte_rm)
        if res is not None:
            self._matte_gc, self._matte_preview = res
        self._matte_dirty = False
        self._matte_rebuild_overlay()
        self.update()

    def apply_matte(self) -> bool:
        """确认执行抠图：把当前选区（含笔刷加选/减选结果）应用到 alpha。"""
        if not require_pro(self):
            return False
        import matting
        if self._matte_preview is None:
            return False
        if self._matte_source is None:
            self._matte_source = self.base.copy()
        self._push_image_snapshot()
        if self._matte_soft is not None:
            self.base = matting.apply_soft_alpha(
                self._matte_source, self._matte_soft)
        else:
            self.base = matting.apply_subject_alpha(
                self._matte_source, self._matte_preview)
        self._matte_active = True
        self._matte_overlay = None
        if hasattr(self.style_panel, "set_matte_stage"):
            self.style_panel.set_matte_stage(True)
        self.update()
        return True

    def refine_matte(self, mode: str) -> bool:
        """边缘优化：细化 / 去白边，走授权闸门。"""
        if not require_pro(self) or not self._matte_active:
            return False
        import matting
        if mode == "refine":
            self.base = matting.refine_edges(self.base, 2)
        elif mode == "dewhite":
            self.base = matting.remove_white_fringe(self.base, 3)
        else:
            return False
        self.update()
        return True

    def finish_matte(self) -> bool:
        """完成抠图：退出笔刷修正态，清掉选区与抠图底图。"""
        if not self._matte_active:
            return False
        self._matte_active = False
        self._matte_clear_sel()
        self._selected = None
        self._on_select_changed()
        self.update()
        return True

# -*- coding: utf-8 -*-
"""canvas_ocr.py —— 窗口编辑器画布的取字（OCR）面板与取字层摆放/显示。

从 snap_editor.py 的 Canvas 拆出的 mixin，由 Canvas 继承获得。
"""
from __future__ import annotations

from PySide6.QtCore import QRect, Qt

from snapeditor import _ocr_copy_text

__all__ = ["CanvasOcrMixin"]


class CanvasOcrMixin:
    """OCR 结果面板/取字层的定位、显隐与内容填充。"""

    def _place_ocr_panel(self) -> None:
        """识别中 / 降级用的整块文本面板，居中靠下（显示前也会调用）。"""
        self.ocr_panel.adjustSize()
        ow = min(self.width() - 20, self.ocr_panel.sizeHint().width())
        oh = min(self.height() - 60, self.ocr_panel.sizeHint().height())
        ow, oh = max(240, ow), max(120, oh)
        x = max(10, (self.width() - ow) // 2)
        y = max(8, self.height() - oh - 16)
        self.ocr_panel.setGeometry(x, y, ow, oh)

    # ------------------------------------------------------------ 取字
    def _ocr_active(self) -> bool:
        """识别中 / 结果展示中：画布的鼠标键盘交互让给取字层或结果面板。"""
        return self.ocr_panel.isVisible() or self.ocr_layer.isVisible()

    def _hide_ocr_panel(self) -> None:
        """复制完成 / 点返回 / Esc：收起取字层，恢复工具条与正常编辑态。"""
        self.ocr_panel.hide()
        self.ocr_layer.hide()
        self._ocr_lines = []
        self._ocr_backend = ""
        self._place_toolbar()
        self.toolbar.show()
        self.toolbar.raise_()
        self._place_style_panel()
        if self._selected is not None and self._style_panel_allowed():
            self.style_panel.show()
            self.style_panel.raise_()
        else:
            self.style_panel.hide()
        self.setCursor(Qt.ArrowCursor)   # v36：退出取字回到箭头（按工具悬停态再更新）
        self.setFocus()
        self.update()

    def _place_ocr_layer(self) -> None:
        """按当前视图缩放，把每一行文字重新盖回它在图里的位置。"""
        if not self._ocr_lines:
            return
        self.ocr_layer.setGeometry(0, 0, self.width(), self.height())
        self.ocr_layer.set_lines_view(
            self._ocr_lines, self.view_scale, self.off_x, self.off_y, self._ocr_backend
        )
        self._place_ocr_bar()

    def _place_ocr_bar(self) -> None:
        """取字工具条优先放窗口顶部；若压住文字行就改放底部。"""
        bar = self.ocr_layer.bar
        bar.adjustSize()
        hint = bar.sizeHint()
        w = max(360, min(hint.width(), self.width() - 16))
        h = max(34, hint.height())
        x = max(8, (self.width() - w) // 2)

        def overlap(y: int) -> int:
            r = QRect(x, y, w, h)
            total = 0
            for block in self.ocr_layer._blocks:
                inter = r.intersected(block.geometry())
                total += max(0, inter.width()) * max(0, inter.height())
            return total

        y = min((8, max(8, self.height() - h - 8)), key=overlap)
        bar.setGeometry(x, y, w, h)
        bar.raise_()

    def show_ocr_busy(self) -> None:
        self._ocr_cancelled = False
        self._commit_text()
        self.toolbar.hide()
        self.style_panel.hide()
        self.ocr_layer.hide()
        self.ocr_panel.set_busy()
        self._place_ocr_panel()
        self.ocr_panel.show()
        self.ocr_panel.raise_()

    def show_ocr_lines(self, lines: list, backend: str = "") -> None:
        """方案 B：每行文字按识别框盖回原文位置，可就地拖选 / 复制。"""
        if self._ocr_cancelled:
            return
        usable = [d for d in lines if isinstance(d, dict) and d.get("box")]
        if not usable:
            # 后端没有位置信息（Windows OCR / Tesseract 兜底）时降级成整块面板
            self.show_ocr_text(_ocr_copy_text(lines), backend)
            return
        self._commit_text()
        self.toolbar.hide()
        self.style_panel.hide()
        self.ocr_panel.hide()
        self._ocr_lines = list(lines)
        self._ocr_backend = backend
        self._place_ocr_layer()
        self.ocr_layer.show()
        self.ocr_layer.raise_()
        self.ocr_layer.arm()
        self.setCursor(Qt.ArrowCursor)

    def show_ocr_text(self, text: str, backend: str = "") -> None:
        self.ocr_layer.hide()
        self.ocr_panel.set_result(text, backend)
        self._place_ocr_panel()
        self.ocr_panel.show()
        self.ocr_panel.raise_()
        self.ocr_panel.focus_edit()

    def show_ocr_message(self, msg: str) -> None:
        if self._ocr_cancelled:
            return
        self.ocr_layer.hide()
        self.ocr_panel.set_message(msg)
        self._place_ocr_panel()
        self.ocr_panel.show()
        self.ocr_panel.raise_()

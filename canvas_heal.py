# -*- coding: utf-8 -*-
"""canvas_heal.py —— 窗口编辑器画布的修复画笔（涂抹 / 去水印 / AI 修补）。

从 snap_editor.py 的 Canvas 拆出的 mixin，以及后台 AI 修补线程 _AiHealWorker。
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QObject, QPoint, QThread, Qt, Signal
from PySide6.QtGui import QImage
from PySide6.QtWidgets import QApplication

from lic_gate import require_pro
from snapeditor import (
    HEAL_MSG_AI,
    HEAL_MSG_AI_RUNNING,
    HEAL_MSG_CLEARED,
    HEAL_MSG_EMPTY,
    HEAL_MSG_FAIL,
    HEAL_MSG_LARGE,
    HEAL_MSG_OK,
    HEAL_MSG_UNBLEND,
)

__all__ = ["CanvasHealMixin", "_AiHealWorker"]


class CanvasHealMixin:
    """修复画笔：涂抹掩码、同步 inpaint、AI 异步修补与结果落盘。"""

    # ------------------------------------------------ VA55.0 修复画笔（inpaint）
    def _heal_ensure_overlay(self) -> bool:
        """确保涂抹掩码与红色遮罩 QImage 与当前底图同尺寸。"""
        h, w = self.base.height(), self.base.width()
        if h < 1 or w < 1:
            return False
        if (self._heal_mask is None
                or self._heal_mask.shape != (h, w)
                or self._heal_overlay is None
                or self._heal_overlay.width() != w
                or self._heal_overlay.height() != h):
            self._heal_mask = np.zeros((h, w), dtype=np.uint8)
            img = QImage(w, h, QImage.Format_ARGB32)
            img.fill(0)
            self._heal_overlay = img
            stride = max(1, img.bytesPerLine() // 4)
            view = np.frombuffer(img.bits(), dtype=np.uint8).reshape(h, stride, 4)
            self._heal_overlay_view = view[:, :w, :]
            self._heal_has_mask = False
        return True

    def _heal_dab(self, pos: QPoint) -> None:
        """在掩码与红色遮罩上同时画一个圆盘（只动局部窗口）。"""
        if not self._heal_ensure_overlay():
            return
        h, w = self._heal_mask.shape
        r = max(2, int(self._heal_size) // 2)
        x0 = max(0, pos.x() - r)
        x1 = min(w, pos.x() + r + 1)
        y0 = max(0, pos.y() - r)
        y1 = min(h, pos.y() + r + 1)
        if x0 >= x1 or y0 >= y1:
            return
        yy, xx = np.ogrid[y0:y1, x0:x1]
        disk = ((xx - pos.x()) ** 2 + (yy - pos.y()) ** 2) <= r * r
        if not bool(disk.any()):
            return
        self._heal_mask[y0:y1, x0:x1][disk] = 255
        if self._heal_overlay_view is not None:
            self._heal_overlay_view[y0:y1, x0:x1][disk] = (0, 0, 255, 110)
        self._heal_has_mask = True

    def _heal_dab_line(self, p0: QPoint, p1: QPoint) -> None:
        """两点之间补点，避免快速拖动时涂抹轨迹出现断点。"""
        dx, dy = p1.x() - p0.x(), p1.y() - p0.y()
        dist = float(np.hypot(dx, dy))
        if dist <= 0.5:
            self._heal_dab(p1)
            return
        step = max(2.0, float(max(2, int(self._heal_size) // 2)) * 0.5)
        n = max(1, int(dist / step))
        for i in range(1, n + 1):
            t = i / n
            self._heal_dab(QPoint(int(round(p0.x() + dx * t)),
                                  int(round(p0.y() + dy * t))))

    def _heal_clear_mask(self, reset_status: bool = True) -> None:
        """清空涂抹掩码与遮罩（不改变底图）。"""
        self._heal_mask = None
        self._heal_overlay = None
        self._heal_overlay_view = None
        self._heal_has_mask = False
        self._heal_stroke_last = None
        if reset_status:
            self._heal_set_status("")

    def _heal_set_status(self, key: str) -> None:
        sp = getattr(self, "style_panel", None)
        if sp is not None and hasattr(sp, "set_heal_status"):
            sp.set_heal_status(key)

    def clear_heal(self) -> None:
        """面板「清除涂抹」：只清红色遮罩，底图不变。"""
        if self._tool != "heal":
            return
        self._heal_clear_mask(reset_status=False)
        self._heal_set_status(HEAL_MSG_CLEARED)
        self.update()

    def apply_heal(self) -> bool:
        """面板「去除涂抹区域」：修复涂抹区域，结果替换底图。

        VA56.0-AI：自动模式按涂抹区纹理选择——纯色/渐变走 VA55.4 反解，
        文字/表格/复杂纹理走本机 LaMa AI 修补（后台线程，不卡界面）；
        也可手动选「AI 智能修补」强制走 AI。AI 不可用时退回反解 / inpaint。
        执行前把当前底图压入撤销栈（Ctrl+Z 可恢复），完成后清空涂抹遮罩。
        """
        if self._tool != "heal":
            return False
        if not require_pro(self):
            return False
        if getattr(self, "_heal_ai_busy", False):
            return False
        if not self._heal_has_mask or self._heal_mask is None:
            self._heal_set_status(HEAL_MSG_EMPTY)
            self.update()
            return False
        import retouch
        ratio = retouch.mask_ratio(self._heal_mask)
        method = self._heal_method
        use_ai = method == "ai"
        if method == "auto":
            try:
                import ai_inpaint, matting
                arr = matting.qimage_to_bgra(self.base)
                use_ai = ai_inpaint.should_use_ai(
                    arr[..., :3][..., ::-1], self._heal_mask)
            except Exception:
                use_ai = False
        if use_ai:
            try:
                import ai_inpaint
                if ai_inpaint.model_available():
                    return self._start_heal_ai(ratio)
            except Exception:
                pass
        return self._heal_apply_sync(ratio, method)

    def _heal_apply_sync(self, ratio: float, method: str) -> bool:
        """同步执行反解 / inpaint 修补。"""
        import retouch
        result, how = retouch.remove_mask(
            self.base, self._heal_mask, method=method)
        if result is None:
            self._heal_set_status(HEAL_MSG_FAIL)
            self.update()
            return False
        self._finish_heal_apply(result, how, ratio)
        return True

    def _start_heal_ai(self, ratio: float) -> bool:
        """后台线程跑本机 LaMa，界面保持可响应并显示等待提示。"""
        self._heal_ai_busy = True
        self._heal_ai_cancel = False
        self._heal_ai_ratio = ratio
        self._heal_set_status(HEAL_MSG_AI_RUNNING)
        QApplication.setOverrideCursor(Qt.WaitCursor)
        self.update()
        th = QThread(self)
        wk = _AiHealWorker(self.base, self._heal_mask)
        wk.moveToThread(th)
        th.started.connect(wk.run)
        wk.done.connect(self._finish_heal_ai)
        th.finished.connect(th.deleteLater)
        wk.done.connect(wk.deleteLater)
        self._heal_ai_thread = th
        self._heal_ai_worker = wk
        th.start()
        return True

    def _finish_heal_ai(self, result, how: str) -> None:
        """AI 修补结束回调（主线程）。"""
        QApplication.restoreOverrideCursor()
        self._heal_ai_busy = False
        ratio = getattr(self, "_heal_ai_ratio", 0.0)
        stale = (self._tool != "heal"
                 or getattr(self, "_heal_ai_cancel", False))
        self._heal_ai_cancel = False
        if stale:
            # 等待期间已切换工具：丢弃本次结果，避免旧图覆盖新工具底图
            self._heal_clear_mask(reset_status=False)
            self._heal_set_status("")
            self.update()
            return
        if result is None:
            self._heal_set_status(HEAL_MSG_FAIL)
            self.update()
            return
        self._finish_heal_apply(result, how, ratio)

    def _finish_heal_apply(self, result, how: str, ratio: float) -> None:
        """统一的撤销栈 / 底图替换 / 遮罩清理与状态提示。"""
        self._push_image_snapshot()
        self.base = result
        # VA56.2：底图被修复改写，结束可能残留的抠图会话（选区/套索都基于旧图）
        self._matte_reset_session()
        self._heal_clear_mask(reset_status=False)
        self._heal_cursor = None
        if how == "unblend":
            self._heal_set_status(HEAL_MSG_UNBLEND)
        elif how == "ai":
            self._heal_set_status(HEAL_MSG_AI)
        else:
            # 涂抹范围过大时修补效果通常不好，明确提示撤销后缩小范围重试
            self._heal_set_status(HEAL_MSG_LARGE if ratio >= 0.5 else HEAL_MSG_OK)
        self._fit()
        self._refresh_style_panel()
        self._place_style_panel()
        self.style_panel.show()
        self.style_panel.raise_()
        self._place_toolbar()
        self.update()


class _AiHealWorker(QObject):
    """后台线程执行本机 LaMa 修补，避免 CPU 推理期间界面卡死。"""

    done = Signal(object, str)

    def __init__(self, img: QImage, mask):
        super().__init__()
        self._img = img.copy()
        self._mask = mask.copy()

    def run(self) -> None:
        try:
            import retouch
            res, how = retouch.remove_mask(self._img, self._mask, method="ai")
            self.done.emit(res, how)
        except Exception:
            self.done.emit(None, "")

# -*- coding: utf-8 -*-
"""matting.py —— VA54 本机智能抠图（不联网、不上传、不依赖额外模型）。

只用已随程序打包的 cv2 + numpy：
  - auto_matting()   ：GrabCut 矩形初始化，分离主体与背景
  - brush_alpha()    ：保留 / 擦除笔刷，直接改 alpha
  - refine_edges()   ：细化边缘（形态学 + 轻度锐化）
  - remove_white_fringe()：去白边（边缘颜色向主体内缩）
  - smooth_edges()   ：边缘平滑（小半径高斯）
  - apply_alpha_mask()：形状裁剪用的 alpha 遮罩

约定：QImage 统一转成 Format_ARGB32 再取 bits()。小端 Windows 上 4 字节
顺序为 BGRA，所以 arr[:, :, 3] 就是 alpha。全程 numpy 运算，无网络调用。
"""
from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtGui import QImage

__all__ = [
    "auto_matting", "detect_subject", "refine_subject", "apply_subject_alpha",
    "brush_alpha", "refine_edges", "remove_white_fringe",
    "smooth_edges", "apply_alpha_mask", "qimage_to_bgra", "bgra_to_qimage",
]


def _grab_cut(bgr: np.ndarray, gc_mask: np.ndarray, rect=None,
              iters: int = 5):
    """GrabCut 包装：失败返回 None，成功返回 (gc_mask, GCMaskModel)。"""
    bgd = np.zeros((1, 65), dtype=np.float64)
    fgd = np.zeros((1, 65), dtype=np.float64)
    try:
        if rect is not None:
            cv2.grabCut(bgr, gc_mask, rect, bgd, fgd, max(1, iters),
                        cv2.GC_INIT_WITH_RECT)
        else:
            cv2.grabCut(bgr, gc_mask, None, bgd, fgd, max(1, iters),
                        cv2.GC_INIT_WITH_MASK)
    except cv2.error:
        return None
    return gc_mask


def _preview_of(gc_mask: np.ndarray) -> np.ndarray:
    """GrabCut 掩码 -> 0/255 前景预览（确定前景 + 可能前景）。"""
    return np.where(
        (gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD), 255, 0
    ).astype(np.uint8)


def mask_edge(preview: np.ndarray) -> np.ndarray:
    """主体选区的边界像素（0/255），用于高亮描边。"""
    inner = cv2.erode(preview, np.ones((3, 3), np.uint8))
    return ((preview > 0) & (inner == 0)).astype(np.uint8) * 255


def detect_subject(img: QImage, margin: float = 0.10,
                   iters: int = 5):
    """自动识别主体：GrabCut 矩形初始化，只算选区不改 alpha。

    返回 (gc_mask, preview)；失败（极端单色图）返回 None。
    """
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    if h < 8 or w < 8:
        return None
    bgr = np.ascontiguousarray(arr[:, :, :3])
    m = int(round(min(h, w) * max(0.02, min(0.3, margin))))
    rect = (m, m, max(2, w - 2 * m), max(2, h - 2 * m))
    gc_mask = np.zeros((h, w), dtype=np.uint8)
    gc_mask = _grab_cut(bgr, gc_mask, rect, iters)
    if gc_mask is None:
        return None
    return gc_mask, _preview_of(gc_mask)


def refine_subject(img: QImage, gc_mask: np.ndarray,
                   add_mask: np.ndarray | None = None,
                   rm_mask: np.ndarray | None = None,
                   iters: int = 3):
    """用笔刷种子迭代 GrabCut：绿色加入 / 红色剔除，返回新 (gc, preview)。

    add_mask 中 255 的像素强制为确定前景，rm_mask 中 255 的像素强制为
    确定背景，然后以 GC_INIT_WITH_MASK 重算；失败返回 None（保持原选区）。
    """
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    if gc_mask.shape != (h, w):
        return None
    bgr = np.ascontiguousarray(arr[:, :, :3])
    gc = gc_mask.copy()
    if add_mask is not None and add_mask.shape == (h, w):
        gc[add_mask > 0] = cv2.GC_FGD
    if rm_mask is not None and rm_mask.shape == (h, w):
        gc[rm_mask > 0] = cv2.GC_BGD
    gc = _grab_cut(bgr, gc, None, iters)
    if gc is None:
        return None
    return gc, _preview_of(gc)


def apply_soft_alpha(img: QImage, soft: np.ndarray) -> QImage:
    """确认抠图（AI 路径）：把 0~255 连续 alpha 直接写到图片透明度上。"""
    arr = qimage_to_bgra(img)
    m = np.asarray(soft, dtype=np.uint8)
    if m.shape != arr.shape[:2]:
        m = cv2.resize(m, (arr.shape[1], arr.shape[0]),
                       interpolation=cv2.INTER_LINEAR)
    arr[:, :, 3] = m
    return bgra_to_qimage(arr)


def apply_subject_alpha(img: QImage, preview: np.ndarray) -> QImage:
    """确认抠图：把 0/255 选区写到 alpha（3x3 高斯让硬边略微柔和）。"""
    arr = qimage_to_bgra(img)
    m = np.asarray(preview, dtype=np.uint8)
    if m.shape != arr.shape[:2]:
        m = cv2.resize(m, (arr.shape[1], arr.shape[0]),
                       interpolation=cv2.INTER_NEAREST)
    alpha = cv2.GaussianBlur(np.where(m > 0, 255, 0).astype(np.uint8), (3, 3), 0)
    arr[:, :, 3] = alpha
    return bgra_to_qimage(arr)


def qimage_to_bgra(img: QImage) -> np.ndarray:
    """QImage -> 可写的 BGRA numpy 数组（独立副本）。"""
    src = img if img.format() == QImage.Format_ARGB32 else img.convertToFormat(
        QImage.Format_ARGB32)
    h, w = src.height(), src.width()
    arr = np.frombuffer(src.bits(), dtype=np.uint8).reshape(h, w, 4)
    return arr.copy()


def bgra_to_qimage(arr: np.ndarray) -> QImage:
    """BGRA numpy 数组 -> QImage(Format_ARGB32)。"""
    arr = np.ascontiguousarray(arr, dtype=np.uint8)
    h, w = arr.shape[:2]
    out = QImage(w, h, QImage.Format_ARGB32)
    view = np.frombuffer(out.bits(), dtype=np.uint8).reshape(h, w, 4)
    view[:] = arr
    return out


def auto_matting(img: QImage, margin: float = 0.10,
                 iters: int = 5, rect=None) -> QImage:
    """本机一键抠图：GrabCut 分离主体，只改 alpha，保留原始 RGB。

    VA54.1：rect=(x, y, w, h) 时用用户框选的范围初始化 GrabCut
    （PS 式「先标范围再抠」）；rect 为 None 时退回旧的全图中心矩形。
    """
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    if h < 8 or w < 8:
        return bgra_to_qimage(arr)
    bgr = np.ascontiguousarray(arr[:, :, :3])
    if rect is not None:
        try:
            x, y, rw, rh = (int(rect[0]), int(rect[1]),
                            int(rect[2]), int(rect[3]))
        except (TypeError, ValueError, IndexError):
            rect = None
        else:
            x = max(0, min(x, w - 2))
            y = max(0, min(y, h - 2))
            rw = max(2, min(rw, w - x))
            rh = max(2, min(rh, h - y))
            # GrabCut 要求初始化矩形严格位于图像内：占满整图时各收 1px
            if x == 0 and rw >= w:
                x, rw = 1, w - 2
            if y == 0 and rh >= h:
                y, rh = 1, h - 2
            rect = (x, y, rw, rh)
    if rect is None:
        m = int(round(min(h, w) * max(0.02, min(0.3, margin))))
        rect = (m, m, max(2, w - 2 * m), max(2, h - 2 * m))
    gc_mask = np.zeros((h, w), dtype=np.uint8)
    bgd = np.zeros((1, 65), dtype=np.float64)
    fgd = np.zeros((1, 65), dtype=np.float64)
    try:
        cv2.grabCut(bgr, gc_mask, rect, bgd, fgd, max(1, iters),
                    cv2.GC_INIT_WITH_RECT)
    except cv2.error:
        # 极端图像（全黑 / 单色）GrabCut 可能失败，退回不改动
        return bgra_to_qimage(arr)
    fg = (gc_mask == cv2.GC_FGD) | (gc_mask == cv2.GC_PR_FGD)
    alpha = np.where(fg, 255, 0).astype(np.uint8)
    # 3x3 高斯让硬边略微柔和，避免锯齿
    alpha = cv2.GaussianBlur(alpha, (3, 3), 0)
    arr[:, :, 3] = alpha
    return bgra_to_qimage(arr)


def brush_alpha(img: QImage, cx: int, cy: int, radius: int,
                value: int) -> QImage:
    """笔刷修正：圆形区域内 alpha 设为 value（255=保留，0=擦除）。"""
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    r = max(1, int(radius))
    yy, xx = np.ogrid[:h, :w]
    disk = (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r
    arr[:, :, 3][disk] = int(255 if value else 0)
    return bgra_to_qimage(arr)


def refine_edges(img: QImage, strength: int = 2) -> QImage:
    """细化边缘：小半径开运算去孤立噪点，再用原 alpha 补回主体轮廓。"""
    arr = qimage_to_bgra(img)
    alpha = arr[:, :, 3]
    k = max(1, int(strength))
    kernel = np.ones((k, k), dtype=np.uint8)
    cleaned = cv2.morphologyEx(alpha, cv2.MORPH_OPEN, kernel)
    # 只在「孤立的半透明噪点」处收敛，主体内部保持原样
    alpha[(alpha > 0) & (alpha < 200) & (cleaned == 0)] = 0
    arr[:, :, 3] = alpha
    return bgra_to_qimage(arr)


def remove_white_fringe(img: QImage, strength: int = 3) -> QImage:
    """去白边：把靠近透明边缘的偏白像素向内侧相邻主体色收敛。"""
    arr = qimage_to_bgra(img)
    alpha = arr[:, :, 3]
    if alpha.max() == 0:
        return bgra_to_qimage(arr)
    edge = cv2.morphologyEx(alpha, cv2.MORPH_GRADIENT, np.ones((3, 3), np.uint8))
    band = (edge > 0) & (alpha >= 40)
    if not np.any(band):
        return bgra_to_qimage(arr)
    # 用 3x3 中值滤波压掉白亮毛边，只对边缘带生效
    median = cv2.medianBlur(arr[:, :, :3], 3)
    t = max(1, min(10, int(strength))) / 10.0
    orig = arr[:, :, :3].astype(np.float32)
    med = median.astype(np.float32)
    arr[:, :, :3] = np.where(
        band[:, :, None], (orig * (1 - t) + med * t).astype(np.uint8),
        arr[:, :, :3])
    return bgra_to_qimage(arr)


def smooth_edges(img: QImage, level: int = 3) -> QImage:
    """边缘平滑：0=不处理；数值越大高斯半径越大。"""
    arr = qimage_to_bgra(img)
    level = max(0, min(10, int(level)))
    if level:
        k = 3 + 2 * (level // 3)
        arr[:, :, 3] = cv2.GaussianBlur(arr[:, :, 3], (k, k), 0)
    return bgra_to_qimage(arr)


def apply_alpha_mask(img: QImage, mask: np.ndarray,
                     feather: int = 0, keep_inside: bool = True) -> QImage:
    """形状裁剪：把 8 位灰度遮罩乘到 base 的 alpha 上。

    mask 中 255 = 保留，0 = 透明。keep_inside=False 时取反。
    feather 是高斯半径（像素），0 表示硬边。
    """
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    m = np.asarray(mask, dtype=np.uint8)
    if m.shape != (h, w):
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_LINEAR)
    if feather > 0:
        k = max(3, int(feather) * 2 + 1)
        m = cv2.GaussianBlur(m, (k, k), 0)
    if not keep_inside:
        m = 255 - m
    arr[:, :, 3] = ((arr[:, :, 3].astype(np.float32) * m.astype(np.float32)
                     / 255.0)).astype(np.uint8)
    return bgra_to_qimage(arr)

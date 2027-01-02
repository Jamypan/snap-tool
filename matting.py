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
    "smooth_edges",     "apply_alpha_mask", "qimage_to_bgra", "bgra_to_qimage",
    "guide_by_outline", "boolean_select",
    "build_edge_map", "snap_to_edge", "magnetic_segment",
]


def _edge_strength(bgr: np.ndarray) -> np.ndarray:
    """0~1 的边缘强度图：95 分位归一化，抑制纯色图的噪声放大。"""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (3, 3), 0)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    # 用 99 分位归一化；纯色图上边缘像素占比可能不足 1%（p99 仍为 0），
    # 这时退化为用最大值，避免整张边缘图被压成 0。
    hi = float(np.percentile(mag, 99))
    if hi < 1e-6:
        hi = float(mag.max())
    if hi < 1e-6:
        return np.zeros(mag.shape, dtype=np.float32)
    return np.clip(mag / hi, 0.0, 1.0).astype(np.float32)


def build_edge_map(img: QImage, ai_soft: np.ndarray | None = None) -> np.ndarray:
    """为磁性套索预计算边缘强度图（只算一次，拖动时直接查表）。

    VA54.9：可选叠加 AI 主体边缘（来自本机 AI 的 soft alpha）。注意这是
    「混合」而非「替换」——最终边缘 = max(颜色边缘, 0.85 × AI 边缘)，颜色
    边缘始终保留。这样 AI 认对时套索更贴主体轮廓，AI 认错时颜色边缘兜底，
    套索不会被错误 AI 一路带偏。ai_soft 为 None 时退化为纯颜色边缘（老行为）。
    """
    arr = qimage_to_bgra(img)
    color = _edge_strength(np.ascontiguousarray(arr[:, :, :3]))
    if ai_soft is None:
        return color
    s = np.asarray(ai_soft, dtype=np.uint8)
    h, w = color.shape
    if s.shape != (h, w):
        s = cv2.resize(s, (w, h), interpolation=cv2.INTER_LINEAR)
    f = s.astype(np.float32) / 255.0
    gx = cv2.Sobel(f, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(f, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    hi = float(mag.max())
    if hi < 1e-6:
        return color
    ai_edge = np.clip(mag / hi, 0.0, 1.0).astype(np.float32)
    return np.maximum(color, ai_edge * 0.85).astype(np.float32)


def snap_to_edge(edge: np.ndarray, x: int, y: int, radius: int = 14,
                 prev: tuple[int, int] | None = None) -> tuple[int, int]:
    """把鼠标采样点吸附到附近梯度最强的像素——磁性套索的核心。

    评分 = 边缘强度 - 距离惩罚 - 跳离上一个吸附点的惩罚。后两项保证在
    平行边缘（如羊毛纹理）上不会乱跳，轮廓连续贴合同一条真实边界。
    """
    h, w = edge.shape
    x0 = max(0, int(x) - radius)
    x1 = min(w, int(x) + radius + 1)
    y0 = max(0, int(y) - radius)
    y1 = min(h, int(y) + radius + 1)
    if x0 >= x1 or y0 >= y1:
        return (int(x), int(y))
    sub = edge[y0:y1, x0:x1]
    yy, xx = np.ogrid[y0:y1, x0:x1]
    score = sub - 0.12 * (
        np.sqrt((xx - x) ** 2 + (yy - y) ** 2) / max(1, radius))
    if prev is not None:
        dprev = np.sqrt((xx - prev[0]) ** 2 + (yy - prev[1]) ** 2)
        score -= 0.10 * np.clip(dprev / max(1, radius * 2), 0.0, 1.0)
    k = int(np.argmax(score))
    iy, ix = divmod(k, sub.shape[1])
    return (x0 + ix, y0 + iy)


def magnetic_segment(edge: np.ndarray, p0, p1, step: int = 7,
                     radius: int = 10) -> list[tuple[int, int]]:
    """两个采样点之间插值并逐点吸附，让轮廓沿曲线贴边而不是折线。"""
    x0, y0 = int(p0[0]), int(p0[1])
    x1, y1 = int(p1[0]), int(p1[1])
    dist = float(np.hypot(x1 - x0, y1 - y0))
    n = max(1, int(dist // max(2, step)))
    out: list[tuple[int, int]] = []
    prev = (x0, y0)
    for i in range(1, n):
        t = i / n
        mx = int(round(x0 + (x1 - x0) * t))
        my = int(round(y0 + (y1 - y0) * t))
        prev = snap_to_edge(edge, mx, my, radius, prev)
        out.append(prev)
    out.append((x1, y1))
    return out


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


# ---------------------------------------------------------------------------
# 人工辅助识别：用户用笔描一圈主体的大概轮廓，AI 与 GrabCut 各算一遍，
# 取与轮廓更贴合的那个作为选区。VA54.8。
# ---------------------------------------------------------------------------

def outline_to_mask(h: int, w: int, points: list) -> np.ndarray:
    """把用户描的闭合折线（[(x,y), ...]）画成 0/255 的填充多边形掩码。"""
    mask = np.zeros((h, w), dtype=np.uint8)
    if len(points) >= 3:
        coords = []
        for p in points:
            # 同时接受 QPoint（有 x()/y()）与 (x, y) 元组，便于自测直传。
            if hasattr(p, "x") and callable(p.x):
                coords.append((int(round(p.x())), int(round(p.y()))))
            else:
                coords.append((int(round(p[0])), int(round(p[1]))))
        pts = np.array(coords, dtype=np.int32).reshape(-1, 1, 2)
        cv2.fillPoly(mask, [pts], 255)
    return mask


def _contour_fit(preview: np.ndarray, outline: np.ndarray) -> float:
    """候选选区与用户轮廓的形状贴合度（0~1）= 0.6*交并比 + 0.4*覆盖率。"""
    fg = preview > 0
    ol = outline > 0
    inter = np.count_nonzero(fg & ol)
    union = np.count_nonzero(fg | ol)
    iou = inter / union if union else 0.0
    ol_area = np.count_nonzero(ol)
    cover = inter / ol_area if ol_area else 0.0
    return 0.6 * iou + 0.4 * cover


def _edge_quality(preview: np.ndarray, bgr: np.ndarray) -> float:
    """边界质量（0~1）：候选边缘落在图像真实边缘（梯度大）上的程度。

    这是区分 AI 与 GrabCut 的关键——GrabCut 从用户轮廓初始化，形状天然
    贴合轮廓，但其边缘常常停在纯色背景里；AI 边缘贴在物体真实边界上。
    用全图梯度分位数归一化，避免明暗不同的图之间尺度漂移。
    """
    edge = mask_edge(preview) > 0
    if not np.any(edge):
        return 0.0
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)
    edge_mag = mag[edge]
    if edge_mag.size == 0:
        return 0.0
    # 用边界像素自身的梯度分布归一化：边界落真实边缘上时，边界梯度之间
    # 差异小、均值接近其高分位；落在纯色里时均值远低于整体高分位。
    hi = float(np.percentile(edge_mag, 90))
    if hi < 1e-6:
        return 0.0
    return float(min(1.0, float(np.mean(edge_mag)) / hi))


def guide_by_outline(img: QImage, outline_mask: np.ndarray,
                     ai_result=None, iters: int = 4):
    """人工辅助识别主体：在用户描的轮廓里，AI 与 GrabCut 都算，取贴合度更高者。

    outline_mask 是 0/255 的闭合轮廓填充掩码（见 outline_to_mask）。
    ai_result 为可选 (soft, preview)（来自 ai_matting.segment）；传 None 或
    模型不可用时只用 GrabCut，保证功能不中断。
    VA56.2：只对轮廓内外约 16px 的窄带做细化；轮廓内部远离边界的像素强制
    保留，外部远离边界的像素强制排除，不再整图重算。

    返回 ``(preview, soft, gc, engine)``：engine 为 "ai" 或 "grabcut"，标明
    最终采用哪条路径；soft 为连续 alpha（AI）或二值 alpha（GrabCut）；gc 为
    GrabCut 掩码（仅 GrabCut 路径非 None）。轮廓无效或两条路径都失败返回 None。
    """
    arr = qimage_to_bgra(img)
    h, w = arr.shape[:2]
    ol = np.asarray(outline_mask, dtype=np.uint8)
    if ol.shape != (h, w):
        return None
    ol = np.where(ol > 0, 255, 0).astype(np.uint8)
    if np.count_nonzero(ol) < max(40, int(h * w * 0.001)):
        return None
    bgr = np.ascontiguousarray(arr[:, :, :3])

    # VA56.2（磁性套索修复）：只让「轮廓附近的一条窄带」参与边缘细分，远离
    # 轮廓的像素不再交给 GrabCut / AI 重新判定——轮廓内部深处的像素一律保留，
    # 外部远处的像素一律排除。旧实现把整张图交给 GrabCut 与 AI 打分，主体内部
    # 与背景颜色相近的大块区域（远离边界的像素）会被误判成背景从选区里剔除。
    # 这里的带 = 轮廓内外各 band 像素（与磁性套索吸附半径相当）。
    band = 16
    if not np.any(ol):
        return None
    inside = ol > 0
    d_in = cv2.distanceTransform(ol, cv2.DIST_L2, 3)
    d_out = cv2.distanceTransform(255 - ol, cv2.DIST_L2, 3)
    deep_in = d_in > band          # 轮廓内部、远离边界的像素：强制保留
    far_out = d_out > band         # 轮廓外部、远离边界的像素：强制排除
    keep_zone = ~far_out           # 参与判定的范围：轮廓内 + 外侧窄带

    # GrabCut 先验：深处=确定前景，轮廓内=可能前景，外侧窄带=可能背景，
    # 远处=确定背景；算完再把深处/远处强制按上述规则定死。
    gc = np.full((h, w), cv2.GC_BGD, dtype=np.uint8)
    gc[keep_zone & ~inside] = cv2.GC_PR_BGD
    gc[inside] = cv2.GC_PR_FGD
    gc[deep_in] = cv2.GC_FGD
    gc_res = _grab_cut(bgr, gc, None, iters)
    if gc_res is not None:
        gc_res[deep_in] = cv2.GC_FGD
        gc_res[far_out] = cv2.GC_BGD
    gc_prev = _preview_of(gc_res) if gc_res is not None else None
    if gc_prev is not None:
        gc_prev[deep_in] = 255
        gc_prev[far_out] = 0
    # 兜底：GrabCut 若把前景全判没了，用轮廓本身作为该分支的选区。
    if gc_prev is not None and not np.any(gc_prev):
        gc_prev = ol.copy()

    # AI 候选：只在轮廓附近窄带内保留 AI 结果，深处补成完整前景、远处清掉，
    # 避免 AI 在轮廓内部留下的空洞或远处背景影响最终选区。
    ai_prev = None
    ai_soft = None
    if ai_result is not None:
        s, ap = ai_result
        if getattr(s, "shape", None) == (h, w) and getattr(ap, "shape", None) == (h, w):
            s_arr = np.asarray(s, dtype=np.uint8)
            ai_soft = np.where(keep_zone, s_arr, 0).astype(np.uint8)
            ai_soft[deep_in] = 255
            ai_prev = np.where(keep_zone & (np.asarray(ap) > 0), 255, 0).astype(np.uint8)
            ai_prev[deep_in] = 255
            if not np.any(ai_prev):
                ai_prev = None
                ai_soft = None

    if gc_prev is None and ai_prev is None:
        return None

    # 综合评分 = 0.65*边界质量 + 0.35*轮廓贴合。边界权重更高，因为那是 AI
    # 相对 GrabCut 的真正优势；轮廓贴合保证结果留在用户指定的区域里。
    # 打平时优先 AI（连续软边通常更细腻）。
    def score(prev):
        return (0.65 * _edge_quality(prev, bgr)
                + 0.35 * _contour_fit(prev, ol)) if prev is not None else -1.0

    score_gc = score(gc_prev)
    score_ai = score(ai_prev)
    if score_ai >= score_gc and ai_prev is not None:
        return ai_prev, ai_soft, None, "ai"
    # 返回的底掩码与最终选区一致，后续笔刷沿它继续细化不会丢掉远处强制保留区
    gc_out = np.where(gc_prev > 0, cv2.GC_FGD, cv2.GC_BGD).astype(np.uint8)
    return gc_prev, np.where(gc_prev > 0, 255, 0).astype(np.uint8), gc_out, "grabcut"


def boolean_select(preview: np.ndarray, outline: np.ndarray, op: str,
                   soft: np.ndarray | None = None):
    """VA54.9：把 AI 识别结果与用户另画的独立范围做布尔运算。

    preview 是当前选区（0/255，来自 AI 识别）；outline 是用户另画的闭合
    范围（0/255，outline_to_mask 的输出）；op 为 "intersect" 或 "union"：
      * intersect（取交集）：只保留两处都为前景的部分 → 修掉 AI 多圈的背景；
      * union（取并集）：任一处为前景即保留 → 补回 AI 漏掉的主体。

    soft 是可选的 AI 连续 alpha：传入时按同样规则做布尔（交集用逐点最小值、
    并集用逐点最大值），保留原有软边；不传时用二值选区当 soft。

    返回 (new_preview, new_soft)。
    """
    a = np.where(np.asarray(preview, dtype=np.uint8) > 0, 255, 0).astype(np.uint8)
    b = np.where(np.asarray(outline, dtype=np.uint8) > 0, 255, 0).astype(np.uint8)
    if a.shape != b.shape:
        b = cv2.resize(b, (a.shape[1], a.shape[0]),
                       interpolation=cv2.INTER_NEAREST)
    if op == "intersect":
        new_prev = cv2.bitwise_and(a, b)
    elif op == "union":
        new_prev = cv2.bitwise_or(a, b)
    else:
        return a, (None if soft is None else np.asarray(soft, dtype=np.uint8).copy())
    if soft is not None:
        s = np.asarray(soft, dtype=np.uint8)
        if s.shape != a.shape:
            s = cv2.resize(s, (a.shape[1], a.shape[0]),
                           interpolation=cv2.INTER_LINEAR)
        if op == "intersect":
            new_soft = cv2.bitwise_and(s, b)
        else:
            new_soft = cv2.bitwise_or(s, b)
    else:
        new_soft = new_prev.copy()
    return new_prev, new_soft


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

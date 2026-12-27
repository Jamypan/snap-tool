# -*- coding: utf-8 -*-
"""retouch.py —— 修复画笔：对涂抹区域做图像修复（去水印/去杂物）。

不联网、不改动 u2netp 模型，只使用随包分发的 cv2 + numpy：
  - inpaint_mask(img, mask, method, radius)：cv2.inpaint 修补掩码覆盖的像素
  - refine_mask(img, mask, method)：在涂抹范围内收紧掩码，只留真正的
    水印/杂物像素（保留周围未被破坏的背景纹理）
  - unblend_mask(img, mask)：半透明水印反解（把水印层减掉、还原底层颜色，
    保留底层纹理，不靠 inpaint 编造）
  - remove_mask(img, mask, method)：自动入口——优先反解，不适用时退回修补
  - mask_ratio(mask)：掩码占比，用于提示「范围过大」这类效果风险

掩码约定：与图片同尺寸的二维数组，非 0 处会被处理。只改 RGB，保留原
alpha 通道与未被处理的像素。

修复流程（VA55.0 质量修正 + 水印反解）：
  1. inpaint 路线：先用一次平滑修补得到「无物体」的背景估计，再把原图与
     估计做 Lab 色差比较，只留真正要补的水印/杂物像素再做 inpaint；若收
     紧后几乎没有变化（大面积实体物件）或完全检不出，自动退回原掩码。
  2. 水印反解路线（VA55.1）：半透明水印是一层 α 叠加 ——
        观测 I = α·W + (1−α)·B
     取水印颜色 W 为白色（浅色水印近似为更低的不透明度），估计每个水印
     笔画的不透明度 α 与底层背景 B 后，按
        底层 B = (I − α·W) / (1 − α)
     逐像素还原。纹理只是被 (1−α) 压低了对比度，反解时放大回来即可，不
     会像 inpaint 那样整块抹糊。α 在笔画内部取统一平台值（避免把纹理噪
     声误当成不透明度），抗锯齿边缘按投影比例保留半透明；背景估计只用
     「检测到的笔画」当空洞，涂抹区里没被水印盖住的像素直接参与插值。
     适用范围：白色/近白半透明水印；若笔画接近不透明（实体贴纸/大块杂
     物）或检不出水印，则自动退回 inpaint 路线。
  3. 全部计算只在涂抹区的包围盒 ROI 内进行，避免整图重复处理。
"""
from __future__ import annotations

import cv2
import numpy as np
from PySide6.QtGui import QImage

import matting

__all__ = ["INPAINT_METHODS", "inpaint_mask", "refine_mask", "mask_ratio",
           "unblend_mask", "remove_mask"]

INPAINT_METHODS = {
    "telea": cv2.INPAINT_TELEA,
    "ns": cv2.INPAINT_NS,
}

_ROI_MARGIN = 40       # ROI 外扩像素
_BASE_RADIUS = 5       # 背景估计用的修补半径
_CORE_HALO = 5         # 收紧掩码后向外包一圈，覆盖文字抗锯齿边缘


def mask_ratio(mask: np.ndarray, shape: tuple[int, int] | None = None) -> float:
    """返回掩码非零像素占比（0~1）；掩码为空返回 0。"""
    if mask is None:
        return 0.0
    m = np.asarray(mask)
    if m.size == 0:
        return 0.0
    hit = int(np.count_nonzero(m))
    total = int(m.size)
    if shape is not None and len(shape) == 2 and all(shape):
        total = max(1, int(shape[0]) * int(shape[1]))
    return min(1.0, hit / max(1, total))


def _mask_u8(mask, h: int, w: int) -> np.ndarray | None:
    """把任意输入的掩码规整成 (h, w) 的 0/255 uint8 数组。"""
    if mask is None:
        return None
    m = np.asarray(mask)
    if m.ndim == 3:
        m = m[:, :, 0]
    if m.shape != (h, w):
        try:
            m = cv2.resize(m.astype(np.uint8), (w, h),
                           interpolation=cv2.INTER_NEAREST)
        except Exception:
            return None
    return np.where(m > 0, 255, 0).astype(np.uint8)


def _inpaint_bgr(bgr: np.ndarray, m: np.ndarray, method: str,
                 radius: int) -> np.ndarray | None:
    """按所选算法修补；失败时自动尝试另一种算法。"""
    first = str(method or "telea").lower()
    order = [first] + [k for k in INPAINT_METHODS if k != first]
    for name in order:
        flag = INPAINT_METHODS.get(name)
        if flag is None:
            continue
        try:
            out = cv2.inpaint(bgr, m, max(1, int(radius)), flag)
        except Exception:
            out = None
        if out is not None and out.shape == bgr.shape:
            return out
    return None


def _core_mask(bgr: np.ndarray, m: np.ndarray, method: str) -> np.ndarray:
    """在涂抹掩码 m 内收紧出真正需要修补的像素（水印笔画 / 杂物本体）。

    bgr 与 m 为同一 ROI 的局部数组（已按大图裁剪）。返回 0/255 uint8 掩码。
    """
    if not m.any():
        return m
    # 周围已知区域的纹理/噪声强度：决定「与原图差异多少才算水印」
    k31 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (31, 31))
    ring = (cv2.dilate(m, k31) > 0) & (m == 0)
    if ring.any():
        blur = cv2.GaussianBlur(bgr, (0, 0), 3.0)
        diff_ring = np.abs(bgr.astype(np.float32) - blur.astype(np.float32))
        ring_noise = float(diff_ring[ring].mean())
    else:
        ring_noise = 2.0
    thr = float(np.clip(14.0 + 3.0 * ring_noise, 14.0, 70.0))

    # 先用平滑修补估一张「没有水印」的背景，再与原图做 Lab 色差
    base = _inpaint_bgr(bgr, m, method, _BASE_RADIUS)
    if base is None:
        return m
    lab_o = cv2.cvtColor(bgr, cv2.COLOR_BGR2LAB).astype(np.float32)
    lab_b = cv2.cvtColor(base, cv2.COLOR_BGR2LAB).astype(np.float32)
    de = np.sqrt(((lab_o - lab_b) ** 2).sum(axis=2))
    core = ((de > thr) & (m > 0)).astype(np.uint8) * 255
    if not core.any():
        # 看不出明显差异：按原掩码处理（旧行为兜底）
        return m
    # 补上文字边缘的抗锯齿半透明像素，再限制在用户涂抹范围内
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    core = cv2.morphologyEx(core, cv2.MORPH_CLOSE, k5)
    core = cv2.dilate(core, k5)
    core = cv2.bitwise_and(core, m)
    if not core.any():
        return m
    # 收紧后几乎仍占满涂抹区（实体大物件）：直接按原掩码处理
    if int(np.count_nonzero(core)) >= int(0.90 * np.count_nonzero(m)):
        return m
    return core


def _roi_box(m: np.ndarray, margin: int) -> tuple[int, int, int, int]:
    """掩码包围盒外扩 margin（裁剪到图像内）：(y0, y1, x0, x1)。"""
    h, w = m.shape
    ys, xs = np.where(m > 0)
    y0 = max(0, int(ys.min()) - margin)
    y1 = min(h, int(ys.max()) + 1 + margin)
    x0 = max(0, int(xs.min()) - margin)
    x1 = min(w, int(xs.max()) + 1 + margin)
    return y0, y1, x0, x1


def refine_mask(img: QImage, mask: np.ndarray,
                method: str = "telea") -> np.ndarray | None:
    """返回收紧后的掩码（同图尺寸、0/255 uint8）；失败返回 None。

    涂抹范围内只有与平滑背景差异明显的像素会被保留；若缩不出有效区域，
    返回与原掩码等价的清洗结果，调用方可照常进行旧式整片修补。
    """
    if img is None or img.isNull() or mask is None:
        return None
    arr = matting.qimage_to_bgra(img)
    h, w = arr.shape[:2]
    if h < 2 or w < 2:
        return None
    m = _mask_u8(mask, h, w)
    if m is None:
        return None
    if not m.any():
        return m
    y0, y1, x0, x1 = _roi_box(m, 8)
    bgr = np.ascontiguousarray(arr[y0:y1, x0:x1, :3])
    mr = np.ascontiguousarray(m[y0:y1, x0:x1])
    try:
        core = _core_mask(bgr, mr, method)
    except Exception:
        core = mr
    out = np.zeros((h, w), dtype=np.uint8)
    out[y0:y1, x0:x1] = core
    return out


def inpaint_mask(img: QImage, mask: np.ndarray, method: str = "telea",
                 radius: int = 3) -> QImage | None:
    """对 mask 标记的像素做图像修复，返回新图。

    流程：在涂抹范围内收紧掩码（只留真正的水印/杂物像素）→ 仅修补这些像素。
    这样能保留涂抹区内原本完好的背景纹理，不再把整块涂抹区抹成一片糊。

    失败（空掩码、全图都被涂抹、尺寸非法或 OpenCV 异常）时返回 None，
    调用方据此提示用户撤销并缩小涂抹范围。
    """
    if img is None or img.isNull():
        return None
    if mask is None:
        return None
    arr = matting.qimage_to_bgra(img)      # 独立副本，不改原图
    h, w = arr.shape[:2]
    if h < 2 or w < 2:
        return None
    m = _mask_u8(mask, h, w)
    if m is None:
        return None
    hit = int(np.count_nonzero(m))
    if hit == 0 or hit >= h * w:
        return None
    first = str(method or "telea").lower()
    y0, y1, x0, x1 = _roi_box(m, _ROI_MARGIN)
    bgr = np.ascontiguousarray(arr[y0:y1, x0:x1, :3])
    mr = np.ascontiguousarray(m[y0:y1, x0:x1])

    try:
        core = _core_mask(bgr, mr, first)
    except Exception:
        core = mr
    fixed = _inpaint_bgr(bgr, core, first, radius)
    if fixed is None:
        return None
    out_arr = arr.copy()
    out_arr[y0:y1, x0:x1, :3] = fixed
    return matting.bgra_to_qimage(out_arr)


# --------------------------------------------------------------------------
# VA55.3/VA55.4 半透明水印反解（unblend）
#
# 模型：I = α·W + (1−α)·B（W≈白色）。VA55.1 只估计一个平台 α 再做整块反解，
# 遇到高不透明度水印（实测可达 ~0.80）会退回 inpaint，留下糊状印子；低透明度
# 边缘又容易过补/欠补。VA55.2 改为：
#   1) 背景估计：中值滤波给初值，再按「检出笔画当空洞」迭代修补 + 轻模糊；
#      另外用整块 inpaint 做一次宽检测，补上大块实体水印（中值滤波照不出）。
#   2) 逐像素 α：α = ((I−B)·(1−B)) / (‖1−B‖²+λ²)，每个连通块用修剪中值给出
#      平台上限（避免边缘抗锯齿像素被过度放大）；平台 >= 0.90 视为不透明退回。
#   3) 纹理自适应：反解会把背景噪声放大 1/(1−α) 倍。用涂抹区外围估计噪声，
#      只有背景纹理能量明显高于放大后的噪声时才用反解，否则用平滑背景估计，
#      避免纯色/渐变背景上出现颗粒和残影。
#   4) 残余补检：对漏检的淡边/灰白像素做两轮投影补检；已检出但 α 异常的像素
#      以及笔画外 2px 光晕统一用背景估计，清掉 JPEG 振铃和半透明毛边。
#   5) VA55.3 双色边界保护：当涂抹区跨过两种均匀底色的强边界（如黑底/黄底
#      交界）时，从外围像素拟合边界曲线并分侧重建背景，避免修补把黄底渗进
#      黑底、让压在边界上的白色水印反解成亮斑。
#   6) VA55.4 清理漏涂笔画尖端：写回范围外扩 2px、检测区再外扩 1px；边界曲线
#      仍用原始涂抹范围检测以防漂移，分侧底色拟合则排除外扩后的整圈水印边缘，
#      加强残余补检并补清笔画外 2px 低阈值抗锯齿，消除淡字轮廓与白点。
# 不适用（彩色/带色偏水印、近乎不透明、检不出笔画）返回 None，由调用方退回 inpaint。
# --------------------------------------------------------------------------
_ALPHA_MAX = 0.92      # 单像素不透明度上限
_ALPHA_MIN = 0.055     # 平台不透明度下限（更淡的当纹理噪声，不处理）
_ALPHA_OPAQUE = 0.90   # 平台达到此值视为实体/近不透明 → 交给 inpaint
_UNBLEND_PAD = 48      # ROI 外扩像素（留出噪声估计环与背景插值空间）
_SEED_T = 0.45         # 宽检测（整块 inpaint 粗背景）的投影阈值
_SEED_RATIO = 0.25     # 宽检测的白层方向一致性上限
_TEX_SCALE = 0.12      # 纹理能量图量化上限（0~1 尺度）
_TEX_BASE_Q = 25       # 外围噪声基准取该分位数（避开有内容的像素）
_TEX_LO_K = 0.8        # 纹理信噪比起始权重：0.8×噪声基准
_TEX_HI_K = 1.8        # 纹理信噪比满权重：1.8×噪声基准
_HALO_RAD = 2          # 笔画外圈按背景估计清理的半径（清振铃/毛边）
_OUT_GROW = 2          # 写回时向外多清 2px（覆盖笔画尖端/抗锯齿漏涂）
_MASK_GROW = 1         # 内部检测/背景估计再外扩 1px
_RESID_ITERS = 3       # 残余补检轮数
_RESID_T = 0.055       # 残余 src/rel 投影阈值
_RESID_REL = 0.08      # 残余投影相对平台阈值
_RESID_RATIO = 0.18    # 残余白层方向一致性上限
_RESID_GROW = 10       # 补检只考虑已检出笔画 10px 邻域
_BAND_RAD = 2          # 检出笔画外 2px 低阈值补清
_BAND_T = 0.045        # 低阈值白层证据门槛
_RESID_BRIGHT = 0.55   # 中性白残留的亮度下限
_RESID_SAT = 0.16      # 中性白残留的饱和度上限
_A_FLOOR = 0.25        # 已检出像素 α 低于 0.25×平台 → 改用背景估计
_EDGE_SEP = 0.75       # 双色强边界的两类中心最小色距
_EDGE_STD = 0.055      # 两侧底色各自的类内最大离散度（排除渐变）
_EDGE_MIN_PTS = 8      # 边界曲线最少支撑点数
_EDGE_MAX_RES = 2.5    # 边界拟合残差上限（像素）


def _noise_sigma(bgr: np.ndarray, m: np.ndarray) -> float:
    """估计涂抹区外围的高频噪声强度（0~1 尺度），用于自适应正则化。"""
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    ring = (cv2.dilate(m.astype(np.uint8), k) > 0) & (~m)
    if int(ring.sum()) < 50:
        ring = ~m
    if not ring.any():
        return 0.0
    hp = bgr - cv2.GaussianBlur(bgr, (0, 0), 1.5)
    v = hp[ring].reshape(-1)
    med = float(np.median(v))
    return float(1.4826 * np.median(np.abs(v - med)))


def _trimmed_median(v: np.ndarray, ratio: float = 0.85) -> float:
    """只取大于 ratio×中位数的值再取中值：避开边缘抗锯齿像素，贴近平台值。"""
    v = np.asarray(v).reshape(-1)
    if v.size == 0:
        return 0.0
    med = float(np.median(v))
    keep = v[v > ratio * med]
    return float(np.median(keep)) if keep.size else med


def _project_alpha(I: np.ndarray, B: np.ndarray, m: np.ndarray,
                   alpha_max: float, lam: float) -> tuple[np.ndarray, np.ndarray]:
    """白色水印近似下的逐像素不透明度投影：α = ((I−B)·(1−B)) / (‖1−B‖²+λ²)。

    返回 (α 图, ‖1−B‖² 图)。
    """
    diff = 1.0 - B
    den = (diff * diff).sum(axis=2)
    delta = I - B
    # 白水印只会把每个通道往白提；任一通道明显变暗说明不是白色半透明层
    # （例如红色实体方块、深色杂物），直接排除，避免误走反解。
    not_white = delta.min(axis=2) < -max(0.03, 1.5 * lam)
    valid = m & (den > max(0.02, 1.1 * lam) ** 2) & (~not_white)
    raw = np.zeros(den.shape, dtype=np.float32)
    raw[valid] = (delta * diff).sum(axis=2)[valid] / (den[valid] + lam * lam)
    return np.clip(raw, 0.0, alpha_max).astype(np.float32), den


def _detect_watermark(ev: np.ndarray, zone: np.ndarray, min_area: int,
                      t_rel: float, t_abs: float) -> np.ndarray:
    """在证据图中按相对/绝对阈值找候选笔画，按连通块面积滤掉噪点。"""
    mx = float(ev.max()) if ev.size else 0.0
    if mx < 0.02:
        return np.zeros(ev.shape, dtype=bool)
    t = max(t_abs, t_rel * mx)
    cand = ((ev > t) & zone).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(cand, 8)
    out = np.zeros(ev.shape, dtype=bool)
    for i in range(1, n):
        if int(stats[i, cv2.CC_STAT_AREA]) >= min_area:
            out |= (lab == i)
    return out


def _comps_inner(T: np.ndarray) -> list[tuple[np.ndarray, np.ndarray]]:
    """连通块及其内区（5×5 腐蚀，过小退 3×3）。"""
    n, lab, _stats, _ = cv2.connectedComponentsWithStats(T.astype(np.uint8), 8)
    k5 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    k3 = np.ones((3, 3), dtype=np.uint8)
    comps = []
    for i in range(1, n):
        comp = lab == i
        inner = cv2.erode(comp.astype(np.uint8), k5) > 0
        if int(inner.sum()) < 5:
            inner = cv2.erode(comp.astype(np.uint8), k3) > 0
        comps.append((comp, inner))
    return comps


def _fill_bg(u8: np.ndarray, T: np.ndarray, k3: np.ndarray,
             m: np.ndarray, I: np.ndarray) -> np.ndarray:
    """把检出笔画（膨胀一圈）当空洞修补，再轻模糊，只回填涂抹区。"""
    hole = cv2.dilate(T.astype(np.uint8), k3) * 255
    base = cv2.inpaint(u8, hole, 3, cv2.INPAINT_TELEA).astype(np.float32) / 255.0
    blur = cv2.GaussianBlur(base, (0, 0), 1.5)
    return np.where(m[..., None], blur, I).astype(np.float32)


def _edge_local_predict(pos: np.ndarray, val: np.ndarray, query: float, k: int = 10) -> float:
    """边界曲线的局部加权二次外推；两端用线性外推避免二次发散。"""
    if query < float(pos.min()):
        e0 = float(pos.min())
        sel = pos <= e0 + k
        if len(np.unique(pos[sel])) < 2:
            return float(np.mean(val[sel]))
        co = np.polyfit(pos[sel] - e0, val[sel], 1)
        return float(co[0] * (query - e0) + co[1])
    if query > float(pos.max()):
        e1 = float(pos.max())
        sel = pos >= e1 - k
        if len(np.unique(pos[sel])) < 2:
            return float(np.mean(val[sel]))
        co = np.polyfit(pos[sel] - e1, val[sel], 1)
        return float(co[0] * (query - e1) + co[1])
    order = np.argsort(np.abs(pos - query))[:min(k, len(pos))]
    p = pos[order]
    v = val[order]
    if len(np.unique(p)) < 2:
        return float(np.mean(v))
    scale = max(float(np.median(np.abs(p - query))), 3.0)
    wt = np.exp(-0.5 * ((p - query) / scale) ** 2) + 1e-6
    deg = 2 if len(np.unique(p)) >= 6 else 1
    co = np.polyfit(p - query, v, deg, w=np.sqrt(wt))
    return float(np.polyval(co, 0.0))


def _edge_side_model(I: np.ndarray, m: np.ndarray, side: np.ndarray,
                     A: np.ndarray, fallback: np.ndarray) -> np.ndarray:
    """对边界一侧的未涂抹像素做二次多项式背景拟合，不可靠时退回该侧中位数。"""
    H, W = I.shape[:2]
    cs = np.zeros((H, W, 3), dtype=np.float32)
    if int(side.sum()) >= 40:
        for c in range(3):
            co, *_ = np.linalg.lstsq(A[side], I[..., c][side], rcond=None)
            pred = (A @ co).astype(np.float32)
            if float(np.mean(np.abs(pred[side] - I[..., c][side]))) > 0.035:
                pred = np.full_like(pred, float(np.median(I[..., c][side])))
            cs[..., c] = pred
    else:
        cs[:] = fallback
    return cs


def _edge_aware_bg(I: np.ndarray, m: np.ndarray,
                   m_cover: np.ndarray | None = None) -> np.ndarray | None:
    """检测涂抹区外围的均匀双色强边界，返回分侧重建的背景；不适用返回 None。

    VA55.4：边界曲线用原始涂抹区 m 检测（避免外扩让曲线漂移），分侧底色拟合
    则排除更大的 m_cover（把漏涂的水印边缘也剔除，避免白色水印污染底色）。
    """
    mc = m if m_cover is None else m_cover
    H, W = I.shape[:2]
    k17 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    ring = (cv2.dilate(m.astype(np.uint8), k17) > 0) & (~m)
    # 排除中性白/灰水印边缘，只保留有色彩倾向的底色像素
    mx = I.max(axis=2)
    sat = (mx - I.min(axis=2)) / np.maximum(mx, 1e-3)
    ring = ring & (sat > 0.25)
    if int(ring.sum()) < 60:
        return None
    pix = I[ring].reshape(-1, 3).astype(np.float32)
    criteria = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 0.2)
    try:
        _, lab, cen = cv2.kmeans(pix, 2, None, criteria, 5, cv2.KMEANS_PP_CENTERS)
    except cv2.error:
        return None
    lab = lab.ravel()
    if float(np.linalg.norm(cen[0] - cen[1])) < _EDGE_SEP:
        return None
    cnt = np.bincount(lab, minlength=2)
    if float(cnt.min()) / max(int(cnt.sum()), 1) < 0.15:
        return None
    # 渐变/杂色背景被硬切成两类时类内离散度大，只有均匀双色底才启用
    if max(float(pix[lab == i].std(axis=0).mean()) for i in (0, 1)) > _EDGE_STD:
        return None

    cls = np.full((H, W), -1, np.int8)
    cls[ring] = lab.astype(np.int8)
    best = None
    for axis in (1, 0):
        pts = []
        if axis == 1:
            for y in range(H):
                row = cls[y]
                ok = row >= 0
                ch = np.where(ok[:-1] & ok[1:] & (row[:-1] != row[1:]))[0]
                if len(ch) == 1:
                    pts.append((y, ch[0] + 0.5))
        else:
            for x in range(W):
                col = cls[:, x]
                ok = col >= 0
                ch = np.where(ok[:-1] & ok[1:] & (col[:-1] != col[1:]))[0]
                if len(ch) == 1:
                    pts.append((ch[0] + 0.5, x))
        if len(pts) < _EDGE_MIN_PTS:
            continue
        arr = np.asarray(pts, dtype=np.float32)
        pos, val = (arr[:, 0], arr[:, 1]) if axis == 1 else (arr[:, 1], arr[:, 0])
        res = np.abs(val - np.array([_edge_local_predict(pos, val, p) for p in pos], np.float32))
        keep = res < _EDGE_MAX_RES
        if int(keep.sum()) < _EDGE_MIN_PTS:
            continue
        pos, val = pos[keep], val[keep]
        mean_res = float(np.mean(np.abs(val - np.array(
            [_edge_local_predict(pos, val, p) for p in pos], np.float32))))
        score = int(len(pos)) / (mean_res + 0.5)
        if best is None or score > best[0]:
            best = (score, axis, pos, val)
    if best is None:
        return None
    _score, axis, pos, val = best
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    if axis == 1:
        grid = np.arange(H, dtype=np.float32)
        d = xx - np.array([_edge_local_predict(pos, val, p) for p in grid], np.float32)[:, None]
    else:
        grid = np.arange(W, dtype=np.float32)
        d = yy - np.array([_edge_local_predict(pos, val, p) for p in grid], np.float32)[None, :]
    d = d.astype(np.float32)

    xn = (xx / max(W, 1) - 0.5) * 2
    yn = (yy / max(H, 1) - 0.5) * 2
    A = np.stack([np.ones_like(xn), xn, yn, xn * xn, xn * yn, yn * yn], axis=-1)
    fallback = I[~mc].reshape(-1, 3).mean(axis=0)
    neg = _edge_side_model(I, mc, (d < -2) & (~mc), A, fallback)
    pos_m = _edge_side_model(I, mc, (d > 2) & (~mc), A, fallback)
    t = np.clip((d + 2.0) / 4.0, 0.0, 1.0)[..., None]
    B = neg * (1.0 - t) + pos_m * t
    return np.where(mc[..., None], B, I).astype(np.float32)


def _unblend_roi(I: np.ndarray, m: np.ndarray, alpha_max: float = _ALPHA_MAX,
                 m_out: np.ndarray | None = None):
    """对 ROI 内涂抹掩码 m 做水印反解，写回范围限定在 m_out（默认同 m）。

    返回 (还原后的 ROI bgr float32, alpha 图, 平台不透明度)；不适用时返回 None。
    """
    if I.size == 0 or not m.any():
        return None
    # VA55.4：涂抹边缘常留 1~2px 抗锯齿/笔画尖端。m 为原始涂抹区（用于边界
    # 曲线检测），m_out 为允许清理的范围，mg 再外扩做检测/背景估计；写回只改 m_out。
    mo = m if m_out is None else m_out
    mg = cv2.dilate(mo.astype(np.uint8),
                    cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                              (2 * _MASK_GROW + 1, 2 * _MASK_GROW + 1))) > 0
    u8 = (np.clip(I, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    m_u8 = mg.astype(np.uint8) * 255
    sig = _noise_sigma(I, mg)
    lam = float(np.clip(1.8 * sig, 0.006, 0.07))
    k3 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    # 涂抹区跨越均匀双色强边界时，分侧重建背景，避免渗色
    edge_b = _edge_aware_bg(I, m, mg)

    # 背景初值：中值滤波（只替换涂抹区）
    med = cv2.medianBlur(u8, 15).astype(np.float32) / 255.0
    B = edge_b if edge_b is not None else np.where(mg[..., None], med, I).astype(np.float32)

    # 宽检测种子：整块 inpaint 的粗背景能照出中值滤波照不出的大块实体水印，
    # 只收“明显发白且增量方向与 (1−B) 一致”的像素，避免把背景细节当水印。
    bw = edge_b if edge_b is not None else cv2.inpaint(u8, m_u8, 5, cv2.INPAINT_TELEA).astype(np.float32) / 255.0
    bw = cv2.GaussianBlur(bw, (0, 0), 2.5)
    raw_w, den_w = _project_alpha(I, bw, mg, alpha_max, lam)
    delta_w = I - bw
    e_w = (delta_w * delta_w).sum(axis=2)
    par_w = np.clip((delta_w * (1.0 - bw)).sum(axis=2), 0, None) ** 2 / np.maximum(den_w, 1e-6)
    ratio_w = np.where(e_w > 1e-9, np.maximum(e_w - par_w, 0) / np.maximum(e_w, 1e-9), 1.0)
    seed = mg & (raw_w > _SEED_T) & (ratio_w < _SEED_RATIO) & (delta_w.min(axis=2) > -0.03)
    n_s, lab_s, st_s, _ = cv2.connectedComponentsWithStats(seed.astype(np.uint8), 8)
    seed = np.zeros_like(seed)
    for i in range(1, n_s):
        if int(st_s[i, cv2.CC_STAT_AREA]) >= 6:
            seed |= (lab_s == i)

    # 第 1 阶段：背景迭代 + 笔画检测（seed 始终并入，保证大块水印不被迭代丢掉）
    T = None
    raw = None
    for it in range(3):
        raw, _den = _project_alpha(I, B, mg, alpha_max, lam)
        ev = cv2.GaussianBlur(raw, (0, 0), 0.6)
        min_area = 10 if lam < 0.025 else 16
        T = _detect_watermark(ev, mg, min_area, 0.18 if it == 0 else 0.12,
                              max(0.045, 0.9 * lam)) | seed
        if int(T.sum()) < 24:
            return None
        if it < 2:
            B = edge_b if edge_b is not None else _fill_bg(u8, T, k3, mg, I)
    if raw is None:
        return None

    # 平台 α：连通块内区修剪中值；与全局平台接近的块统一用 s_glob
    comps = _comps_inner(T)
    all_inner = np.zeros(raw.shape, dtype=bool)
    for _comp, inner in comps:
        all_inner |= inner
    sel = all_inner if int(all_inner.sum()) >= 8 else T
    s_glob = _trimmed_median(raw[sel], 0.85)
    if s_glob < _ALPHA_MIN or s_glob >= _ALPHA_OPAQUE:
        return None
    s_glob = min(s_glob, alpha_max)

    # 白色水印的增量方向应几乎平行于 (白 − 背景)：δ = α·(1 − B)。若观测增量
    # 有相当比例无法被这个方向解释（彩色/带色偏水印），白水印近似会留色偏，
    # 直接交给 inpaint 兜底。
    d_c = 1.0 - B[sel]
    dl_c = I[sel] - B[sel]
    den_c = (d_c * d_c).sum(axis=1)
    num_c = (dl_c * d_c).sum(axis=1)
    proj = num_c[:, None] * d_c / np.maximum(den_c[:, None], 1e-6)
    e_dl = float((dl_c * dl_c).sum())
    if e_dl > 1e-9:
        unexplained = float(((dl_c - proj) ** 2).sum()) / e_dl
        if unexplained > 0.05:
            return None

    def build_alpha(Tc: np.ndarray, rawc: np.ndarray) -> np.ndarray:
        a_out = np.zeros(rawc.shape, dtype=np.float32)
        for comp, inner in _comps_inner(Tc):
            if int(inner.sum()) >= 3:
                s_k = _trimmed_median(rawc[inner], 0.85)
            else:
                s_k = s_glob
            if abs(s_k - s_glob) <= 0.06:
                s_k = s_glob
            s_k = float(np.clip(s_k, 0.0, alpha_max))
            a_out[comp] = np.clip(rawc[comp], 0.0, s_k)
        return a_out

    a = build_alpha(T, raw)

    def blend(I_in: np.ndarray, a_in: np.ndarray, B_in: np.ndarray,
              T_in: np.ndarray, w_in: np.ndarray) -> np.ndarray:
        a3 = a_in[..., None]
        rec = np.clip((I_in - a3) / np.maximum(1.0 - a3, 1e-3), 0.0, 1.0)
        out = rec * w_in[..., None] + B_in * (1.0 - w_in[..., None])
        # 未检出水的像素保持原样，不与背景混合，避免抹平真实背景细节
        return np.where(T_in[..., None], out, I_in).astype(np.float32)

    # 纹理权重：反解噪声 = 外围噪声 / (1−α)。只有背景纹理能量明显超过
    # 放大后的噪声（信噪比足够）才用反解，否则用平滑背景估计。
    luma = (0.114 * I[..., 0] + 0.587 * I[..., 1] + 0.299 * I[..., 2]).astype(np.float32)
    hp = luma - cv2.GaussianBlur(luma, (0, 0), 1.5)
    rms = np.sqrt(cv2.GaussianBlur(hp * hp, (0, 0), 8.0))
    rms_u8 = np.clip(rms / _TEX_SCALE * 255.0, 0, 255).astype(np.uint8)
    rms_f = cv2.inpaint(rms_u8, m_u8, 9, cv2.INPAINT_TELEA).astype(np.float32) / 255.0 * _TEX_SCALE
    k17 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    ring = (cv2.dilate(mg.astype(np.uint8), k17) > 0) & (~mg)
    if int(ring.sum()) >= 50:
        base = float(np.percentile(rms[ring], _TEX_BASE_Q))
    else:
        base = float(np.median(rms[~mg])) if (~mg).any() else 0.0
    rec_noise = base / np.clip(1.0 - a, 0.08, 1.0)
    sig_e = np.sqrt(np.maximum(rms_f * rms_f - rec_noise * rec_noise, 0.0))
    lo, hi = _TEX_LO_K * base, _TEX_HI_K * base
    w = np.clip((sig_e - lo) / max(hi - lo, 1e-6), 0.0, 1.0).astype(np.float32)

    out = blend(I, a, B, T, w)
    resid_mask = np.zeros(T.shape, dtype=bool)

    # 第 2 阶段：残余补检。背景估计里未检出的像素仍是原始观测，把它们当空洞
    # 修补得到“无水印背景”B2；偏离 B2 且符合白层投影（或中性亮白压彩色底）
    # 的像素并入 T，重算背景与 α。
    kg = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * _RESID_GROW + 1, 2 * _RESID_GROW + 1))
    for _k in range(_RESID_ITERS):
        rem = mg & (~T)
        if int(rem.sum()) < 6:
            break
        b_u8 = (np.clip(B, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
        B2 = cv2.GaussianBlur(
            cv2.inpaint(b_u8, rem.astype(np.uint8) * 255, 5, cv2.INPAINT_TELEA).astype(np.float32) / 255.0,
            (0, 0), 1.0)
        raw2, den2 = _project_alpha(I, B2, rem, alpha_max, lam)
        diff2 = 1.0 - B2
        delta2 = I - B2
        e2 = (delta2 * delta2).sum(axis=2)
        par2 = np.clip((delta2 * diff2).sum(axis=2), 0, None) ** 2 / np.maximum(den2, 1e-6)
        ratio2 = np.where(e2 > 1e-9, np.maximum(e2 - par2, 0) / np.maximum(e2, 1e-9), 1.0)
        near = cv2.dilate(T.astype(np.uint8), kg) > 0
        t2 = max(_RESID_T, _RESID_REL * s_glob)
        imax = I.max(axis=2)
        imin = I.min(axis=2)
        bmax = B2.max(axis=2)
        bsat = (bmax - B2.min(axis=2)) / np.maximum(bmax, 1e-3)
        # 中性亮白压在饱和彩色底上（投影因通道反向而偏低，但明显是白色残留）
        neutral = ((imin >= _RESID_BRIGHT) & (imax - imin <= _RESID_SAT * imax)
                   & (bsat > 0.35) & (imin > B2.min(axis=2) + 0.15))
        cand = rem & near & (
            ((raw2 > t2) & (ratio2 < _RESID_RATIO)
             & (delta2.min(axis=2) > -0.03) & (imin > B2.min(axis=2) + 0.25 * t2))
            | neutral)
        if int(cand.sum()) < 4:
            break
        T = T | cand
        resid_mask |= cand
        B = edge_b if edge_b is not None else _fill_bg(u8, T, k3, mg, I)
        raw, _den = _project_alpha(I, B, mg, alpha_max, lam)
        a = build_alpha(T, raw)
        out = blend(I, a, B, T, w)

    # 第 3 阶段：抗锯齿细边补清。笔画外 2px 内只要沿白层方向偏亮（低阈值），
    # 就并入 T 交给背景估计；平滑底色下 w≈0 直接取 B，不会留残字轮廓/白点。
    kb = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                   (2 * _BAND_RAD + 1, 2 * _BAND_RAD + 1))
    band = (cv2.dilate(T.astype(np.uint8), kb) > 0) & mg
    if int(band.sum()) >= 4:
        raw_b, _den_b = _project_alpha(I, B, band, alpha_max, lam)
        delta_b = I - B
        cand_b = band & (raw_b > max(_BAND_T, 0.05 * s_glob)) & (delta_b.min(axis=2) > -0.015)
        if int(cand_b.sum()) >= 4:
            T = T | cand_b
            resid_mask |= cand_b
            a = build_alpha(T, raw)
            out = blend(I, a, B, T, w)

    # 补检像素、已检出但 α 异常偏低（背景估计与观测不一致）的像素、以及笔画外
    # 2px 光晕（JPEG 振铃/抗锯齿毛边），统一改用背景估计，避免留在结果里成印。
    fix_bg = resid_mask | (T & (a < _A_FLOOR * s_glob))
    if _HALO_RAD > 0:
        kh = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * _HALO_RAD + 1, 2 * _HALO_RAD + 1))
        fix_bg = fix_bg | ((cv2.dilate(T.astype(np.uint8), kh) > 0) & (~T) & mg)
    if fix_bg.any():
        out = np.where(fix_bg[..., None], B, out)

    out = np.where(mo[..., None], out, I).astype(np.float32)
    return out, a, s_glob


def unblend_mask(img: QImage, mask: np.ndarray) -> QImage | None:
    """白色/近白半透明水印反解：还原水印下方的颜色与纹理，保留 alpha。

    不适用（没有可辨认的半透明白色水印、或笔画近乎不透明）时返回 None，
    调用方应退回 inpaint_mask。
    """
    if img is None or img.isNull() or mask is None:
        return None
    arr = matting.qimage_to_bgra(img)      # 独立副本，不改原图
    h, w = arr.shape[:2]
    if h < 2 or w < 2:
        return None
    m = _mask_u8(mask, h, w)
    if m is None:
        return None
    hit = int(np.count_nonzero(m))
    if hit == 0 or hit >= h * w:
        return None
    y0, y1, x0, x1 = _roi_box(m, _UNBLEND_PAD)
    bgr = np.ascontiguousarray(arr[y0:y1, x0:x1, :3]).astype(np.float32) / 255.0
    mr0 = np.ascontiguousarray(m[y0:y1, x0:x1] > 0)
    # VA55.4：涂抹常会漏掉笔画尖端 1~2px，写回范围外扩 _OUT_GROW px
    ko = cv2.getStructuringElement(cv2.MORPH_ELLIPSE,
                                   (2 * _OUT_GROW + 1, 2 * _OUT_GROW + 1))
    mr = np.ascontiguousarray(cv2.dilate(mr0.astype(np.uint8), ko) > 0)
    try:
        res = _unblend_roi(bgr, mr0, m_out=mr)
    except Exception:
        return None
    if res is None:
        return None
    out_roi, _a, _s = res
    out_arr = arr.copy()
    fixed = (np.clip(out_roi, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    sub = out_arr[y0:y1, x0:x1, :3]
    sub[mr] = fixed[mr]
    return matting.bgra_to_qimage(out_arr)


def remove_mask(img: QImage, mask: np.ndarray,
                method: str = "auto") -> tuple[QImage | None, str]:
    """修复画笔统一入口：返回 (结果图, 采用的方式)。

    method:
      - "auto"（默认）：复杂文字/纹理背景走本机 LaMa AI 修补；
        纯色/渐变/均匀双色边界优先水印反解 unblend，不适用时退回 inpaint
      - "ai"：强制本机 LaMa AI 修补（失败退回 inpaint）
      - "unblend"：仅水印反解
      - "telea" / "ns"：直接按对应算法 inpaint
    采用的方式为 "ai" / "unblend" / "inpaint"；失败返回 (None, "")。
    """
    if img is None or img.isNull() or mask is None:
        return None, ""
    m = str(method or "auto").lower()
    if m in ("ai", "lama"):
        try:
            import ai_inpaint
            res = ai_inpaint.remove_mask_ai(img, mask)
            if res is not None:
                return res
        except Exception:
            pass
        out = inpaint_mask(img, mask, "telea")
        return (out, "inpaint") if out is not None else (None, "")
    if m == "auto":
        try:
            import ai_inpaint
            bgr = matting.qimage_to_bgra(img)[..., :3][..., ::-1]
            if ai_inpaint.should_use_ai(bgr, mask):
                res = ai_inpaint.remove_mask_ai(img, mask)
                if res is not None:
                    return res
        except Exception:
            pass
        out = unblend_mask(img, mask)
        if out is not None:
            return out, "unblend"
        m = "telea"
    elif m == "unblend":
        out = unblend_mask(img, mask)
        return (out, "unblend") if out is not None else (None, "")
    im_method = m if m in INPAINT_METHODS else "telea"
    out = inpaint_mask(img, mask, im_method)
    if out is None:
        return None, ""
    return out, "inpaint"

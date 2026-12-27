# -*- coding: utf-8 -*-
"""VA56.0-AI：本机 LaMa 生成式修补（去水印 / 复杂纹理背景）。

模型：OpenCV opencv_zoo 量化版 inpainting_lama_2025jan.onnx（约 92MB，Apache-2.0）。
来源：https://huggingface.co/opencv/inpainting_lama
运行：onnxruntime CPU，无需联网，截图不上传。

与 VA55.4 反解的关系：
  - 纯色/渐变/均匀双色边界：VA55.4 反解更准且快（~0.1s）；
  - 带文字/表格/纹理的截图：反解依赖平滑背景，会把字和线条抹糊；
    LaMa 能按周围纹理生成补全，明显更清晰（CPU 约 15~22s）。
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

import cv2
import numpy as np

_SIZE = 512
_MODEL_NAME = "lama_inpaint.onnx"
_lock = threading.Lock()
_sess = None
_sess_failed = False


def model_path() -> Path:
    """兼容源码运行与 PyInstaller 冻结包。"""
    here = Path(__file__).resolve().parent / "assets" / _MODEL_NAME
    if here.is_file():
        return here
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        p = Path(meipass) / "assets" / _MODEL_NAME
        if p.is_file():
            return p
    return here


def _get_session():
    global _sess, _sess_failed
    if _sess is not None or _sess_failed:
        return _sess
    with _lock:
        if _sess is not None or _sess_failed:
            return _sess
        p = model_path()
        if not p.is_file():
            _sess_failed = True
            return None
        try:
            import onnxruntime as ort
            ort.set_default_logger_severity(3)  # 量化模型的 initializer 清理警告刷屏
            _sess = ort.InferenceSession(str(p), providers=["CPUExecutionProvider"])
            return _sess
        except Exception:
            _sess_failed = True
            return None


def model_available() -> bool:
    return model_path().is_file()


def is_loaded() -> bool:
    return _sess is not None


def inpaint_bgr(bgr_u8: np.ndarray, mask: np.ndarray) -> np.ndarray | None:
    """对 BGR uint8 图像中 mask>0 的区域做 LaMa 修补，mask 外严格不变。

    预处理遵循 OpenCV opencv_zoo 官方 demo：整图缩放到 512×512、
    image=BGR/255、mask=0/1，输出为 0~255 的 BGR，再缩回原尺寸。
    """
    if bgr_u8 is None or bgr_u8.ndim != 3 or bgr_u8.shape[2] != 3:
        return None
    m = (mask > 0).astype(np.uint8) * 255
    if not m.any():
        return bgr_u8.copy()
    sess = _get_session()
    if sess is None:
        return None
    h, w = bgr_u8.shape[:2]
    im = cv2.resize(bgr_u8, (_SIZE, _SIZE), interpolation=cv2.INTER_LINEAR)
    mk = cv2.resize(m, (_SIZE, _SIZE), interpolation=cv2.INTER_NEAREST)
    x = np.transpose(im.astype(np.float32) / 255.0, (2, 0, 1))[None]
    y = mk[None, None].astype(np.float32) / 255.0
    ins = sess.get_inputs()
    outs = sess.get_outputs()
    pred = sess.run([outs[0].name], {ins[0].name: x, ins[1].name: y})[0][0]
    pred = np.transpose(np.clip(pred, 0.0, 255.0), (1, 2, 0))
    back = cv2.resize(pred, (w, h), interpolation=cv2.INTER_LINEAR)
    out = bgr_u8.copy()
    sel = mask > 0
    out[sel] = np.clip(back[sel] + 0.5, 0, 255).astype(np.uint8)
    return out


def should_use_ai(bgr: np.ndarray, mask: np.ndarray) -> bool:
    """判断涂抹区外围是否有「带方向结构的纹理」（文字/表格/图案）。

    只满足高频能量还不够：随机噪点色块的高频能量也高，但反解/平滑背景更准。
    增加梯度方向集中度（8 个方向 bin 的最大占比）区分：
      实测（环带梯度 >0.03 的方向集中度）：
      黑/黄纯色 p50=0.012 / conc=0.19，噪点色块 p50=0.025 / conc=0.15，
      文字表格截图 p50=0.092 / conc=0.68，细线表格 p50=0.061 / conc=0.45。
      只有能量与方向性都达标才走 AI。
    """
    if not model_available():
        return False
    m = (mask > 0).astype(np.uint8) * 255
    if not m.any():
        return False
    luma = (0.114 * bgr[..., 0] + 0.587 * bgr[..., 1] + 0.299 * bgr[..., 2]).astype(np.float32) / 255.0
    hp = luma - cv2.GaussianBlur(luma, (0, 0), 1.5)
    rms = np.sqrt(cv2.GaussianBlur(hp * hp, (0, 0), 8.0))
    k17 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (17, 17))
    ring = (cv2.dilate(m, k17) > 0) & (m == 0)
    if int(ring.sum()) < 50:
        return False
    p50 = float(np.percentile(rms[ring], 50))
    if p50 <= 0.045:
        return False
    gx = cv2.Sobel(luma, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(luma, cv2.CV_32F, 0, 1, ksize=3)
    mag = np.sqrt(gx * gx + gy * gy)
    ang = np.arctan2(gy, gx)
    strong = ring & (mag > 0.03)
    if int(strong.sum()) < 100:
        return False
    hist, _ = np.histogram(ang[strong], bins=8, range=(-np.pi, np.pi))
    conc = float(hist.max() / max(hist.sum(), 1))
    return conc > 0.35


def remove_mask_ai(img, mask: np.ndarray, out_grow: int = 2):
    """QImage + 涂抹掩码 → (QImage, 'ai')；不适用返回 None。"""
    import matting
    import retouch

    if img is None or img.isNull() or mask is None:
        return None
    arr = matting.qimage_to_bgra(img)
    h, w = arr.shape[:2]
    mu8 = retouch._mask_u8(mask, h, w)
    if mu8 is None:
        return None
    m0 = mu8 > 0
    if not m0.any() or int(m0.sum()) >= h * w:
        return None
    # 写回略外扩，覆盖用户涂抹边缘漏掉的 1~2px 抗锯齿/笔画尖端
    mo = m0
    if out_grow > 0:
        ko = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2 * out_grow + 1, 2 * out_grow + 1))
        mo = cv2.dilate(m0.astype(np.uint8), ko) > 0
    y0, y1, x0, x1 = retouch._roi_box(mo, 32)
    roi_bgr = arr[y0:y1, x0:x1, :3][..., ::-1].copy()
    roi_m = mo[y0:y1, x0:x1]
    fixed = inpaint_bgr(roi_bgr, roi_m)
    if fixed is None:
        return None
    out = arr.copy()
    out[y0:y1, x0:x1, :3] = fixed[..., ::-1]
    return matting.bgra_to_qimage(out), "ai"

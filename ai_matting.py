# -*- coding: utf-8 -*-
"""ai_matting.py —— VA54.2 本机 AI 抠图（u2netp ONNX，完全离线）。

随包内置 `assets/u2netp.onnx`（约 4.4MB，U²-Net 轻量版），用 onnxruntime
在 CPU 上推理：首次调用加载模型（~0.5s），之后单张 320×320 推理通常在
1 秒内。不联网、不上传图片。

返回的 soft 是 0~255 的连续 alpha（发丝等半透明边缘保留渐变），preview
是二值化选区（0/255）用于画布高亮与笔刷编辑。
"""
from __future__ import annotations

import os
import sys
import threading

import cv2
import numpy as np
from PySide6.QtGui import QImage

MODEL_NAME = "u2netp.onnx"
INPUT_SIZE = 320

_session = None
_session_failed = False
_lock = threading.Lock()

# U²-Net 官方预处理的均值 / 标准差（RGB 顺序）
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def model_path() -> str | None:
    """模型路径：打包后取 _MEIPASS/assets，开发态取脚本同目录 assets。"""
    here = os.path.dirname(os.path.abspath(__file__))
    cands = []
    base = getattr(sys, "_MEIPASS", None)
    if base:
        cands.append(os.path.join(base, "assets", MODEL_NAME))
    cands.append(os.path.join(here, "assets", MODEL_NAME))
    for path in cands:
        if os.path.isfile(path):
            return path
    return None


def available() -> bool:
    """模型文件是否存在（不存在时由调用方退回 GrabCut）。"""
    return model_path() is not None


def _get_session():
    """惰性加载并缓存 onnxruntime 会话（线程安全，失败只试一次）。"""
    global _session, _session_failed
    with _lock:
        if _session is not None or _session_failed:
            return _session
        path = model_path()
        if path is None:
            _session_failed = True
            return None
        try:
            import onnxruntime as ort
            opts = ort.SessionOptions()
            opts.log_severity_level = 3
            opts.intra_op_num_threads = min(4, os.cpu_count() or 4)
            _session = ort.InferenceSession(
                path, sess_options=opts,
                providers=["CPUExecutionProvider"])
        except Exception:
            _session = None
            _session_failed = True
        return _session


def _to_rgb_array(img: QImage) -> np.ndarray:
    """QImage -> RGB uint8 数组（ARGB32 在内存里是 B,G,R,A）。"""
    src = img if img.format() == QImage.Format_ARGB32 else img.convertToFormat(
        QImage.Format_ARGB32)
    arr = np.frombuffer(src.bits(), dtype=np.uint8).reshape(
        src.height(), src.width(), 4)
    return arr[:, :, 2::-1].copy()     # BGR -> RGB


def segment(img: QImage):
    """AI 分割主体：返回 (soft, preview)，都按原图尺寸。

    soft 为 0~255 连续 alpha；preview 为 0/255 二值选区。
    模型缺失 / 推理失败返回 None。
    """
    session = _get_session()
    if session is None:
        return None
    h, w = img.height(), img.width()
    if h < 8 or w < 8:
        return None
    rgb = _to_rgb_array(img)
    small = cv2.resize(rgb, (INPUT_SIZE, INPUT_SIZE),
                       interpolation=cv2.INTER_LINEAR)
    x = small.astype(np.float32) / 255.0
    x = (x - _MEAN) / _STD
    x = np.transpose(x, (2, 0, 1))[None, ...]      # HWC -> 1,C,H,W
    try:
        outs = session.run(None, {session.get_inputs()[0].name: x})
    except Exception:
        return None
    pred = np.asarray(outs[0])[0, 0]               # d0：融合后的显著图
    lo, hi = float(pred.min()), float(pred.max())
    if hi - lo < 1e-6:
        return None
    pred = (pred - lo) / (hi - lo)
    soft = cv2.resize(pred, (w, h), interpolation=cv2.INTER_LINEAR)
    soft = np.clip(soft * 255.0, 0, 255).astype(np.uint8)
    preview = np.where(soft >= 128, 255, 0).astype(np.uint8)
    return soft, preview

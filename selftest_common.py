# -*- coding: utf-8 -*-
"""selftest_common.py —— 离屏自测公共环境：导入、结果记录与测试工具。

环境变量（offscreen 渲染 / 固定简体中文）必须在导入 PySide6 之前设置，
所有测试模块都通过本模块取得 Qt 名称与 record / make_image / mouse_event。
"""
from __future__ import annotations

import os
import sys

# 离屏渲染：必须在创建 QApplication 之前设置
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
# 自测固定用简体中文跑（部分断言按中文菜单名查找），且不会写真实配置
os.environ.setdefault("SNAPTOOL_LANG", "zh_CN")

from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QColor, QImage, QMouseEvent, QPainter
from PySide6.QtWidgets import QApplication

from snapeditor import Overlay, Shape, TOOLS, toolbar_icon
from snap_editor import Canvas, EditorWindow


PASS, FAIL = "PASS", "FAIL"
results: list[tuple[str, str, str]] = []

__all__ = [
    "os", "sys", "QEvent", "QPoint", "QRect", "Qt", "QColor", "QImage",
    "QMouseEvent", "QPainter", "QApplication", "Overlay", "Shape", "TOOLS",
    "toolbar_icon", "Canvas", "EditorWindow", "PASS", "FAIL", "results",
    "record", "make_image", "mouse_event", "tabs_current", "read_source",
]

# 源码拆分后的“逻辑源码”：主文件 + 拆出的子模块。
# 自测里检查源码文本（接线 / 文案 / 结构）时应读这里，而不是单个 .py 文件。
_SOURCE_GROUPS = {
    "snapeditor.py": ("snapeditor.py", "snap_geom.py", "snap_icons.py", "snap_shapes.py"),
    "snap_editor.py": ("snap_editor.py", "canvas_geom.py", "canvas_matte.py",
                       "canvas_heal.py", "canvas_ocr.py"),
}


def read_source(name: str) -> str:
    """读取模块源码；对已拆分的大文件返回主文件与各子模块的合并文本。"""
    from pathlib import Path

    root = Path(__file__).resolve().parent
    parts = _SOURCE_GROUPS.get(name, (name,))
    return "\n".join((root / p).read_text(encoding="utf-8") for p in parts)


def record(name: str, ok: bool, detail: str = "") -> bool:
    results.append((name, PASS if ok else FAIL, detail))
    print(f"[{PASS if ok else FAIL}] {name}  {detail}")
    return ok


# ---------------------------------------------------------------------------
# 工具：造一张纯色测试图 + 合成鼠标事件
# ---------------------------------------------------------------------------
def make_image(w: int, h: int, color=(120, 160, 220)) -> QImage:
    img = QImage(w, h, QImage.Format_RGB32)
    img.fill(QColor(*color))
    return img


def mouse_event(typ: QEvent.Type, widget, ip: QPoint) -> QMouseEvent:
    """在 widget 上造一个落点为图像坐标 ip 的鼠标事件（屏幕坐标经 _to_screen 反算）。"""
    sp = widget._to_screen(ip)
    pf = QPoint(sp.x(), sp.y())
    return QMouseEvent(typ, pf, pf, Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)


def tabs_current(dialog) -> int:
    """取关于窗口当前 Tab 序号。"""
    from PySide6.QtWidgets import QTabWidget

    tabs = dialog.findChild(QTabWidget, "aboutTabs")
    return tabs.currentIndex() if tabs is not None else -1

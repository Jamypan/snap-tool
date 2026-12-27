# -*- coding: utf-8 -*-
"""
snapeditor.py —— 截图遮罩层、标注绘制、浮动工具条。

对外只暴露 Overlay：把它 show() 出来即可交互，用户完成/取消时发信号。
"""
from __future__ import annotations

import time
from collections.abc import Iterable

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, Qt, QSize, QTimer, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMenu,
    QPlainTextEdit,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from i18n import LANG, t
from clipboard_image import put_text
from lic_gate import require_pro
from ui_theme import (
    FONT_QSS,
    INK2,
    LINE,
    ORANGE,
    SOFT,
    IconButton,
)

# ---------------------------------------------------------------------------
# 以下纯函数层已拆到独立模块（几何/图标/渲染），这里重新导出，
# 外部继续 from snapeditor import ... 不受影响。
# ---------------------------------------------------------------------------
from snap_geom import (
    DIM_ALPHA,
    BORDER_COLOR,
    BORDER_SOFT,
    HANDLE_SIZE,
    HANDLE_HIT,
    MIN_SELECT,
    ARROW_HANDLE_R,
    ARROW_HANDLE_HIT,
    ARROW_MIN_LEN,
    DEFAULT_PEN,
    PEN_WIDTH,
    FONT_SIZE,
    REPAINT_INTERVAL_MS,
    SHAPE_HANDLE_R,  # noqa: F401  仅重导出
    SHAPE_HANDLE_HIT,  # noqa: F401  仅重导出
    SHAPE_MIN_SIZE,  # noqa: F401  仅重导出
    SHAPE_CORNERS,  # noqa: F401  仅重导出
    ROTATABLE_KINDS,
    ROTATE_HANDLE_DIST,
    ROTATE_HANDLE_R,  # noqa: F401  仅重导出
    ROTATE_HANDLE_HIT,
    TEXT_BG_RADIUS,  # noqa: F401  仅重导出
    _ROTATE_CURSOR,  # noqa: F401  仅重导出
    rotate_cursor,
    ROTATE_SNAP_STEP,  # noqa: F401  仅重导出
    shape_corner_points,  # noqa: F401  仅重导出
    shape_hit_corner,  # noqa: F401  仅重导出
    shape_resize_rect,
    shape_corner_cursor,
    paint_shape_corner_handles,
    normalize_angle,
    shape_angle,
    shape_text_box,
    shape_rotate_rect,
    shape_rotate_center,
    rotation_transform_about,  # noqa: F401  仅重导出
    rotate_point_about,  # noqa: F401  仅重导出
    unrotate_point_about,
    shape_rotation_transform,
    shape_rotate_point,  # noqa: F401  仅重导出
    shape_unrotate_point,
    shape_rotated_bbox,  # noqa: F401  仅重导出
    shape_rotated_corners,
    shape_hit_rotated_corner,
    shape_rotate_handle_point,
    shape_hit_rotate_handle,  # noqa: F401  仅重导出
    rotate_angle_from_drag,
    paint_shape_rotate_handle,
)
from snap_icons import (
    _ICON_SIZE,  # noqa: F401  仅重导出
    _ICON_INK,  # noqa: F401  仅重导出
    _icon_pen,  # noqa: F401  仅重导出
    _arrow_at,  # noqa: F401  仅重导出
    _ROT_ARROW_SIZE,  # noqa: F401  仅重导出
    _ROT_ARROW_WING,  # noqa: F401  仅重导出
    _arc_arrow,  # noqa: F401  仅重导出
    _draw_mirror_icon,  # noqa: F401  仅重导出
    _draw_pro_dot,  # noqa: F401  仅重导出
    _draw_drop_caret,  # noqa: F401  仅重导出
    _draw_icon,  # noqa: F401  仅重导出
    _ICONS,  # noqa: F401  仅重导出
    _icon_pixmap,  # noqa: F401  仅重导出
    toolbar_icon,
)
from snap_shapes import (
    Shape,
    poly_ring_bounds,  # noqa: F401  仅重导出
    poly_next_vertex,  # noqa: F401  仅重导出
    poly_prev_vertex,  # noqa: F401  仅重导出
    polygon_path,  # noqa: F401  仅重导出
    shape_outline_path,  # noqa: F401  仅重导出
    _pixelated,  # noqa: F401  仅重导出
    LINE_STYLES,  # noqa: F401  仅重导出
    _make_pen,  # noqa: F401  仅重导出
    _unit_dir,  # noqa: F401  仅重导出
    _path_arclengths,  # noqa: F401  仅重导出
    _point_at_arclen,  # noqa: F401  仅重导出
    _pen_tangent,  # noqa: F401  仅重导出
    effective_barb,  # noqa: F401  仅重导出
    _arrow_head,  # noqa: F401  仅重导出
    _stroke_seg,  # noqa: F401  仅重导出
    _draw_line_arrows,  # noqa: F401  仅重导出
    PEN_SMOOTH_LEVELS,  # noqa: F401  仅重导出
    PEN_SMOOTH_LABELS,  # noqa: F401  仅重导出
    PEN_SMOOTH_RADIUS,  # noqa: F401  仅重导出
    PEN_SMOOTH_DEFAULT,  # noqa: F401  仅重导出
    _pen_smooth,  # noqa: F401  仅重导出
    PEN_ARROW_BITE,  # noqa: F401  仅重导出
    PEN_ARROW_BARB,  # noqa: F401  仅重导出
    get_pen_smooth,  # noqa: F401  仅重导出
    set_pen_smooth,  # noqa: F401  仅重导出
    pen_smooth_min_step,
    _moving_average,  # noqa: F401  仅重导出
    _smooth_polyline,  # noqa: F401  仅重导出
    _draw_pen_arrows,  # noqa: F401  仅重导出
    draw_shape,
    _draw_shape_raw,  # noqa: F401  仅重导出
    PRESET_COLORS,
    _text_edit_color,
    LINE_EDIT_INNER_MARGIN,  # noqa: F401  仅重导出
    text_edit_baseline_offset,
)

TOOLS = [
    ("rect", "矩形"),
    ("ellipse", "椭圆"),
    ("polygon", "多边形"),          # VA54：基础绘制工具
    ("arrow", "箭头"),
    ("line", "直线"),
    ("pen", "画笔"),
    ("mosaic", "马赛克"),
    ("text", "文字"),
]

# VA54：高级功能工具（金色图标 + 右下小圆点）。只在窗口编辑器 Dock 里出现。
PRO_TOOLS = [
    ("clip", "形状裁剪"),
    ("matte", "智能抠图"),
    ("heal", "修复画笔"),          # VA55.0：涂抹水印/杂物后 cv2.inpaint 修复
]

# VA55.0/VA55.1 修复画笔的界面文案 key（同时作为 i18n 词条键，须与 i18n_data 一致）
HEAL_HINT = "用画笔涂抹要去掉的水印或杂物；白色半透明水印会自动还原底层画面，红色区域会被处理。"
HEAL_MSG_EMPTY = "请先涂抹要去掉的水印或杂物。"
HEAL_MSG_OK = "已修复。若效果不理想，按 Ctrl+Z 撤销后缩小涂抹范围重试。"
HEAL_MSG_LARGE = "涂抹范围过大，修复效果可能不理想；建议撤销后缩小涂抹范围重试。"
HEAL_MSG_FAIL = "修复失败：请缩小涂抹范围后重试。"
HEAL_MSG_CLEARED = "已清除涂抹。"
HEAL_MSG_UNBLEND = "已还原水印下方的画面。若仍有残留，按 Ctrl+Z 撤销后缩小涂抹范围重试。"
HEAL_MSG_AI_RUNNING = "AI 正在修补纹理区域，请稍候（本机离线运行，约需 10~20 秒）…"
HEAL_MSG_AI = "已用 AI 修复（本机运行）。若仍有残留，按 Ctrl+Z 撤销后缩小涂抹范围重试。"

# 封闭区域工具：裁剪要用到的形状种类
CLOSED_TOOLS = ("rect", "ellipse", "polygon")

# 整图变换的 4 个命令按钮标签（窗口化编辑器工具栏用；截屏遮罩里隐藏，
# 因为旋转/镜像只作用于「已进入程序窗口」的整张截图）。
TRANSFORM_ACTIONS = ("顺旋", "逆旋", "左右", "上下")


class StylePanel(QWidget):
    """浮动样式面板。

    根据「当前选中标注的类型」动态显示相关控件：
      - 所有标注：颜色、线宽、线型
      - 封闭图形（rect/ellipse）：额外有填充色 + 填充透明度滑块
      - 文字（text）：额外有字号、背景色 + 背景透明度滑块、背景边框
        （启用开关、边框颜色含 ∅ 透明、独立线宽与线型）

    参数修改后实时通过 style_changed 信号通知宿主，宿主据此更新选中标注。
    """

    style_changed = Signal(dict)   # 携带 {key: value} 增量

    def __init__(self, parent: QWidget | None = None, show_pen_arrows: bool = False) -> None:
        # 作为 Overlay 的普通子控件（与 Toolbar 一致），确保稳定显示在遮罩上方。
        # 画笔端点箭头只有窗口化编辑器支持（遮罩现在不做标注），按需显示。
        super().__init__(parent)
        self._show_pen_arrows = show_pen_arrows
        self._fill_rgb = "#0a84ff"       # 填充色 RGB（alpha 由滑块单独控制）
        self._bg_rgb = "#000000"         # 文字背景色 RGB（alpha 由独立滑块控制）
        self._bg_border_rgb = "#000000"  # 文字背景边框色 RGB（默认不透明）
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        # 面板内默认用常规箭头光标（避免继承遮罩的十字光标），
        # 颜色块等按钮单独设为手型。
        self.setCursor(Qt.ArrowCursor)

        from PySide6.QtWidgets import (
            QHBoxLayout,
            QLabel,
            QPushButton,
            QSlider,
            QVBoxLayout,
            QCheckBox,
            QComboBox,
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        # --- 线条颜色（所有标注通用）---
        self._line_key = "颜色"
        self._line_label = QLabel(t("颜色"))
        root.addWidget(self._line_label)
        self._color_grid = QHBoxLayout()
        self._color_grid.setSpacing(4)
        self._color_btns: list[QPushButton] = []
        for c in PRESET_COLORS:
            b = QPushButton()
            b.setFixedSize(21, 21)
            b.setProperty("color", c)
            b.setStyleSheet(
                f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
            )
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _=False, col=c: self._emit("color", col))
            self._color_grid.addWidget(b)
            self._color_btns.append(b)
        # 透明线条：#AARRGGBB 中 alpha=0，画出来即无边框 / 无线条
        self._transparent_btn = QPushButton("\u2205")
        self._transparent_btn.setFixedSize(21, 21)
        self._transparent_btn.setProperty("color", "#00000000")
        self._transparent_btn.setToolTip(t("透明（无边框）"))
        self._transparent_btn.setCursor(Qt.PointingHandCursor)
        self._transparent_btn.setFocusPolicy(Qt.NoFocus)
        self._transparent_btn.clicked.connect(
            lambda _=False: self._pro_emit("color", "#00000000")
        )
        self._color_grid.addWidget(self._transparent_btn)
        root.addLayout(self._color_grid)

        self._custom_btn = QPushButton(t("自定义颜色…"))
        self._custom_btn.setCursor(Qt.PointingHandCursor)
        self._custom_btn.setFocusPolicy(Qt.NoFocus)
        self._custom_btn.clicked.connect(self._pick_custom)
        root.addWidget(self._custom_btn)

        # --- 线宽（所有标注通用）---
        self._width_label = QLabel(t("线宽"))
        root.addWidget(self._width_label)
        self._width_slider = QSlider(Qt.Horizontal)
        self._width_slider.setRange(1, 20)
        self._width_slider.setValue(PEN_WIDTH)
        self._width_slider.setFocusPolicy(Qt.NoFocus)
        self._width_slider.valueChanged.connect(
            lambda v: self._emit("width", int(v))
        )
        root.addWidget(self._width_slider)

        # --- 线型（所有标注通用）---
        self._line_style_keys = (("solid", "实线"), ("dash", "虚线"), ("dot", "点线"))
        self._line_style_label = QLabel(t("线型"))
        root.addWidget(self._line_style_label)
        self._line_style_combo = QComboBox()
        self._line_style_combo.setFocusPolicy(Qt.NoFocus)
        for key, name in self._line_style_keys:
            self._line_style_combo.addItem(t(name), key)
        self._line_style_combo.currentIndexChanged.connect(
            lambda i: self._emit(
                "line_style", self._line_style_combo.itemData(i)
            )
        )
        root.addWidget(self._line_style_combo)

        # --- 填充色（封闭图形）---
        self._fill_label = QLabel(t("填充色"))
        root.addWidget(self._fill_label)
        self._fill_row = QHBoxLayout()
        self._fill_check = QCheckBox(t("启用"))
        self._fill_check.setFocusPolicy(Qt.NoFocus)
        self._fill_check.toggled.connect(self._on_fill_toggle)
        self._fill_row.addWidget(self._fill_check)
        root.addLayout(self._fill_row)
        self._fill_grid = QHBoxLayout()
        self._fill_grid.setSpacing(4)
        self._fill_btns = self._make_preset_color_buttons("fill_color")
        for b in self._fill_btns:
            self._fill_grid.addWidget(b)
        root.addLayout(self._fill_grid)
        self._fill_alpha_label = QLabel(t("填充透明度"))
        root.addWidget(self._fill_alpha_label)
        self._fill_alpha_slider = QSlider(Qt.Horizontal)
        self._fill_alpha_slider.setRange(0, 100)
        self._fill_alpha_slider.setValue(50)       # 先设值再连信号，避免构造期误 emit
        self._fill_alpha_slider.setFocusPolicy(Qt.NoFocus)
        self._fill_alpha_slider.setEnabled(False)  # 未启用填充时置灰
        self._fill_alpha_slider.valueChanged.connect(self._on_fill_alpha)
        root.addWidget(self._fill_alpha_slider)

        # --- 字号（文字）---
        self._size_label = QLabel(t("字号"))
        root.addWidget(self._size_label)
        self._size_slider = QSlider(Qt.Horizontal)
        self._size_slider.setRange(10, 72)
        self._size_slider.setValue(FONT_SIZE)
        self._size_slider.setFocusPolicy(Qt.NoFocus)
        self._size_slider.valueChanged.connect(
            lambda v: self._emit("font_size", int(v))
        )
        root.addWidget(self._size_slider)

        # --- 加粗（文字）---
        self._bold_check = QCheckBox(t("加粗"))
        self._bold_check.setFocusPolicy(Qt.NoFocus)
        self._bold_check.toggled.connect(lambda on: self._emit("bold", on))
        root.addWidget(self._bold_check)

        # v44：旋转角度工具条彻底移除。旧版本这里建了一个没有 parent 的
        # QWidget（_angle_box），set_shape() 里 setVisible(True) 后会变成一个
        # 带系统标题栏的独立小窗（蓝色滑块 + 0°），画矩形/椭圆/文字时弹出。
        # 旋转仍可用——拖图形上的旋转柄，或用菜单的 90° 步进。

        # --- 文字背景色（文字）---
        # 与封闭图形的「填充色」用同一套交互：预设色块 + 独立透明度滑块，
        # 两者的颜色 / 透明度各自记忆，互不影响。
        self._bg_label = QLabel(t("文字背景色"))
        root.addWidget(self._bg_label)
        self._bg_row = QHBoxLayout()
        self._bg_check = QCheckBox(t("启用"))
        self._bg_check.setFocusPolicy(Qt.NoFocus)
        self._bg_check.toggled.connect(self._on_bg_toggle)
        self._bg_row.addWidget(self._bg_check)
        root.addLayout(self._bg_row)
        self._bg_grid = QHBoxLayout()
        self._bg_grid.setSpacing(4)
        self._bg_btns = self._make_preset_color_buttons("bg_color")
        for b in self._bg_btns:
            self._bg_grid.addWidget(b)
        root.addLayout(self._bg_grid)
        self._bg_alpha_label = QLabel(t("背景透明度"))
        root.addWidget(self._bg_alpha_label)
        self._bg_alpha_slider = QSlider(Qt.Horizontal)
        self._bg_alpha_slider.setRange(0, 100)
        self._bg_alpha_slider.setValue(50)
        self._bg_alpha_slider.setFocusPolicy(Qt.NoFocus)
        self._bg_alpha_slider.setEnabled(False)
        self._bg_alpha_slider.valueChanged.connect(self._on_bg_alpha)
        root.addWidget(self._bg_alpha_slider)

        # --- 文字背景边框（文字）---
        self._bg_border_label = QLabel(t("文字背景边框"))
        root.addWidget(self._bg_border_label)
        self._bg_border_check = QCheckBox(t("启用边框"))
        self._bg_border_check.setFocusPolicy(Qt.NoFocus)
        self._bg_border_check.toggled.connect(self._on_bg_border_toggle)
        root.addWidget(self._bg_border_check)
        self._bg_border_color_label = QLabel(t("边框颜色"))
        root.addWidget(self._bg_border_color_label)
        self._bg_border_grid = QHBoxLayout()
        self._bg_border_grid.setSpacing(4)
        self._bg_border_btns = self._make_preset_color_buttons("bg_border_color")
        for b in self._bg_border_btns:
            self._bg_border_grid.addWidget(b)
        # 边框色专属「∅ 透明」：与顶部文字颜色的透明按钮互不干扰
        self._bg_border_transparent_btn = QPushButton("\u2205")
        self._bg_border_transparent_btn.setFixedSize(22, 22)
        self._bg_border_transparent_btn.setProperty("color", "#00000000")
        self._bg_border_transparent_btn.setToolTip(t("透明（无边框）"))
        self._bg_border_transparent_btn.setCursor(Qt.PointingHandCursor)
        self._bg_border_transparent_btn.setFocusPolicy(Qt.NoFocus)
        self._bg_border_transparent_btn.clicked.connect(
            lambda _=False: self._pro_emit("bg_border_color", "#00000000")
        )
        self._bg_border_grid.addWidget(self._bg_border_transparent_btn)
        root.addLayout(self._bg_border_grid)
        self._bg_border_width_label = QLabel(t("边框线宽"))
        root.addWidget(self._bg_border_width_label)
        self._bg_border_width_slider = QSlider(Qt.Horizontal)
        self._bg_border_width_slider.setRange(1, 20)
        self._bg_border_width_slider.setValue(2)
        self._bg_border_width_slider.setFocusPolicy(Qt.NoFocus)
        self._bg_border_width_slider.valueChanged.connect(
            lambda v: self._emit("bg_border_width", int(v))
        )
        root.addWidget(self._bg_border_width_slider)
        self._bg_border_style_label = QLabel(t("边框线型"))
        root.addWidget(self._bg_border_style_label)
        self._bg_border_style_combo = QComboBox()
        self._bg_border_style_combo.setFocusPolicy(Qt.NoFocus)
        for key, name in self._line_style_keys:
            self._bg_border_style_combo.addItem(t(name), key)
        self._bg_border_style_combo.currentIndexChanged.connect(
            lambda i: self._emit(
                "bg_border_style", self._bg_border_style_combo.itemData(i)
            )
        )
        root.addWidget(self._bg_border_style_combo)

        # --- 端点箭头（画笔 / 直线：选中时改当前线条；无选中时设新建默认）---
        self._pen_arrow_label = QLabel(t("端点箭头"))
        root.addWidget(self._pen_arrow_label)
        self._pen_arrow_start = QCheckBox(t("起点加箭头"))
        self._pen_arrow_start.setFocusPolicy(Qt.NoFocus)
        self._pen_arrow_start.toggled.connect(
            lambda on: self._pro_emit("pen_arrow_start", on)
        )
        root.addWidget(self._pen_arrow_start)
        self._pen_arrow_end = QCheckBox(t("终点加箭头"))
        self._pen_arrow_end.setFocusPolicy(Qt.NoFocus)
        self._pen_arrow_end.toggled.connect(
            lambda on: self._pro_emit("pen_arrow_end", on)
        )
        root.addWidget(self._pen_arrow_end)

        # ==================== VA54 三组新功能控件 ====================
        from PySide6.QtWidgets import QRadioButton

        def _section(text: str, pro: bool = False) -> QLabel:
            lab = QLabel(t(text) + ("  ·  " + t("高级") if pro else ""))
            lab.setObjectName("v54Section")
            root.addWidget(lab)
            return lab

        def _button(text: str, key: str, value, role: str = "") -> QPushButton:
            b = QPushButton(t(text))
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            if role:
                b.setProperty("role", role)
            b.clicked.connect(lambda _=False, k=key, v=value: self._emit(k, v))
            root.addWidget(b)
            return b

        def _slider(text: str, key: str, lo: int, hi: int, val: int):
            lab = QLabel(t(text))
            root.addWidget(lab)
            s = QSlider(Qt.Horizontal)
            s.setRange(lo, hi)
            s.setValue(val)
            s.setFocusPolicy(Qt.NoFocus)
            s.valueChanged.connect(lambda v, k=key: self._emit(k, int(v)))
            root.addWidget(s)
            return lab, s

        # --- 多边形 ---
        self._poly_section = _section("多边形")
        self._poly_node_label = QLabel(t("节点类型（选中点 A）"))
        root.addWidget(self._poly_node_label)
        self._poly_smooth_btn = _button("平滑", "poly_smooth", True, "active")
        self._poly_sharp_btn = _button("尖角", "poly_sharp", True, "active")
        self._poly_hint = QLabel(t("拖动锚点改位置 · 双击边转曲线，拖蓝色控制柄调曲率"))
        self._poly_hint.setWordWrap(True)
        root.addWidget(self._poly_hint)
        self._poly_all_curve_btn = _button("所有边转曲线", "poly_all_curve", True, "primary")
        self._poly_all_line_btn = _button("还原为直线", "poly_all_line", True)

        # --- 删除选中标注 ---
        # VA54：布尔运算入口已移到 Dock 的按钮组（多边形与裁剪之间），
        # 面板里不再保留第二入口。
        self._delete_btn = _button("删除标注", "delete_selected", True, "dark")

        # --- 形状裁剪 ---
        self._clip_section = _section("形状裁剪", pro=True)
        self._clip_shape_label = QLabel(t("裁剪依据"))
        root.addWidget(self._clip_shape_label)
        self._clip_shape_btns = {
            k: _button(name, "clip_tool", k, "active")
            for k, name in (("rect", "矩形"), ("ellipse", "椭圆"), ("polygon", "多边形"))
        }
        self._clip_hint = QLabel(t("先用矩形 / 椭圆 / 多边形画一个封闭区域，选中它后应用裁剪。"))
        self._clip_hint.setWordWrap(True)
        root.addWidget(self._clip_hint)
        self._clip_keep_label = QLabel(t("裁剪方式"))
        root.addWidget(self._clip_keep_label)
        self._clip_inside_rb = QRadioButton(t("保留内部（剪掉外部）"))
        self._clip_inside_rb.setFocusPolicy(Qt.NoFocus)
        self._clip_inside_rb.setChecked(True)
        self._clip_inside_rb.toggled.connect(
            lambda on: on and self._emit("clip_keep", True))
        root.addWidget(self._clip_inside_rb)
        self._clip_outside_rb = QRadioButton(t("保留外部（剪掉内部）"))
        self._clip_outside_rb.setFocusPolicy(Qt.NoFocus)
        self._clip_outside_rb.toggled.connect(
            lambda on: on and self._emit("clip_keep", False))
        root.addWidget(self._clip_outside_rb)
        self._clip_feather_label, self._clip_feather_slider = _slider(
            "边缘羽化", "clip_feather", 0, 20, 0)
        self._clip_apply_btn = _button("应用裁剪", "clip_apply", True, "primary")
        self._clip_undo_btn = _button("撤销裁剪", "clip_undo", True)
        self._clip_tip = QLabel(t("透明区保存为 PNG 时保留；另存 JPG 会自动填白。"))
        self._clip_tip.setWordWrap(True)
        root.addWidget(self._clip_tip)

        # --- 智能抠图 ---
        self._matte_section = _section("智能抠图", pro=True)
        self._matte_step1 = QLabel(t("第一步 · 识别主体"))
        root.addWidget(self._matte_step1)
        self._matte_hint = QLabel(t(
            "已用本机 AI 识别主体并高亮边缘（离线）。用笔刷在图上标记："
            "绿色补充进主体，红色从主体剔除，边画边更新。"))
        self._matte_hint.setWordWrap(True)
        root.addWidget(self._matte_hint)
        self._matte_redo_btn = _button("重新识别", "matte_redo", True, "active")
        # VA54.8：磁性套索——轮廓自动吸附到真实边界，再 AI/GrabCut 取优
        self._matte_guide_btn = _button("磁性套索辅助识别", "matte_guide", True, "active")
        self._matte_guide_hint = QLabel(t(
            "自动识别不准时，点此按钮后在主体边缘点一下定起点，移动鼠标"
            "轮廓会自动吸附；点错了按退格键撤销，点回起点即完成识别。"))
        self._matte_guide_hint.setWordWrap(True)
        root.addWidget(self._matte_guide_hint)
        self._matte_engine_label = QLabel("")
        self._matte_engine_label.setWordWrap(True)
        root.addWidget(self._matte_engine_label)
        # VA54.9：布尔后处理——识别范围偏大/偏小时，另画一圈取交集或并集
        self._matte_bool_label = QLabel(t("范围修正 · 若主体识别偏大或偏小，另画一圈修正："))
        self._matte_bool_label.setWordWrap(True)
        root.addWidget(self._matte_bool_label)
        self._matte_bool_intersect_btn = _button(
            "取交集·只留圈内", "matte_bool_intersect", True, "active")
        self._matte_bool_union_btn = _button(
            "取并集·补进圈内", "matte_bool_union", True, "active")
        self._matte_bool_hint = QLabel(t(
            "取交集：只保留识别结果与新圈重叠的部分，修掉多圈的背景；"
            "取并集：把新圈内的部分补进主体，补回漏掉的区域。画法同磁性套索。"))
        self._matte_bool_hint.setWordWrap(True)
        root.addWidget(self._matte_bool_hint)
        self._matte_keep_btn = _button("加入主体", "matte_brush", "keep", "active")
        self._matte_erase_btn = _button("从主体剔除", "matte_brush", "erase", "active")
        self._matte_size_label, self._matte_size_slider = _slider(
            "笔刷大小", "matte_size", 4, 80, 26)
        self._matte_auto_btn = _button("执行抠图", "matte_auto", True, "primary")
        self._matte_step2 = QLabel(t("第二步 · 手动修正"))
        root.addWidget(self._matte_step2)
        self._matte_opt_label = QLabel(t("边缘优化"))
        root.addWidget(self._matte_opt_label)
        self._matte_refine_btn = _button("细化边缘", "matte_refine", True, "active")
        self._matte_dewhite_btn = _button("去白边", "matte_dewhite", True, "active")
        self._matte_smooth_label, self._matte_smooth_slider = _slider(
            "边缘平滑", "matte_smooth", 0, 10, 3)
        self._matte_privacy = QLabel(t("抠图在本机完成，不联网、不上传图片。"))
        self._matte_privacy.setWordWrap(True)
        root.addWidget(self._matte_privacy)
        self._matte_done_btn = _button("完成抠图", "matte_done", True, "dark")

        # --- 修复画笔（VA55.0）---
        self._heal_section = _section("修复画笔", pro=True)
        self._heal_hint = QLabel(t(HEAL_HINT))
        self._heal_hint.setWordWrap(True)
        root.addWidget(self._heal_hint)
        self._heal_size_label, self._heal_size_slider = _slider(
            "涂抹大小", "heal_size", 4, 120, 28)
        self._heal_method_label = QLabel(t("修复算法"))
        root.addWidget(self._heal_method_label)
        self._heal_method_combo = QComboBox()
        self._heal_method_combo.setFocusPolicy(Qt.NoFocus)
        # VA56.0-AI：默认「自动」——纯色底走水印反解，文字/纹理底走本机 LaMa AI；
        # 也可手动选「AI 智能修补」强制使用 AI。
        self._heal_method_combo.addItem(t("自动"), "auto")
        self._heal_method_combo.addItem(t("AI 智能修补"), "ai")
        self._heal_method_combo.addItem("Telea", "telea")
        self._heal_method_combo.addItem("NS", "ns")
        self._heal_method_combo.currentIndexChanged.connect(
            lambda i: self._emit("heal_method", self._heal_method_combo.itemData(i)))
        root.addWidget(self._heal_method_combo)
        self._heal_apply_btn = _button("去除涂抹区域", "heal_apply", True, "primary")
        self._heal_clear_btn = _button("清除涂抹", "heal_clear", True)
        self._heal_tip = QLabel("")
        self._heal_tip.setWordWrap(True)
        root.addWidget(self._heal_tip)
        self._heal_status_key = ""

        # 按类型收集控件组，方便按需显隐
        self._shape_only = [
            self._fill_label, self._fill_check,
            self._fill_alpha_label, self._fill_alpha_slider,
        ] + self._fill_btns
        self._text_only = [
            self._size_label, self._size_slider,
            self._bold_check,
            self._bg_label, self._bg_check,
            self._bg_alpha_label, self._bg_alpha_slider,
            self._bg_border_label, self._bg_border_check,
            self._bg_border_color_label,
            self._bg_border_width_label, self._bg_border_width_slider,
            self._bg_border_style_label, self._bg_border_style_combo,
        ] + self._bg_btns + self._bg_border_btns + [self._bg_border_transparent_btn]
        # 边框未启用时收起细节控件（仍要服从 _text_only 的整体显隐）
        self._bg_border_detail = [
            self._bg_border_color_label,
            self._bg_border_width_label, self._bg_border_width_slider,
            self._bg_border_style_label, self._bg_border_style_combo,
        ] + self._bg_border_btns + [self._bg_border_transparent_btn]
        # 线宽/线型对文字无意义，仅在非文字时显示
        self._non_text = [
            self._width_label, self._width_slider,
            self._line_style_label, self._line_style_combo,
        ]
        self._pen_only = [
            self._pen_arrow_label,
            self._pen_arrow_start,
            self._pen_arrow_end,
        ]
        # VA54：三组新功能的显隐分组
        self._poly_only = [
            self._poly_section, self._poly_node_label, self._poly_smooth_btn,
            self._poly_sharp_btn, self._poly_hint,
            self._poly_all_curve_btn, self._poly_all_line_btn,
        ]
        self._clip_only = [
            self._clip_section, self._clip_shape_label, self._clip_hint,
            self._clip_keep_label, self._clip_inside_rb, self._clip_outside_rb,
            self._clip_feather_label, self._clip_feather_slider,
            self._clip_apply_btn, self._clip_undo_btn, self._clip_tip,
        ] + list(self._clip_shape_btns.values())
        self._matte_only = [
            self._matte_section, self._matte_step1, self._matte_hint,
            self._matte_redo_btn, self._matte_guide_btn,
            self._matte_guide_hint, self._matte_engine_label,
            self._matte_bool_label, self._matte_bool_intersect_btn,
            self._matte_bool_union_btn, self._matte_bool_hint,
            self._matte_keep_btn, self._matte_erase_btn,
            self._matte_size_label, self._matte_size_slider,
            self._matte_auto_btn,
            self._matte_step2,
            self._matte_opt_label, self._matte_refine_btn, self._matte_dewhite_btn,
            self._matte_smooth_label, self._matte_smooth_slider,
            self._matte_privacy, self._matte_done_btn,
        ]
        # VA55.0：修复画笔专属控件组
        self._heal_only = [
            self._heal_section, self._heal_hint,
            self._heal_size_label, self._heal_size_slider,
            self._heal_method_label, self._heal_method_combo,
            self._heal_apply_btn, self._heal_clear_btn, self._heal_tip,
        ]
        # 初始隐藏填充/背景色块（勾选「启用」后才显示）
        for b in self._fill_btns + self._bg_btns:
            b.setVisible(False)

        self.setObjectName("stylePanel")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setAttribute(Qt.WA_TranslucentBackground, False)
        self.setStyleSheet(
            """
            QLabel { color:#a39a90; font-size:10.5px; font-weight:700;
                letter-spacing:0.5px; background:transparent; padding-top:4px; }
            QLabel#angleValue, QLabel#valueLabel { color:#1c1c1e; font-size:11.5px;
                font-weight:600; letter-spacing:0; }
            QPushButton { color:#6b6660; background:#ffffff; border:1px solid #e9e4dc;
                border-radius:9px; padding:5px 10px; font-size:11.5px; }
            QPushButton:hover { background:#fbf8f3; border-color:#e0d8cc; }
            QPushButton[role="primary"] { background:#f97316; color:#ffffff;
                border:1px solid #f97316; font-weight:700; }
            QPushButton[role="primary"]:hover { background:#ea6a0c; }
            QPushButton[role="dark"] { background:#1c1c1e; color:#ffffff;
                border:1px solid #1c1c1e; font-weight:700; }
            QPushButton[role="active"] { background:#fff4e8; color:#f97316;
                border:1px solid #f4c99a; }
            QRadioButton { color:#6b6660; font-size:11px; spacing:6px; }
            QPushButton#v54IconBtn { padding:1px; border-radius:8px;
                background:#ffffff; border:1px solid #e9e4dc; }
            QPushButton#v54IconBtn:hover { background:#fbf8f3;
                border-color:#f4c99a; }
            QPushButton#v54IconBtn:checked { background:#fff4e8;
                border-color:#f4c99a; }
            QLabel#v54Section { color:#1c1c1e; font-size:12px; font-weight:800;
                letter-spacing:0; padding-top:8px; }
            QCheckBox { color:#6b6660; font-size:11.5px; spacing:7px; }
            QCheckBox::indicator { width:15px; height:15px; border-radius:5px;
                border:1px solid #d8d0c4; background:#ffffff; }
            QCheckBox::indicator:checked { background:#f97316; border-color:#f97316; }
            QComboBox { color:#1c1c1e; background:#ffffff; border:1px solid #e9e4dc;
                border-radius:9px; padding:4px 8px; font-size:11.5px; }
            QComboBox::drop-down { border:none; width:16px; }
            QComboBox QAbstractItemView { background:#ffffff; color:#1c1c1e;
                border:1px solid #e9e4dc; selection-background-color:#ffefe2;
                selection-color:#1c1c1e; outline:none; }
            QSlider::groove:horizontal { height:4px; background:#e8e2d9; border-radius:2px; }
            QSlider::handle:horizontal { width:12px; height:12px; margin:-5px 0;
                background:#ffffff; border:1px solid #e0d8cc; border-radius:6px; }
            QSlider::sub-page:horizontal { background:#f97316; border-radius:2px; }
            QSlider::sub-page:horizontal:disabled { background:#e8e2d9; }
            QSlider::handle:horizontal:disabled { border-color:#e8e2d9; }
            """
        )
        from ui_theme import apply_shadow as _apply_shadow

        _apply_shadow(self, blur=42, dy=14, alpha=44)
        LANG.changed.connect(self.retranslate_ui)

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(QColor("#fbfaf7"))
        p.drawRoundedRect(r, 18, 18)
        p.end()

    def retranslate_ui(self, _code: str = "") -> None:
        self._line_label.setText(t(self._line_key))
        self._custom_btn.setText(t("自定义颜色…"))
        self._width_label.setText(t("线宽"))
        self._line_style_label.setText(t("线型"))
        idx = self._line_style_combo.currentIndex()
        self._line_style_combo.blockSignals(True)
        for i, (_key, name) in enumerate(self._line_style_keys):
            self._line_style_combo.setItemText(i, t(name))
        self._line_style_combo.blockSignals(False)
        self._line_style_combo.setCurrentIndex(idx)
        self._fill_label.setText(t("填充色"))
        self._fill_check.setText(t("启用"))
        self._transparent_btn.setToolTip(t("透明（无边框）"))
        self._fill_alpha_label.setText(t("填充透明度"))
        self._size_label.setText(t("字号"))
        self._bold_check.setText(t("加粗"))
        self._bg_label.setText(t("文字背景色"))
        self._bg_check.setText(t("启用"))
        self._bg_alpha_label.setText(t("背景透明度"))
        self._bg_border_label.setText(t("文字背景边框"))
        self._bg_border_check.setText(t("启用边框"))
        self._bg_border_color_label.setText(t("边框颜色"))
        self._bg_border_transparent_btn.setToolTip(t("透明（无边框）"))
        self._bg_border_width_label.setText(t("边框线宽"))
        self._bg_border_style_label.setText(t("边框线型"))
        idx_bg = self._bg_border_style_combo.currentIndex()
        self._bg_border_style_combo.blockSignals(True)
        for i, (_key, name) in enumerate(self._line_style_keys):
            self._bg_border_style_combo.setItemText(i, t(name))
        self._bg_border_style_combo.blockSignals(False)
        self._bg_border_style_combo.setCurrentIndex(idx_bg)
        self._pen_arrow_label.setText(t("端点箭头"))
        self._pen_arrow_start.setText(t("起点加箭头"))
        self._pen_arrow_end.setText(t("终点加箭头"))
        # VA54 新控件
        self._poly_section.setText(t("多边形"))
        self._poly_node_label.setText(t("节点类型（选中点 A）"))
        self._poly_smooth_btn.setText(t("平滑"))
        self._poly_sharp_btn.setText(t("尖角"))
        self._poly_hint.setText(t("拖动锚点改位置 · 双击边转曲线，拖蓝色控制柄调曲率"))
        self._poly_all_curve_btn.setText(t("所有边转曲线"))
        self._poly_all_line_btn.setText(t("还原为直线"))
        self._clip_section.setText(t("形状裁剪") + "  ·  " + t("高级"))
        self._clip_shape_label.setText(t("裁剪依据"))
        for k, name in (("rect", "矩形"), ("ellipse", "椭圆"), ("polygon", "多边形")):
            self._clip_shape_btns[k].setText(t(name))
        self._clip_hint.setText(t("先用矩形 / 椭圆 / 多边形画一个封闭区域，选中它后应用裁剪。"))
        self._clip_keep_label.setText(t("裁剪方式"))
        self._clip_inside_rb.setText(t("保留内部（剪掉外部）"))
        self._clip_outside_rb.setText(t("保留外部（剪掉内部）"))
        self._clip_feather_label.setText(t("边缘羽化"))
        self._clip_apply_btn.setText(t("应用裁剪"))
        self._clip_undo_btn.setText(t("撤销裁剪"))
        self._clip_tip.setText(t("透明区保存为 PNG 时保留；另存 JPG 会自动填白。"))
        self._matte_section.setText(t("智能抠图") + "  ·  " + t("高级"))
        self._matte_step1.setText(t("第一步 · 识别主体"))
        self._matte_hint.setText(
            t("已用本机 AI 识别主体并高亮边缘（离线）。用笔刷在图上标记："
              "绿色补充进主体，红色从主体剔除，边画边更新。"))
        self._matte_redo_btn.setText(t("重新识别"))
        self._matte_guide_btn.setText(t("磁性套索辅助识别"))
        self._matte_guide_hint.setText(t(
            "自动识别不准时，点此按钮后在主体边缘点一下定起点，移动鼠标"
            "轮廓会自动吸附；点错了按退格键撤销，点回起点即完成识别。"))
        if getattr(self, "_matte_engine_shown", ""):
            self.set_matte_engine(self._matte_engine_shown)
        self._matte_bool_label.setText(t("范围修正 · 若主体识别偏大或偏小，另画一圈修正："))
        self._matte_bool_intersect_btn.setText(t("取交集·只留圈内"))
        self._matte_bool_union_btn.setText(t("取并集·补进圈内"))
        self._matte_bool_hint.setText(t(
            "取交集：只保留识别结果与新圈重叠的部分，修掉多圈的背景；"
            "取并集：把新圈内的部分补进主体，补回漏掉的区域。画法同磁性套索。"))
        self._matte_auto_btn.setText(t("执行抠图"))
        self._matte_step2.setText(t("第二步 · 手动修正"))
        # 笔刷按钮文案随阶段变化（一阶段加选/减选，二阶段保留/擦除）
        self.set_matte_stage(getattr(self, "_matte_stage2", False))
        self._matte_size_label.setText(t("笔刷大小"))
        self._matte_opt_label.setText(t("边缘优化"))
        self._matte_refine_btn.setText(t("细化边缘"))
        self._matte_dewhite_btn.setText(t("去白边"))
        self._matte_smooth_label.setText(t("边缘平滑"))
        self._matte_privacy.setText(t("抠图在本机完成，不联网、不上传图片。"))
        self._matte_done_btn.setText(t("完成抠图"))
        # VA55.0 修复画笔
        self._heal_section.setText(t("修复画笔") + "  ·  " + t("高级"))
        self._heal_hint.setText(t(HEAL_HINT))
        self._heal_size_label.setText(t("涂抹大小"))
        self._heal_method_label.setText(t("修复算法"))
        if self._heal_method_combo.count() > 0:
            self._heal_method_combo.setItemText(0, t("自动"))
            self._heal_method_combo.setItemText(1, t("AI 智能修补"))
        self._heal_apply_btn.setText(t("去除涂抹区域"))
        self._heal_clear_btn.setText(t("清除涂抹"))
        self._heal_tip.setText(
            t(self._heal_status_key) if self._heal_status_key else "")
        self._delete_btn.setText(t("删除标注"))

    # ---------------------------------------------------------- 工具方法
    def set_matte_stage(self, active: bool) -> None:
        """VA54.1：抠图两阶段的笔刷按钮文案（画布在识别/确认后回调）。"""
        self._matte_stage2 = bool(active)
        if active:
            self._matte_keep_btn.setText(t("保留"))
            self._matte_erase_btn.setText(t("擦除"))
        else:
            self._matte_keep_btn.setText(t("加入主体"))
            self._matte_erase_btn.setText(t("从主体剔除"))
        # 磁性套索辅助 / 布尔范围修正只在第一阶段有效。
        for w in (self._matte_guide_btn, self._matte_guide_hint,
                  self._matte_engine_label, self._matte_bool_label,
                  self._matte_bool_intersect_btn, self._matte_bool_union_btn,
                  self._matte_bool_hint):
            w.setVisible(not active)

    def set_matte_engine(self, engine: str) -> None:
        """VA54.9：识别/布尔后显示结果来源，让用户知道选区怎么来的。"""
        self._matte_engine_shown = engine
        name = {
            "ai": t("本机 AI"), "grabcut": t("轮廓识别"),
            "bool_intersect": t("取交集·只留圈内"),
            "bool_union": t("取并集·补进圈内"),
        }.get(engine, "")
        self._matte_engine_label.setText(
            (t("本次识别：") + name) if name else "")

    def set_heal_status(self, key: str = "") -> None:
        """VA55.0：修复画笔状态提示（空串清空）。key 为 i18n 文案键。"""
        self._heal_status_key = key or ""
        self._heal_tip.setText(t(self._heal_status_key)
                               if self._heal_status_key else "")

    def _emit(self, key: str, value) -> None:
        self.style_changed.emit({key: value})

    def _pro_emit(self, key: str, value) -> None:
        """高级样式控件（透明色 / 端点箭头）：未授权弹升级窗并跳过。"""
        if not require_pro(self):
            return
        self._emit(key, value)

    def _make_preset_color_buttons(self, key: str) -> list:
        """生成一排预设颜色块，点击即 emit 对应的样式键。

        用于填充色/边框色/背景色，替代系统颜色对话框（避免被置顶遮罩盖住）。
        颜色用半透明版本（alpha=0x80），保证填充/背景可见。
        """
        btns = []
        from PySide6.QtWidgets import QPushButton

        for c in PRESET_COLORS:
            b = QPushButton()
            b.setFixedSize(22, 22)
            b.setProperty("color", c)
            # 半透明展示（alpha 0x80），点击时用同样带透明度的颜色
            b.setStyleSheet(
                f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
            )
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(
                lambda _=False, col=c, k=key: self._emit(k, self._picked(k, col))
            )
            btns.append(b)
        return btns

    @staticmethod
    def _alpha_from(value: int) -> int:
        """滑块百分比 → QColor 的 0~255 alpha。"""
        return int(round(max(0, min(100, value)) * 255 / 100))

    def _alpha_byte(self) -> int:
        return self._alpha_from(self._fill_alpha_slider.value())

    def _bg_alpha_byte(self) -> int:
        return self._alpha_from(self._bg_alpha_slider.value())

    def _picked(self, key: str, col: str) -> str:
        """预设色块点击：填充色 / 文字背景色各用自己的透明度滑块，
        边框色默认不透明（透明由专属 ∅ 按钮设置），其它保持固定半透明。
        """
        if key == "fill_color":
            self._fill_rgb = col
            return self._with_alpha(col, self._alpha_byte())
        if key == "bg_color":
            self._bg_rgb = col
            return self._with_alpha(col, self._bg_alpha_byte())
        if key == "bg_border_color":
            self._bg_border_rgb = col
            return self._with_alpha(col, 255)
        return self._with_alpha(col)

    def _on_fill_alpha(self, value: int) -> None:
        if self._fill_alpha_slider.signalsBlocked():
            return
        if not require_pro(self):
            return
        c = QColor(self._fill_rgb)
        c.setAlpha(self._alpha_from(value))
        self._emit("fill_color", c.name(QColor.HexArgb))

    def _on_bg_alpha(self, value: int) -> None:
        if self._bg_alpha_slider.signalsBlocked():
            return
        if not require_pro(self):
            return
        c = QColor(self._bg_rgb)
        c.setAlpha(self._alpha_from(value))
        self._emit("bg_color", c.name(QColor.HexArgb))

    @staticmethod
    def _with_alpha(hex_color: str, alpha: int = 0x80) -> str:
        """给 #RRGGBB 颜色加 alpha 通道，返回 #AARRGGBB。"""
        c = QColor(hex_color)
        return f"#{alpha:02x}{c.red():02x}{c.green():02x}{c.blue():02x}"

    def _pick_custom(self) -> None:
        from PySide6.QtWidgets import QColorDialog

        c = QColorDialog.getColor(parent=self, title=t("选择颜色"))
        if c.isValid():
            self._emit("color", c.name())

    def _on_fill_toggle(self, on: bool) -> None:
        for b in self._fill_btns:
            b.setVisible(on)
        self._fill_alpha_slider.setEnabled(on)
        if on:
            self._emit("fill_color", self._picked("fill_color", self._fill_rgb))
        else:
            self._emit("fill_color", None)

    def _on_bg_toggle(self, on: bool) -> None:
        for b in self._bg_btns:
            b.setVisible(on)
        self._bg_alpha_slider.setEnabled(on)
        if on:
            self._emit("bg_color", self._picked("bg_color", self._bg_rgb))
        else:
            self._emit("bg_color", None)

    def _on_bg_border_toggle(self, on: bool) -> None:
        for w in self._bg_border_detail:
            w.setVisible(on)
        self._emit("bg_border", bool(on))

    # ---------------------------------------------------------- 状态回填
    def set_state(self, shape: Shape | None, defaults: dict,
                  tool: str | None = None) -> None:
        """根据选中标注（或默认值）回填面板状态，并按类型显隐控件。

        shape 为 None 表示没有选中标注，此时用 defaults 里的当前样式值。
        tool 为 VA54 当前激活工具：polygon / clip / matte 时显示对应功能组。
        """
        # 取实际要回填的值
        color = shape.color if shape else defaults.get("color", QColor(DEFAULT_PEN))
        width = shape.width if shape else defaults.get("width", PEN_WIDTH)
        line_style = shape.line_style if shape else defaults.get("line_style", "solid")
        font_size = shape.font_size if shape else defaults.get("font_size", FONT_SIZE)
        bg = shape.bg_color if shape else defaults.get("bg_color")
        fill = shape.fill_color if shape else None
        bborder = (bool(getattr(shape, "bg_border", False)) if shape
                   else bool(defaults.get("bg_border", False)))
        bborder_color = (getattr(shape, "bg_border_color", None) if shape
                         else defaults.get("bg_border_color"))
        bborder_width = (int(getattr(shape, "bg_border_width", 2)) if shape
                         else int(defaults.get("bg_border_width", 2)))
        bborder_style = (getattr(shape, "bg_border_style", "solid") if shape
                         else defaults.get("bg_border_style", "solid"))

        kind = shape.kind if shape else None
        tool = tool or ""
        show_clip = (tool == "clip")
        show_matte = (tool == "matte")
        show_heal = (tool == "heal")
        show_poly = (kind == "polygon" or tool == "polygon") and not show_heal
        is_shape = (kind in ("rect", "ellipse", "mosaic", "polygon")
                    or tool == "polygon") and not (
                        show_clip or show_matte or show_heal)
        is_text = kind == "text" and not (show_clip or show_matte or show_heal)
        # 没有选中标注时也显示，方便先设好「新建画笔/直线」的默认箭头
        is_pen = self._show_pen_arrows and (
            kind in ("pen", "line") or shape is None
        ) and not (show_clip or show_matte or show_heal)

        # 顶部「颜色」标签按类型命名：封闭图形/线条=线条颜色，文字=文字颜色
        if is_text:
            self._line_key = "文字颜色"
        elif is_shape or kind in ("arrow", "pen", "line"):
            self._line_key = "线条颜色"
        else:
            self._line_key = "颜色"
        self._line_label.setText(t(self._line_key))

        # 显隐控件
        for w in self._shape_only:
            w.setVisible(is_shape)
        for w in self._text_only:
            w.setVisible(is_text)
        # 线宽/线型：文字时隐藏（对文字无意义）
        for w in self._non_text:
            w.setVisible(not is_text)
        for w in self._pen_only:
            w.setVisible(is_pen)
        # 子组：先按类型整体显隐，再按「是否启用」显隐，避免选到非文字
        # 标注时把文字控件单独放出来
        for b in self._bg_btns:
            b.setVisible(is_text and bg is not None)
        self._bg_alpha_slider.setEnabled(bg is not None)
        for w in self._bg_border_detail:
            w.setVisible(is_text and bborder)
        # VA54：三组功能面板按当前工具显隐；裁剪 / 抠图不需要线条样式控件
        for w in self._poly_only:
            w.setVisible(show_poly)
        for w in self._clip_only:
            w.setVisible(show_clip)
        for w in self._matte_only:
            w.setVisible(show_matte)
        for w in self._heal_only:
            w.setVisible(show_heal)
        if show_matte:
            # 上面刚把整组设为可见，这里再按阶段更新笔刷按钮文案。
            self.set_matte_stage(getattr(self, "_matte_stage2", False))
        # 删除按钮只在有选中标注时出现；裁剪 / 抠图 / 修复画笔工具下不显示，
        # 避免误删作为裁剪依据的封闭区域。
        self._delete_btn.setVisible(shape is not None
                                    and not (show_clip or show_matte or show_heal))
        # VA54：布尔运算入口在 Dock 按钮组（画布侧 set_bool_ready 控制亮灭），
        # 面板里不再有布尔控件。
        if show_clip or show_matte or show_heal:
            for w in ([self._line_label, self._custom_btn,
                       self._transparent_btn] + self._color_btns):
                w.setVisible(False)

        # 线宽
        self._width_slider.blockSignals(True)
        self._width_slider.setValue(int(width))
        self._width_slider.blockSignals(False)

        # 线型
        self._line_style_combo.blockSignals(True)
        idx = self._line_style_combo.findData(line_style)
        self._line_style_combo.setCurrentIndex(max(0, idx))
        self._line_style_combo.blockSignals(False)

        # 字号
        self._size_slider.blockSignals(True)
        self._size_slider.setValue(int(font_size))
        self._size_slider.blockSignals(False)

        # v44：角度控件已移除，旋转只通过旋转柄 / 菜单 90° 步进完成。

        # 加粗
        bold = shape.bold if shape else False
        self._bold_check.blockSignals(True)
        self._bold_check.setChecked(bool(bold))
        self._bold_check.blockSignals(False)

        # 画笔端点箭头
        p_start = getattr(shape, "pen_arrow_start", False) if shape else defaults.get("pen_arrow_start", False)
        p_end = getattr(shape, "pen_arrow_end", False) if shape else defaults.get("pen_arrow_end", False)
        self._pen_arrow_start.blockSignals(True)
        self._pen_arrow_start.setChecked(bool(p_start))
        self._pen_arrow_start.blockSignals(False)
        self._pen_arrow_end.blockSignals(True)
        self._pen_arrow_end.setChecked(bool(p_end))
        self._pen_arrow_end.blockSignals(False)

        # 填充色
        self._fill_check.blockSignals(True)
        self._fill_check.setChecked(fill is not None)
        self._fill_check.blockSignals(False)
        for b in self._fill_btns:
            b.setVisible(is_shape and fill is not None)
        self._fill_alpha_slider.setEnabled(fill is not None)
        if fill is not None and isinstance(fill, QColor):
            self._fill_rgb = fill.name(QColor.HexRgb)
            self._fill_alpha_slider.blockSignals(True)
            self._fill_alpha_slider.setValue(int(round(fill.alpha() * 100 / 255)))
            self._fill_alpha_slider.blockSignals(False)

        # 文字背景色（颜色 + 独立透明度）
        self._bg_check.blockSignals(True)
        self._bg_check.setChecked(bg is not None)
        self._bg_check.blockSignals(False)
        if bg is not None and isinstance(bg, QColor):
            self._bg_rgb = bg.name(QColor.HexRgb)
            self._bg_alpha_slider.blockSignals(True)
            self._bg_alpha_slider.setValue(int(round(bg.alpha() * 100 / 255)))
            self._bg_alpha_slider.blockSignals(False)

        # 文字背景边框
        self._bg_border_check.blockSignals(True)
        self._bg_border_check.setChecked(bborder)
        self._bg_border_check.blockSignals(False)
        self._bg_border_width_slider.blockSignals(True)
        self._bg_border_width_slider.setValue(max(1, min(20, bborder_width)))
        self._bg_border_width_slider.blockSignals(False)
        self._bg_border_style_combo.blockSignals(True)
        idx_b = self._bg_border_style_combo.findData(bborder_style)
        self._bg_border_style_combo.setCurrentIndex(max(0, idx_b))
        self._bg_border_style_combo.blockSignals(False)
        bcur = (bborder_color.name(QColor.HexRgb).lower()
                if isinstance(bborder_color, QColor) else "")
        btrans = isinstance(bborder_color, QColor) and bborder_color.alpha() == 0
        for b in self._bg_border_btns:
            c = b.property("color").lower()
            if c == bcur and not btrans:
                b.setStyleSheet(
                    f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
                    f" outline:2px solid #f97316;"
                )
            else:
                b.setStyleSheet(
                    f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
                )
        self._bg_border_transparent_btn.setStyleSheet(
            "color:#6b6660; background:#ffffff; border:2px solid #f97316;"
            " border-radius:7px;"
            "border-radius:4px; padding:0;" if btrans else
            "color:#e8e8e8; background:#3c3c3c; border:1px dashed #888;"
            "border-radius:4px; padding:0;"
        )

        # 颜色块高亮当前色：当前色加白色描边，其余用灰描边
        cur_hex = color.name(QColor.HexRgb).lower() if isinstance(color, QColor) else str(color).lower()
        is_transparent = isinstance(color, QColor) and color.alpha() == 0
        for b in self._color_btns:
            c = b.property("color").lower()
            if c == cur_hex and not is_transparent:
                b.setStyleSheet(
                    f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
                    f" outline:2px solid #f97316;"
                )
            else:
                b.setStyleSheet(
                    f"background:{c}; border:2px solid #ffffff; border-radius:7px;"
                )
        # 文字不该被设成透明（否则内容看不见），所以文字标注时隐藏该色块
        self._transparent_btn.setVisible(not is_text)
        self._transparent_btn.setStyleSheet(
            "color:#6b6660; background:#ffffff; border:2px solid #f97316;"
            " border-radius:7px;"
            "border-radius:4px; padding:0;" if is_transparent else
            "color:#e8e8e8; background:#3c3c3c; border:1px dashed #888;"
            "border-radius:4px; padding:0;"
        )


# ---------------------------------------------------------------------------
class OcrPanel(QWidget):
    """OCR 结果面板：作为 Overlay 的普通子控件，浮在截图画面上方。

    文字用只读 QPlainTextEdit 呈现 —— 内容不可改，但仍可拖选、
    Ctrl+A 全选、Ctrl+C 复制、右键复制。点「复制」后面板自动收起，
    通过 closed 信号通知宿主恢复正常的截图编辑态。
    """

    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("OcrPanelRoot")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setCursor(Qt.ArrowCursor)
        self.setStyleSheet(
            "QWidget#OcrPanelRoot { background:#fbfaf7; border:1px solid #e9e4dc; "
            "border-radius:18px; }"
            "QLabel { color:#6b6660; font-size:12px; background:transparent; }"
            "QPlainTextEdit { background:#ffffff; color:#1c1c1e;"
            " border:1px solid #e9e4dc; border-radius:10px;"
            " selection-background-color:#f97316; selection-color:#ffffff; padding:8px; }"
            "QPushButton { background:#ffffff; color:#6b6660; border:1px solid #e9e4dc;"
            " border-radius:9px; padding:6px 14px; font-size:11.5px; }"
            "QPushButton:hover { background:#fbf8f3; }"
            "QPushButton:disabled { color:#c2b9ad; background:#f7f4ef; }"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        self._mode = "busy"
        self._result_tag = ""
        self._title = QLabel(t("正在识别文字…"))
        root.addWidget(self._title)

        self.edit = QPlainTextEdit()
        # 只读但保留标准文本选择/复制交互（拖选、Ctrl+A、Ctrl+C、右键菜单）
        self.edit.setReadOnly(True)
        self.edit.setFont(QFont("", 12))
        self.edit.setMinimumHeight(70)
        root.addWidget(self.edit, 1)

        row = QHBoxLayout()
        row.setSpacing(8)
        self._b_sel = QPushButton(t("复制选中"))
        self._b_all = QPushButton(t("复制全部"))
        self._b_close = QPushButton(t("关闭"))
        for b in (self._b_sel, self._b_all, self._b_close):
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
        self._b_sel.clicked.connect(self._copy_selection)
        self._b_all.clicked.connect(self._copy_all)
        self._b_close.clicked.connect(self.closed.emit)
        row.addStretch(1)
        row.addWidget(self._b_sel)
        row.addWidget(self._b_all)
        row.addWidget(self._b_close)
        root.addLayout(row)

        self._closing = False
        self.set_busy()
        LANG.changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _code: str = "") -> None:
        self._b_sel.setText(t("复制选中"))
        self._b_all.setText(t("复制全部"))
        self._b_close.setText(t("关闭"))
        self._render_title()

    def _render_title(self) -> None:
        if self._mode == "busy":
            self._title.setText(t("正在识别文字…"))
        elif self._mode == "result":
            self._title.setText(
                t("识别结果{tag} · 可拖选文字，Ctrl+C 或点下方按钮复制",
                  tag=self._result_tag)
            )
        else:
            self._title.setText(t("取字"))

    # ------------------------------------------------------------ 状态切换
    def set_busy(self) -> None:
        self._closing = False
        self._busy = True
        self._mode = "busy"
        self._render_title()
        self.edit.clear()
        self.edit.hide()
        self._b_sel.setEnabled(False)
        self._b_all.setEnabled(False)

    def set_result(self, text: str, backend: str = "") -> None:
        self._closing = False
        self._busy = False
        self._mode = "result"
        self._result_tag = f"（{backend}）" if backend else ""
        self._render_title()
        self.edit.setPlainText(text)
        self.edit.show()
        self._b_sel.setEnabled(True)
        self._b_all.setEnabled(True)

    def set_message(self, msg: str) -> None:
        """识别失败 / 没识别到文字：仍显示面板，用户可关闭回到编辑态。"""
        self._closing = False
        self._busy = False
        self._mode = "message"
        self._render_title()
        self.edit.setPlainText(msg)
        self.edit.show()
        self._b_sel.setEnabled(False)
        self._b_all.setEnabled(False)

    def focus_edit(self) -> None:
        self.edit.setFocus()

    def is_busy(self) -> bool:
        return self._busy

    # ------------------------------------------------------------ 复制
    def _copy_selection(self) -> None:
        cur = self.edit.textCursor()
        txt = cur.selectedText() if cur.hasSelection() else self.edit.toPlainText()
        self._copy_and_close(txt)

    def _copy_all(self) -> None:
        self._copy_and_close(self.edit.toPlainText())

    def _copy_and_close(self, txt: str) -> None:
        if not txt or self._closing:
            return
        put_text(txt)  # V53.2 修订：带校验与 Win32 回退的文本复制
        self._closing = True
        self._title.setText(t("已复制到剪贴板 ✓"))
        # 短暂显示反馈后自动收起面板，回到正常截图状态
        QTimer.singleShot(420, self.closed.emit)


def _is_cjk(ch: str) -> bool:
    """中文/全角标点：同一视觉行的两块之间不加空格，英文之间加空格。"""
    if not ch:
        return False
    o = ord(ch)
    return 0x3400 <= o <= 0x9FFF or 0x3000 <= o <= 0x303F or 0xFF00 <= o <= 0xFFEF


def _reading_order(lines: list[dict]) -> list[str]:
    """把散落的识别框按「从上到下、同排从左到右」整理成可复制的整行文本。"""
    with_box = [d for d in lines if d.get("box")]
    no_box = [d.get("text", "") for d in lines if not d.get("box")]
    items = sorted(with_box, key=lambda d: (d["box"][1], d["box"][0]))
    rows: list[dict] = []
    for d in items:
        x1, y1, x2, y2 = d["box"]
        cy = (y1 + y2) / 2.0
        tol = max(6.0, (y2 - y1) * 0.6)
        for row in rows:
            if abs(row["cy"] - cy) <= tol:
                row["items"].append(d)
                n = len(row["items"])
                row["cy"] = (row["cy"] * (n - 1) + cy) / n
                break
        else:
            rows.append({"cy": cy, "items": [d]})

    out: list[str] = []
    for row in rows:
        parts = sorted(row["items"], key=lambda d: d["box"][0])
        txt = parts[0].get("text", "")
        for d in parts[1:]:
            nxt = d.get("text", "")
            if not nxt:
                continue
            sep = "" if (_is_cjk(txt[-1:]) and _is_cjk(nxt[:1])) else " "
            txt += sep + nxt
        if txt:
            out.append(txt)
    return out + [t for t in no_box if t]


# ------------------------------------------------------------------ 表格取字
def _group_ocr_rows(lines: list[dict]) -> list[list[dict]]:
    """把识别框聚成表格的「逻辑行」，行内按 x 从左到右。

    v41：改用「纵向空隙 + 传递合并」代替旧的中心点距离。旧算法只比中心 y，
    一个单元格内的两行文字（行高约 17px、中心相距约 24px）会被拆成两行，
    连同左侧单元格一起错位整张表。新规则：

    * 两框纵向重叠、或上下空隙很小（≈ 行高的 1/3）即归入同一逻辑行；
    * 通过中间框传递连接（A 连 B、B 连 C ⇒ A/B/C 同行），这正是「左侧
      单元格垂直居中、跨住右侧两行文字」的真实排版；
    * 表格行之间的空隙明显更大（截图实测 ≈ 22px），不会被误并。
    """
    items = [d for d in lines if d.get("box") and str(d.get("text", ""))]
    items = sorted(items, key=lambda d: (d["box"][1], d["box"][0]))
    if not items:
        return []
    heights = sorted(d["box"][3] - d["box"][1] for d in items)
    med_h = heights[len(heights) // 2] if heights else 18.0
    gap_tol = max(4.0, med_h * 0.35)
    rows: list[dict] = []
    for d in items:
        x1, y1, x2, y2 = d["box"]
        hit = None
        for row in rows:
            if y1 <= row["bottom"] + gap_tol and y2 >= row["top"] - gap_tol:
                hit = row
                break
        if hit is None:
            rows.append({"top": y1, "bottom": y2, "items": [d]})
        else:
            hit["items"].append(d)
            hit["top"] = min(hit["top"], y1)
            hit["bottom"] = max(hit["bottom"], y2)
    # 行内按 x 从左到右；同一列的上下两行由 _ocr_table_layout 再按 y 排序拼接
    return [sorted(r["items"], key=lambda d: d["box"][0]) for r in rows]


def _join_cell_fragments(frags: list[dict]) -> str:
    """同一单元格内按「从上到下」拼接多段文字。

    中/日/韩文字之间没有词边界，直接相接（截图里单元格换行只是排版折行，
    并非两个词）；含英文 / 数字等拉丁片段时才补一个空格，避免粘成一团。
    """
    frags = sorted(frags, key=lambda d: (d["box"][1], d["box"][0]))
    out = ""
    for d in frags:
        part = str(d.get("text", ""))
        if not part:
            continue
        if out:
            sep = "" if (_is_cjk(out[-1:]) and _is_cjk(part[:1])) else " "
            out += sep + part
        else:
            out = part
    return out


def _ocr_table_layout(lines: list[dict]) -> tuple[list[list[str]], dict] | None:
    """判断识别结果是否为表格，返回 (TSV 网格, {单元格文本id:(行,列)})。

    判定条件：至少两行、至少两行有两格以上、单元格左边界能聚成两列以上。
    这样普通多段落文字（每行一格）不会被误判成表格。
    """
    rows = _group_ocr_rows(lines)
    if len(rows) < 2 or len([r for r in rows if len(r) >= 2]) < 2:
        return None
    xs = sorted(d["box"][0] for r in rows for d in r)
    widths = [d["box"][2] - d["box"][0] for r in rows for d in r]
    med_w = sorted(widths)[len(widths) // 2] if widths else 20.0
    tol = max(14.0, med_w * 0.6)
    cols: list[list[float]] = []
    for x in xs:
        if not cols or x - sum(cols[-1]) / len(cols[-1]) > tol:
            cols.append([x])
        else:
            cols[-1].append(x)
    if len(cols) < 2:
        return None
    centers = [sum(g) / len(g) for g in cols]
    grid: list[list[str]] = []
    pos: dict[int, tuple[int, int]] = {}
    for ri, row in enumerate(rows):
        cells = [""] * len(centers)
        # v41：先按列收集整格里所有的文字片段，再按 y 从上到下拼成一段。
        # 旧版直接按 x 顺序把片段用空格连起来，跨行单元格会出现「下半行
        # 在前、上半行在后」且中间多一个空格的问题。
        buckets: list[list[dict]] = [[] for _ in centers]
        for d in row:
            ci = min(range(len(centers)), key=lambda i: abs(centers[i] - d["box"][0]))
            buckets[ci].append(d)
            pos[id(d)] = (ri, ci)
        cells = [_join_cell_fragments(b) for b in buckets]
        grid.append(cells)
    return grid, pos


def _ocr_copy_text(lines: list[dict]) -> str:
    """OCR 结果 → 可复制文本：表格用 Tab 分列 / 换行分行，可直接粘进电子表格。"""
    layout = _ocr_table_layout(lines)
    if layout:
        grid, _ = layout
        return "\n".join("\t".join(cells) for cells in grid)
    return "\n".join(_reading_order(lines))


# ---------------------------------------------------------------------------
class OcrBar(QWidget):
    """逐行取字模式的窄工具条：放在选区外侧，不遮挡原文。"""

    copied_selection = Signal()
    copied_all = Signal()
    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("OcrBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setCursor(Qt.ArrowCursor)
        self.setStyleSheet(
            "QWidget#OcrBar { background:rgba(28,28,30,0.94);"
            " border:1px solid rgba(255,255,255,0.08); border-radius:14px; }"
            "QLabel { color:#f2ede6; font-size:12px; background:transparent; }"
            "QPushButton { background:rgba(255,255,255,0.13); color:#ffffff;"
            " border:none; border-radius:9px; padding:5px 12px; font-size:11.5px; }"
            "QPushButton:hover { background:rgba(255,255,255,0.22); }"
            "QPushButton#ocrPrimary { background:#f97316; font-weight:700; }"
            "QPushButton#ocrPrimary:hover { background:#fb8a35; }"
        )
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 10, 6)
        lay.setSpacing(8)
        self._status_key = "识别结果"
        self._status_kwargs: dict = {}
        self._label = QLabel(t("识别结果"))
        lay.addWidget(self._label, 1)
        self._btn_keys: list[tuple[QPushButton, str]] = []
        for text_key, sig in (
            ("复制选中", self.copied_selection),
            ("复制全部", self.copied_all),
            ("返回", self.closed),
        ):
            b = QPushButton(t(text_key))
            if text_key == "复制全部":
                b.setObjectName("ocrPrimary")
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(sig.emit)
            lay.addWidget(b)
            self._btn_keys.append((b, text_key))
        LANG.changed.connect(self.retranslate_ui)

    def _render_status(self) -> None:
        self._label.setText(t(self._status_key, **self._status_kwargs))

    def set_status(self, n: int, backend: str = "") -> None:
        self._status_key = "识别到 {n} 行{tag} · 拖选文字后 Ctrl+C 复制，复制完自动返回"
        self._status_kwargs = {"n": n, "tag": f"（{backend}）" if backend else ""}
        self._render_status()

    def feedback(self, msg_key: str) -> None:
        """传入简体中文文案 key（而非已翻译文本），语言切换时可重新渲染。"""
        self._status_key = msg_key
        self._status_kwargs = {}
        self._render_status()

    def retranslate_ui(self, _code: str = "") -> None:
        for b, key in self._btn_keys:
            b.setText(t(key) + ("   Esc" if key == "返回" else ""))
        self._render_status()


# ---------------------------------------------------------------------------
class OcrLayer(QWidget):
    """方案 B：把 OCR 每一行按 bbox 盖回原文在截图里的位置。

    v36：每行仍是一个只读 QPlainTextEdit（不透明浅底盖住原来的字，避免
    「同一行字叠两遍」发糊），但行块对鼠标穿透，拖选由本层统一接管——
    像 Word 一样跨行拖选：按行块几何顺序拼接选区，双击选词、Ctrl+A
    全选、Ctrl+C / 右键菜单 / 按钮复制后自动收起，回到正常截图编辑态。
    """

    closed = Signal()
    MAX_BLOCKS = 160

    # 不透明浅底：完整盖住原来的字，避免「同一行字叠两遍」发糊，
    # 也避开子控件半透明背景在部分平台上的合成异常。
    BLOCK_STYLE = (
        "QWidget#OcrLayer { background:transparent; }"
        "QPlainTextEdit#OcrBlock { background:#f8fafc; color:#111318;"
        " border:1px solid #0a84ff; border-radius:2px; padding:0px;"
        " selection-background-color:#0a84ff; selection-color:#ffffff; }"
    )
    # 每个块再单独设一次，避免父样式表在某些平台下不向下传播导致透出原字
    BLOCK_QSS = (
        "QPlainTextEdit { background:#f8fafc; color:#111318;"
        " border:1px solid #0a84ff; border-radius:2px; padding:0px;"
        " selection-background-color:#0a84ff; selection-color:#ffffff; }"
    )

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("OcrLayer")
        self.setAttribute(Qt.WA_StyledBackground, True)
        # 拖选文字：用文本光标提示；块已对鼠标穿透，整层都可发起拖选
        self.setCursor(Qt.IBeamCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setStyleSheet(self.BLOCK_STYLE)

        self.bar = OcrBar(self)
        self.bar.copied_selection.connect(self.copy_selection)
        self.bar.copied_all.connect(self.copy_all)
        self.bar.closed.connect(self.closed.emit)

        self._blocks: list[QPlainTextEdit] = []
        self._block_lines: list[dict] = []   # 与 _blocks 一一对应的识别项（表格选区用）
        self._lines: list[dict] = []
        self._closing = False
        self._armed = False
        # v36 跨行选择状态：锚点与当前端点，均为 (块, 文本位置)
        self._anchor = None
        self._head = None

    # ------------------------------------------------------------ 行文本块
    def clear_blocks(self) -> None:
        for e in self._blocks:
            e.hide()
            e.deleteLater()
        self._blocks = []
        self._block_lines = []
        self._anchor = None
        self._head = None

    def set_lines(
        self, lines: list[dict], sel: QRect, dpr: float, backend: str = ""
    ) -> None:
        """把选区裁剪图内的像素坐标换算成遮罩逻辑坐标，逐行铺回去。"""
        self.clear_blocks()
        self._lines = list(lines)
        self._closing = False
        d = dpr or 1.0
        pad = 2
        for item in [d0 for d0 in self._lines if d0.get("box")][: self.MAX_BLOCKS]:
            text = str(item.get("text", ""))
            if not text:
                continue
            x1, y1, x2, y2 = item["box"]
            lx = sel.left() + x1 / d - pad
            ly = sel.top() + y1 / d - pad
            lw = max(10.0, (x2 - x1) / d) + 2 * pad
            lh = max(10.0, (y2 - y1) / d) + 2 * pad

            # 字号跟随原文字高度；再留出富余宽度，保证识别出的字不被截断
            font_px = int(max(11, min(40, (y2 - y1) / d * 0.80)))
            f = QFont()
            f.setPixelSize(font_px)
            fm = QFontMetrics(f)
            w = int(max(lw, fm.horizontalAdvance(text) + 10))
            h = int(max(lh, fm.height() + 6))
            w = max(24, min(w, self.width() - 4))
            h = max(16, min(h, self.height() - 4))
            gx = max(0, min(int(round(lx)), self.width() - w))
            gy = max(0, min(int(round(ly)), self.height() - h))

            e = QPlainTextEdit(self)
            e.setObjectName("OcrBlock")
            e.setStyleSheet(self.BLOCK_QSS)
            e.setPlainText(text)
            e.setReadOnly(True)
            e.setLineWrapMode(QPlainTextEdit.NoWrap)
            e.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            e.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
            e.setContentsMargins(0, 0, 0, 0)
            e.document().setDocumentMargin(0)
            e.setFont(f)
            # v36：行块对鼠标/焦点穿透，拖选统一由 OcrLayer 接管，
            # 才能像 Word 一样跨行选择；高亮走 ExtraSelection
            e.setAttribute(Qt.WA_TransparentForMouseEvents, True)
            e.setFocusPolicy(Qt.NoFocus)
            e.setGeometry(gx, gy, w, h)
            e.show()
            self._blocks.append(e)
            self._block_lines.append(item)

        self.bar.set_status(len(self._lines), backend)

    def set_lines_view(
        self,
        lines: list[dict],
        scale: float,
        ox: float,
        oy: float,
        backend: str = "",
    ) -> None:
        """窗口化编辑器用：把原图物理像素 bbox 换算到缩放后的画布坐标。

        Overlay 里 bbox 是「选区裁剪图的物理像素」，靠 sel + dpr 换算；编辑器
        里整张图被 view_scale 缩放并居中在 (off_x, off_y)，所以先在这里把
        坐标乘缩放再加偏移，然后复用 set_lines() 的同一套铺块逻辑。
        """
        s = scale or 1.0
        mapped: list[dict] = []
        for d in lines:
            box = d.get("box") if isinstance(d, dict) else None
            if not box:
                mapped.append(d)
                continue
            x1, y1, x2, y2 = box
            nd = dict(d)
            nd["box"] = [ox + x1 * s, oy + y1 * s, ox + x2 * s, oy + y2 * s]
            mapped.append(nd)
        # set_lines() 内部还会加 sel.left()/top() 并除以 d；这里传零偏移 + d=1
        self.set_lines(mapped, QRect(0, 0, 0, 0), 1.0, backend)

    def place_bar(self, sel: QRect) -> None:
        """优先选区上方；上方不够放下方；始终避开选区内容。"""
        self.bar.adjustSize()
        hint = self.bar.sizeHint()
        w = max(360, min(hint.width(), self.width() - 16))
        h = max(34, hint.height())
        x = max(0, min(sel.left(), self.width() - w))
        y = sel.top() - h - 8
        if y < 0:
            y = sel.bottom() + 8
        if y + h > self.height():
            y = max(0, self.height() - h - 8)
        self.bar.setGeometry(x, y, w, h)
        self.bar.raise_()   # 行块是后创建的子控件，工具条要保持最上层

    # ------------------------------------------------------------ 复制 / 关闭
    def arm(self) -> None:
        """结果态监听剪贴板：Ctrl+C / 右键复制 / 按钮复制都会自动收起。"""
        if not self._armed:
            QApplication.clipboard().dataChanged.connect(self._on_clipboard)
            self._armed = True

    def disarm(self) -> None:
        if self._armed:
            try:
                QApplication.clipboard().dataChanged.disconnect(self._on_clipboard)
            except (RuntimeError, TypeError):
                pass
            self._armed = False

    def _on_clipboard(self) -> None:
        self._copied()

    def _copy(self, txt: str) -> None:
        if not txt or self._closing:
            return
        put_text(txt)  # V53.2 修订：带校验与 Win32 回退的文本复制
        self._copied()

    def _copied(self) -> None:
        if self._closing or not self.isVisible():
            return
        self._closing = True
        self.bar.feedback("已复制到剪贴板 ✓")
        QTimer.singleShot(420, self.closed.emit)

    def copy_selection(self) -> None:
        """复制当前跨行选区：按行块几何顺序拼接，行与行之间换行。"""
        txt = self._selection_text()
        if txt.strip():
            self._copy(txt)
            return
        self.bar.feedback("请先用鼠标拖选文字（可跨行），或点「复制全部」")

    def copy_all(self) -> None:
        self._copy(_ocr_copy_text(self._lines))

    # ------------------------------------------------------- 跨行选择（v36）
    def _ordered_blocks(self) -> list:
        """阅读顺序：先上后下，同一排先左后右。"""
        return sorted(
            self._blocks,
            key=lambda e: (e.geometry().top(), e.geometry().left()),
        )

    def _locate(self, layer_pos: QPoint):
        """层坐标 → (块, 文本位置)。

        点落在行块之间/之外时取竖直方向最近的块；行内位置用字符宽度
        累加手工计算——不用 cursorForPosition，它依赖排版器完成布局，
        在离屏自测 / 尚未绘制时会把任意 x 都收敛到行尾。
        """
        if not self._blocks:
            return None
        best, best_d = None, None
        for e in self._blocks:
            g = e.geometry()
            if g.contains(layer_pos):
                best, best_d = e, 0
                break
            if layer_pos.y() < g.top():
                dy = g.top() - layer_pos.y()
            elif layer_pos.y() > g.bottom():
                dy = layer_pos.y() - g.bottom()
            else:
                dy = 0
            if best_d is None or dy < best_d:
                best, best_d = e, dy
        if best is None:
            best = self._blocks[0]
        e = best
        # 文本区原点 = 块内边框/滚动区偏移（viewport 相对块的原点）
        vp_off = e.viewport().geometry().topLeft()
        lx = layer_pos.x() - e.geometry().x() - vp_off.x()
        text = e.toPlainText()
        fm = QFontMetrics(e.font())
        acc = 0
        pos_i = len(text)
        for i, ch in enumerate(text):
            cw = fm.horizontalAdvance(ch)
            if lx < acc + cw / 2:
                pos_i = i
                break
            acc += cw
        return (e, pos_i)

    def _apply_selection(self) -> None:
        """把锚点→当前端点的跨行选区渲染成每个行块的 ExtraSelection。"""
        if self._anchor is None or self._head is None:
            return
        ordered = self._ordered_blocks()
        try:
            ia = ordered.index(self._anchor[0])
            ih = ordered.index(self._head[0])
        except ValueError:
            return
        lo, hi = min(ia, ih), max(ia, ih)
        for i, e in enumerate(ordered):
            if i < lo or i > hi:
                e.setExtraSelections([])
                continue
            cur = QTextCursor(e.document())
            if lo == hi:
                p1, p2 = self._anchor[1], self._head[1]
                cur.setPosition(min(p1, p2))
                cur.setPosition(max(p1, p2), QTextCursor.KeepAnchor)
            elif i == lo:
                start = self._anchor[1] if ia == lo else self._head[1]
                cur.setPosition(start)
                cur.movePosition(QTextCursor.End, QTextCursor.KeepAnchor)
            elif i == hi:
                end = self._head[1] if ih == hi else self._anchor[1]
                cur.setPosition(0)
                cur.setPosition(end, QTextCursor.KeepAnchor)
            else:
                cur.movePosition(QTextCursor.End, QTextCursor.KeepAnchor)
            es = QTextEdit.ExtraSelection()
            es.cursor = cur
            es.format.setBackground(QColor("#0a84ff"))
            es.format.setForeground(QColor("#ffffff"))
            e.setExtraSelections([es])

    def _selection_text(self) -> str:
        # 表格：把选中的文字按原单元格位置填回网格，Tab 分列 / 换行分行，
        # 直接粘进 Excel / WPS 能对上原来的行列。未选中的单元格保持空白。
        layout = _ocr_table_layout(self._lines)
        if layout:
            grid, pos = layout
            out = [["" for _ in row] for row in grid]
            for e, item in zip(self._blocks, self._block_lines):
                sels = e.extraSelections()
                if not sels:
                    continue
                txt = sels[0].cursor.selectedText().replace("\u2029", "\n")
                if not txt:
                    continue
                rc = pos.get(id(item))
                if rc is not None:
                    r, c = rc
                    out[r][c] = (out[r][c] + " " + txt).strip() if out[r][c] else txt
            if any(any(cell for cell in row) for row in out):
                return "\n".join("\t".join(cells) for cells in out)
        # 普通文本：按阅读顺序逐行拼接
        parts = []
        for e in self._ordered_blocks():
            sels = e.extraSelections()
            if not sels:
                continue
            txt = sels[0].cursor.selectedText()
            if txt:
                parts.append(txt.replace("\u2029", "\n"))
        return "\n".join(parts)

    def select_all(self) -> None:
        ordered = self._ordered_blocks()
        if not ordered:
            return
        first, last = ordered[0], ordered[-1]
        self._anchor = (first, 0)
        self._head = (last, max(0, last.document().characterCount() - 1))
        self._apply_selection()

    # ------------------------------------------------------------ 事件
    def showEvent(self, ev) -> None:  # noqa: N802
        super().showEvent(ev)
        # 显示即拿焦点：不点鼠标也能直接 Ctrl+C / Ctrl+A / Esc
        self.setFocus()

    def keyPressEvent(self, ev) -> None:  # noqa: N802
        k = ev.key()
        mods = ev.modifiers()
        if k == Qt.Key_Escape:
            self.closed.emit()
            return
        if k == Qt.Key_C and mods & Qt.ControlModifier:
            self.copy_selection()
            return
        if k == Qt.Key_A and mods & Qt.ControlModifier:
            self.select_all()
            return
        super().keyPressEvent(ev)

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        # 所有点击就地吞掉，不冒泡给 Overlay，避免误重新框选/加标注
        if ev.button() == Qt.LeftButton:
            self.setFocus()
            loc = self._locate(ev.position().toPoint())
            if loc is not None:
                self._anchor = loc
                self._head = loc
                self._apply_selection()
        elif ev.button() == Qt.RightButton:
            self._show_context_menu(ev.position().toPoint())
        ev.accept()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._anchor is not None and (ev.buttons() & Qt.LeftButton):
            loc = self._locate(ev.position().toPoint())
            if loc is not None:
                self._head = loc
                self._apply_selection()
        ev.accept()

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        ev.accept()   # 保留选中状态，等复制或重新拖选

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.LeftButton:
            loc = self._locate(ev.position().toPoint())
            if loc is not None:
                e, pos_i = loc
                cur = QTextCursor(e.document())
                cur.setPosition(pos_i)
                cur.select(QTextCursor.WordUnderCursor)
                self._anchor = (e, cur.selectionStart())
                self._head = (e, cur.selectionEnd())
                self._apply_selection()
        ev.accept()

    def _show_context_menu(self, pos: QPoint) -> None:
        m = QMenu(self)
        m.addAction(t("复制选中"), self.copy_selection)
        m.addAction(t("复制全部"), self.copy_all)
        m.addSeparator()
        m.addAction(t("关闭"), lambda: self.closed.emit())
        m.exec(self.mapToGlobal(pos))

    def hideEvent(self, ev) -> None:  # noqa: N802
        self.disarm()
        super().hideEvent(ev)


# ---------------------------------------------------------------------------
class BoolFlyout(QFrame):
    """VA54：布尔运算弹出命令组——点击 Dock 开关后向上弹出的纯图标按钮列。

    Qt.Popup 标志让点空白处自动关闭；选中 ≥2 个封闭图形时才会被打开。
    """

    op_requested = Signal(str)
    closed = Signal()

    OPS = (("union", "并集"), ("subtract", "差集"),
           ("intersect", "交集"), ("xor", "异或"))

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("boolFlyout")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        self._btns: dict[str, QPushButton] = {}
        for key, name in self.OPS:
            b = QPushButton()
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setIcon(toolbar_icon(f"bool_{key}"))
            b.setIconSize(QSize(22, 22))
            b.setFixedSize(36, 36)
            b.setToolTip(t(name))
            b.clicked.connect(lambda _=False, k=key: self.op_requested.emit(k))
            lay.addWidget(b)
            self._btns[key] = b
        self.setStyleSheet(
            "QFrame#boolFlyout { background:rgba(251,250,247,0.98);"
            " border:1px solid rgba(255,255,255,0.95); border-radius:14px; }"
            "QPushButton { background:transparent; border:none;"
            " border-radius:10px; }"
            "QPushButton:hover { background:#f5f0e8; }")
        LANG.changed.connect(self.retranslate_ui)

    def retranslate_ui(self, _code: str = "") -> None:
        for key, name in self.OPS:
            self._btns[key].setToolTip(t(name))

    def hideEvent(self, ev) -> None:  # noqa: N802 —— Qt 命名
        super().hideEvent(ev)
        if not self.isVisible():
            self.closed.emit()


class Toolbar(QWidget):
    """浮动工具条（Overlay 与窗口编辑器共用，样式为方案 E 的奶油白 Dock）。

    三个阶段（phase）决定显示哪些按钮：
      full    —— 截屏遮罩里的完整编辑态：全部工具 + 撤销 + 整图变换 + 动作
      confirm —— 选区刚确定：「确定 / 复制 / 钉在桌面 / ✕取消」
      dock    —— 窗口编辑器底部 Dock：7 种工具 + 撤销 + 钉在桌面 + 复制
    """

    tool_changed = Signal(str)
    undo_clicked = Signal()
    save_clicked = Signal()
    copy_clicked = Signal()
    pin_clicked = Signal()   # v34 钉在桌面：把当前图像贴成桌面浮窗
    long_clicked = Signal()
    ocr_clicked = Signal()
    style_clicked = Signal()
    close_clicked = Signal()
    confirm_clicked = Signal()  # 选择阶段「确定」：进入程序窗口继续编辑
    # 整图变换（仅窗口化编辑器使用，截屏遮罩里通过 exclude 隐藏）
    rot_cw_clicked = Signal()
    rot_ccw_clicked = Signal()
    flip_h_clicked = Signal()
    flip_v_clicked = Signal()
    # VA54：布尔运算开关按钮向上弹出的命令组（union/subtract/intersect/xor）
    bool_op_requested = Signal(str)

    # 各阶段的主按钮顺序（"t:<工具>" / "a:<动作>" / "s:<分隔线序号>"）
    def __init__(self, parent: QWidget | None = None, exclude: Iterable[str] = ()) -> None:
        super().__init__(parent)
        # 纯 QWidget 需要这个属性，样式表里的 background 才会被绘制
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setFocusPolicy(Qt.NoFocus)
        self.setObjectName("dock")
        self.current = "select"
        self._phase = "full"

        excluded = set(exclude or ())
        self._excluded = excluded
        self._buttons: dict[str, QPushButton] = {}
        self._actions: dict[str, QPushButton] = {}
        self._tip_keys: dict[str, str] = {}
        self._separators: list[QLabel] = []
        self._order: list[tuple[str, str]] = []
        self._lay = QHBoxLayout(self)
        self._lay.setContentsMargins(9, 7, 9, 7)
        self._lay.setSpacing(3)

        for key, label in [("select", "选择")] + list(TOOLS):
            b = QPushButton()
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(t(label))
            b.setFocusPolicy(Qt.NoFocus)
            b.setIcon(toolbar_icon(key))
            b.setIconSize(QSize(19, 19))
            b.setFixedSize(38, 38)
            b.clicked.connect(lambda _=False, k=key: self._on_tool(k))
            self._lay.addWidget(b)
            self._buttons[key] = b
            self._tip_keys["tool:" + key] = label
            self._order.append(("t", key))
        # VA54：高级功能工具（金色 + 右下小圆点），只出现在窗口编辑器 Dock
        for key, label in PRO_TOOLS:
            b = QPushButton()
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(t(label) + "  · PRO 高级功能")
            b.setFocusPolicy(Qt.NoFocus)
            b.setProperty("kind", "pro")
            b.setIcon(toolbar_icon(key, "#1c1c1e"))
            b.setIconSize(QSize(19, 19))
            b.setFixedSize(38, 38)
            b.clicked.connect(lambda _=False, k=key: self._on_tool(k))
            self._buttons[key] = b
            self._tip_keys["tool:" + key] = label
        # VA54：布尔运算开关（多边形与裁剪之间）。不进 _buttons——
        # 它不参与工具互斥选中，只负责开合向上弹出的命令组。
        self._bool_ready = False
        self._bool_fly: BoolFlyout | None = None
        self._bool_btn = QPushButton()
        self._bool_btn.setCheckable(True)
        self._bool_btn.setCursor(Qt.PointingHandCursor)
        self._bool_btn.setFocusPolicy(Qt.NoFocus)
        self._bool_btn.setIcon(toolbar_icon("bool_group"))
        self._bool_btn.setIconSize(QSize(19, 19))
        self._bool_btn.setFixedSize(38, 38)
        self._bool_btn.setEnabled(False)
        self._bool_btn.clicked.connect(self._toggle_bool_fly)
        self._lay.addWidget(self._bool_btn)
        self._set_bool_tip()
        self._buttons["select"].setChecked(True)

        def add_sep() -> None:
            sep = QLabel("")
            sep.setFixedSize(1, 24)
            sep.setStyleSheet("QLabel { background:#e9e4dc; }")
            holder = QWidget(self)
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(4, 0, 4, 0)
            hl.addWidget(sep)
            self._lay.addWidget(holder)
            self._separators.append(sep)
            self._order.append(("s", str(len(self._separators) - 1)))
            sep._holder = holder        # 隐藏整条分隔线（含留白）

        def add_action(key: str, tip: str, sig: Signal, kind: str = "") -> None:
            b = QPushButton()
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(t(tip) + ("  · PRO 高级功能" if kind == "pro" else ""))
            b.setFocusPolicy(Qt.NoFocus)
            b.setIcon(toolbar_icon(
                key,
                "#ffffff" if kind == "primary" else ("#1c1c1e" if kind == "pro" else None),
            ))
            b.setIconSize(QSize(18, 18))
            if kind == "primary":
                b.setFixedHeight(38)
                b.setMinimumWidth(38)
            else:
                b.setFixedSize(38, 38)
            if kind:
                b.setProperty("kind", kind)
            b.clicked.connect(sig.emit)
            self._lay.addWidget(b)
            self._actions[key] = b
            self._tip_keys["action:" + key] = tip
            self._order.append(("a", key))

        add_sep()
        add_action("撤销", "撤销上一步标注 (Ctrl+Z)", self.undo_clicked)

        # 整图变换分组（仅窗口化编辑器使用；遮罩里隐藏）
        add_sep()
        add_action("顺旋", "顺时针旋转 90° (Ctrl+R)", self.rot_cw_clicked)
        add_action("逆旋", "逆时针旋转 90° (Ctrl+Shift+R)", self.rot_ccw_clicked)
        add_action("左右", "左右镜像 / 水平翻转 (Ctrl+H)", self.flip_h_clicked, "pro")
        add_action("上下", "上下镜像 / 垂直翻转 (Ctrl+Shift+H)", self.flip_v_clicked, "pro")

        add_sep()
        add_action("长截图", "滚动长截图", self.long_clicked, "pro")
        add_action("取字", "识别选区文字 (OCR)", self.ocr_clicked, "pro")
        add_action("保存", "另存为文件 (Ctrl+S)", self.save_clicked)

        add_sep()
        add_action("钉在桌面", "钉在桌面：把当前截图贴成可移动的浮窗", self.pin_clicked, "pro")
        add_action("复制", "复制到剪贴板 (Enter)", self.copy_clicked, "primary")

        add_sep()
        add_action("✕", "取消 (Esc)", self.close_clicked)
        add_action("确定", "确认选区，进入程序窗口继续编辑 (Enter)",
                   self.confirm_clicked, "primary")

        self.setStyleSheet(self._qss())
        self._apply_phase("full")
        LANG.changed.connect(self.retranslate_ui)

    # ---------------------------------------------------------------- 外观
    @staticmethod
    def _qss() -> str:
        return (
            "QWidget#dock { background:rgba(251,250,247,0.98);"
            " border:1px solid rgba(255,255,255,0.95); border-radius:20px; }"
            "QPushButton { background:transparent; border:none; border-radius:13px; }"
            "QPushButton:hover { background:#f5f0e8; }"
            "QPushButton:checked { background:#f97316; }"
            'QPushButton[kind="primary"] { background:#1c1c1e; color:#ffffff;'
            " padding:0 15px; font-size:13px; font-weight:600; border-radius:13px; }"
            'QPushButton[kind="primary"]:hover { background:#34302c; }'
            # v44：高级功能金色底 + 深墨图标（PRO 标识，功能不变）
            'QPushButton[kind="pro"] { background:#e8a33d; border:none; border-radius:13px; }'
            'QPushButton[kind="pro"]:hover { background:#d99426; }'
            'QPushButton[kind="pro"]:checked { background:#c9821c; }'
        )

    # ---------------------------------------------------------------- 阶段
    def set_phase(self, phase: str) -> None:
        """切换按钮组合与顺序（full / confirm / dock）。"""
        if phase == self._phase:
            self._apply_phase(phase)
            return
        self._phase = phase
        self._apply_phase(phase)

    def _apply_phase(self, phase: str) -> None:
        # VA54：多边形紧跟椭圆，其后是裁剪 / 抠图，再接-arrow 等原有工具
        pro_keys = [k for k, _ in PRO_TOOLS]
        tools = (
            [("t", "select"), ("t", "rect"), ("t", "ellipse"),
             ("t", "polygon"), ("b", "bool")]
            + [("t", k) for k in pro_keys]
            + [("t", k) for k, _ in TOOLS
               if k not in ("rect", "ellipse", "polygon")]
        )
        if phase == "confirm":
            # v43：「确定 / 复制 / 钉在桌面 / 取消」——确定排最左便于浮在鼠标下直接点，
            # 去掉取字（OCR 入口在主窗口与编辑器顶栏都有，确认条不再重复）。
            order = [("a", "确定"), ("a", "复制"), ("a", "钉在桌面"),
                     ("s", "4"), ("a", "✕")]
        elif phase == "dock":
            order = tools + [("s", "0"), ("a", "撤销")]
            # v41：钉在桌面 / 复制已上移到顶部图标栏，编辑器 Dock 不再重复；
            # 两者都排除时连分隔线一起去掉，避免留下一条悬空的竖线。
            tail = [("a", k) for k in ("钉在桌面", "复制")
                    if k not in self._excluded]
            if tail:
                order += [("s", "3")] + tail
        else:
            order = list(self._order)
            order = [tok for tok in order if tok[1] not in self._excluded]

        # 先全部收起，再按顺序重新摆一遍
        for b in self._buttons.values():
            b.hide()
        for b in self._actions.values():
            b.hide()
        self._bool_btn.hide()
        for sep in self._separators:
            sep._holder.hide()

        self._visible = []
        for kind, name in order:
            if kind == "t":
                b = self._buttons.get(name)
                if b is not None and phase != "confirm":
                    b.show()
                    self._visible.append(b)
            elif kind == "b":
                if phase != "confirm":
                    self._bool_btn.show()
                    self._visible.append(self._bool_btn)
            elif kind == "a":
                b = self._actions.get(name)
                if b is not None and name not in self._excluded:
                    b.show()
                    self._visible.append(b)
            else:
                idx = int(name)
                if idx < len(self._separators):
                    holder = self._separators[idx]._holder
                    holder.show()
                    self._visible.append(holder)

        # 复制按钮：确认态只留图标，编辑器 Dock 里是带文字的深色主按钮
        copy_b = self._actions.get("复制")
        if copy_b is not None:
            if phase == "dock":
                copy_b.setText(t("复制"))
                copy_b.setIcon(toolbar_icon("复制", "#ffffff"))
                copy_b.setProperty("kind", "primary")
                copy_b.setMinimumWidth(38)
                copy_b.setMaximumWidth(16777215)
                copy_b.setFixedHeight(38)
                copy_b.adjustSize()
                copy_b.style().unpolish(copy_b)
                copy_b.style().polish(copy_b)
            else:
                copy_b.setText("")
                copy_b.setIcon(toolbar_icon("复制"))
                copy_b.setProperty("kind", "")
                copy_b.setFixedSize(38, 38)
                copy_b.style().unpolish(copy_b)
                copy_b.style().polish(copy_b)
        conf_b = self._actions.get("确定")
        if conf_b is not None and phase == "confirm":
            conf_b.setText(t("确定"))
            conf_b.setStyleSheet(self._qss())
            conf_b.adjustSize()
        self._relayout(self._visible)
        self.adjustSize()

    def _relayout(self, widgets: list[QWidget]) -> None:
        while self._lay.count():
            item = self._lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.setParent(self)
        for w in widgets:
            self._lay.addWidget(w)

    def set_confirm_mode(self, on: bool) -> None:
        """选择阶段（确认前）：只留「确定 / 复制 / 钉在桌面 / ✕取消」。"""
        self.set_phase("confirm" if on else self._phase)

    def set_confirm_tip(self, text_key: str) -> None:
        """切换「确定」按钮的提示文案（长截图流程与常规编辑流程不同）。"""
        self._tip_keys["action:确定"] = text_key
        btn = self._actions.get("确定")
        if btn is not None:
            btn.setToolTip(t(text_key))

    def retranslate_ui(self, _code: str = "") -> None:
        """图标 key 保持中文不变，只刷新按钮提示文字。"""
        for key, text_key in self._tip_keys.items():
            kind, _, name = key.partition(":")
            btn = self._buttons.get(name) if kind == "tool" else self._actions.get(name)
            if btn is not None:
                is_pro = btn.property("kind") == "pro"
                btn.setToolTip(t(text_key) + ("  · PRO 高级功能" if is_pro else ""))
        if self._phase == "dock":
            copy_b = self._actions.get("复制")
            if copy_b is not None:
                copy_b.setText(t("复制"))
        conf_b = self._actions.get("确定")
        if conf_b is not None and self._phase == "confirm":
            conf_b.setText(t("确定"))
        self._set_bool_tip()

    def _on_tool(self, key: str) -> None:
        # 粘滞工具：再次点击当前已激活的绘制工具 = 取消该命令，回到「选择」态。
        if key == self.current:
            key = "select"
        for k, b in self._buttons.items():
            b.setChecked(k == key)
        self.current = key
        self.tool_changed.emit(key)

    # -------------------------------------------------- VA54 布尔运算开关
    def set_bool_ready(self, ok: bool) -> None:
        """≥2 个封闭图形被选中时点亮布尔开关，否则置灰并收起弹出组。"""
        self._bool_ready = bool(ok)
        self._bool_btn.setEnabled(self._bool_ready)
        if not self._bool_ready and self._bool_fly is not None \
                and self._bool_fly.isVisible():
            self._bool_fly.close()
        self._set_bool_tip()

    def _set_bool_tip(self) -> None:
        tip = t("布尔运算")
        if not self._bool_ready:
            tip += "\n" + t("按住 Ctrl 或 Shift 点击另一个封闭图形，可多选")
        self._bool_btn.setToolTip(tip)

    def _toggle_bool_fly(self, checked: bool) -> None:
        if self._bool_fly is None:
            self._bool_fly = BoolFlyout(self)
            self._bool_fly.op_requested.connect(self.bool_op_requested)
            self._bool_fly.closed.connect(
                lambda: self._bool_btn.setChecked(False))
        if self._bool_fly.isVisible():
            self._bool_fly.close()
            return
        if not self._bool_ready:
            self._bool_btn.setChecked(False)
            return
        self._bool_btn.setChecked(True)
        fly = self._bool_fly
        fly.adjustSize()
        fly.move(self._bool_btn.mapToGlobal(QPoint(1, -fly.height() - 6)))
        fly.show()


class ModeStrip(QWidget):
    """遮罩顶部的模式切换条（设计稿第 3 屏 .modestrip）。

    三个模式图标 + 一句操作提示；点图标就地切换截图模式，不必退出重来。
    """

    mode_selected = Signal(str)

    HINTS = {
        "rect": "框选模式 · 拖动选区或控制点微调 · Esc 取消",
        "window": "窗口模式 · 单击目标窗口确认 · Esc 取消",
        "fullscreen": "全屏模式 · 已选中整块桌面 · 点确定继续",
    }

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setObjectName("modestrip")
        self.setFocusPolicy(Qt.NoFocus)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 5, 12, 5)
        lay.setSpacing(2)
        self._btns: dict[str, IconButton] = {}
        for mode, icon_name in (("rect", "region"), ("window", "window"),
                                ("fullscreen", "fullscreen")):
            b = IconButton(icon_name, "", self, size=30, radius=9, icon_size=15,
                           stroke=1.8, active_bg=SOFT, active_color=ORANGE)
            b.setCheckable(True)
            b.set_dot(False)
            b.clicked.connect(lambda _=False, m=mode: self._pick(m))
            lay.addWidget(b, 0, Qt.AlignVCenter)
            self._btns[mode] = b
        self._hint = QLabel("", self)
        self._hint.setStyleSheet(
            f"color:{INK2};font-size:11px;background:transparent;padding-left:6px;"
            f"{FONT_QSS}"
        )
        lay.addWidget(self._hint, 0, Qt.AlignVCenter)
        self.setStyleSheet(
            "QWidget#modestrip { background:rgba(251,250,247,0.95);"
            " border:1px solid rgba(255,255,255,0.9); border-radius:14px; }"
        )
        self.set_mode("rect")
        LANG.changed.connect(self.retranslate_ui)

    def _pick(self, mode: str) -> None:
        self.set_mode(mode)
        self.mode_selected.emit(mode)

    def set_mode(self, mode: str) -> None:
        mode = mode if mode in self._btns else "rect"
        for m, b in self._btns.items():
            b.setChecked(m == mode)
        self._hint.setText(t(self.HINTS[mode]))
        self.adjustSize()

    def retranslate_ui(self, _code: str = "") -> None:
        mode = next((m for m, b in self._btns.items() if b.isChecked()), "rect")
        self.set_mode(mode)


# ---------------------------------------------------------------------------
class Overlay(QWidget):
    """
    全屏遮罩：框选 → 调整 → 标注 → 完成。

    信号：
        done(QImage)          用户完成，交付最终图像
        cancelled()           用户取消
        long_shot(QRect)      请求对选区做长截图（逻辑坐标）
        ocr(QImage)           请求对选区做 OCR
        saved(QImage)         用户点了保存（由宿主决定写到哪）
    """

    done = Signal(QImage)
    cancelled = Signal()
    long_shot = Signal(QRect)
    # v52 录屏：确认选区后发局部逻辑矩形，宿主换算物理区域后开始录制
    record_selected = Signal(QRect)
    ocr = Signal(QImage)
    save_requested = Signal(QImage)
    # 确认阶段点「复制」：只把原图交给宿主放进剪贴板并关闭遮罩，不打开编辑器
    copy_only = Signal(QImage)
    # v34 钉在桌面：把「当前截图结果（含标注）」贴成桌面浮窗并收起截图界面
    pin_requested = Signal(QImage)
    # 全屏模式双击：把整张截图（物理图 + 已转物理坐标的标注）交给窗口化编辑器
    to_editor = Signal(QImage, list)

    def __init__(self, base_image: QImage, dpr: float = 1.0) -> None:
        super().__init__(
            None, Qt.Window | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint
        )
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.CrossCursor)
        # v28 输入门闩：默认开放，不破坏「直接构造 Overlay」的离屏自测用法。
        # 只有真实截图流程由宿主 lock_input() 上闩，首帧画面画完自动解锁。
        self._ready = True
        # 关键：paintEvent 会完整覆盖整个窗口，禁止 Qt 先擦背景。
        # 否则顶层窗口拖动框选时会被反复清空，导致选区"不动态显示"/闪烁。
        self.setAttribute(Qt.WA_OpaquePaintEvent, True)
        self.setAttribute(Qt.WA_NoSystemBackground, True)

        self.base = base_image            # 物理像素原图
        self.dpr = dpr or 1.0
        # 预生成「选区高亮底图」与「压暗底图」的逻辑尺寸版本，
        # 避免 paintEvent 每帧都把物理尺寸图缩放到逻辑尺寸（高分屏卡顿主因）。
        # 先缩放再压暗：压暗只需在较小的逻辑尺寸图上做一次，
        # 比「物理图上压暗 + 再缩放」少一次全屏拷贝和一次全屏缩放。
        self.base_logical = self._scale_to_logical(base_image)
        self.dim_logical = self._make_dim(self.base_logical)

        self.sel: QRect | None = None     # 逻辑坐标选区
        self.shapes: list[Shape] = []
        self._draft: Shape | None = None
        self._tool = "select"

        # 当前样式：新建标注使用这些值；样式面板可实时修改
        self._color = QColor(DEFAULT_PEN)
        self._width = PEN_WIDTH
        self._font_size = FONT_SIZE
        self._bg_color: QColor | None = None
        self._bg_border = False
        self._bg_border_color: QColor | None = QColor("#ff000000")
        self._bg_border_width = 2
        self._bg_border_style = "solid"
        self._line_style = "solid"
        # 新建画笔 / 直线的默认端点箭头（也可在样式面板里对选中项单独改）
        self._pen_arrow_start = False
        self._pen_arrow_end = False

        # 当前选中的标注（用于"确定前修改已有标注"）
        self._selected: Shape | None = None

        self._mode = "idle"               # idle | picking | selecting | editing
        self.capture_mode = "rect"        # rect | window | fullscreen
        self.long_mode = False            # 独立「滚动长截图」命令：框选→确定→直接拼接
        self.record_mode = False          # v52 录屏：选区确定后交给宿主开始录制
        self.auto_ocr = False             # v38：选区一确定就自动取字（快捷入口）
        # 遮罩上的提示文字在 paintEvent 里现取 t()，语言切换后需触发重绘
        LANG.changed.connect(self.update)
        self._window_picker = None        # callable(pos) -> (QRect, title[, hwnd]) | QRect | None
        self._window_regrab = None        # v35: callable(hwnd) -> QImage | None，选中窗口后重抓底图
        self._hover_hwnd: int = 0         # v35: 当前悬停窗口句柄
        self._hover_rect: QRect | None = None
        self._confirm_mode = False        # 选择完成、仅显示「确定/取消」的阶段
        # v42：选择完成瞬间的鼠标位置（逻辑坐标）。确认条浮在其附近，
        # 首次定位后固定不再漂移；为 None 时（如未传 near）退回选区外侧定位。
        self._confirm_pos: QPoint | None = None
        self._hover_title = ""
        self._last_pick_time = 0.0
        self._last_pick_pos = QPoint(-9999, -9999)
        self._drag_origin: QPoint | None = None
        self._move_origin: QPoint | None = None
        self._resize_edge = ""            # n/s/e/w/ne/nw/se/sw
        self._sel_at_drag_start: QRect | None = None
        self._drag_shape: Shape | None = None        # 正在拖动的标注
        self._drag_shape_origin: QPoint | None = None  # 拖动起点
        self._drag_shape_snapshot: dict | None = None  # 标注几何初始快照
        self._reshape_arrow: Shape | None = None     # 正在拉伸端点的箭头
        self._reshape_which = ""                     # "start" / "end"
        # 选中矩形 / 椭圆后拖四角缩放
        self._resize_shape: Shape | None = None
        self._resize_shape_corner = ""               # nw / ne / se / sw
        self._resize_shape_base: QRect | None = None  # 拖动开始时的 rect 快照
        self._resize_shape_center = QPointF()         # 拖动开始时的旋转中心
        self._resize_shape_angle = 0.0               # 拖动开始时的角度
        # 拖动旋转柄旋转矩形 / 椭圆 / 文字
        self._rotating_shape: Shape | None = None
        self._rotate_base_angle = 0.0
        self._rotate_start_pos = QPoint()
        self._rotate_center = QPointF()

        # --- 重绘节流 / 脏区跟踪 ---
        self._last_repaint = 0.0                  # time.monotonic() 秒
        self._pending_repaint = False             # 是否已排了补画定时器
        self._dirty: QRect | None = None          # 节流期间累积的待重绘区域
        self._last_painted_sel: QRect | None = None  # 上一次实际画出的选区（用于擦残影）
        self._cursor_cache = Qt.CrossCursor      # __init__ 里已设为十字
        self._label_font = QFont("", 10)
        self._label_cache: tuple[str, int, int] | None = None  # (文本, 宽, 高)

        self.mode_strip = ModeStrip(self)
        self.mode_strip.hide()
        self.mode_strip.mode_selected.connect(self._switch_mode)

        self.toolbar = Toolbar(self, exclude=TRANSFORM_ACTIONS)
        self.toolbar.hide()
        self.toolbar.tool_changed.connect(self._set_tool)
        self.toolbar.undo_clicked.connect(self.undo)
        self.toolbar.close_clicked.connect(self.cancel)
        self.toolbar.copy_clicked.connect(self._copy_only)
        self.toolbar.pin_clicked.connect(self._pin_only)
        self.toolbar.save_clicked.connect(lambda: self.save_requested.emit(self.compose()))
        # 旧工具条「长截图」按钮：确认模式下被 set_confirm_mode(True) 隐藏，
        # 现已由主窗口 / 托盘的独立命令取代。保留作兼容入口：它同样发
        # Overlay 局部逻辑选区，与 _confirm 的长截图分支语义一致。
        self.toolbar.long_clicked.connect(lambda: self.long_shot.emit(QRect(self.sel) if self.sel else QRect()))
        self.toolbar.ocr_clicked.connect(lambda: self.ocr.emit(self.raw_crop()))
        self.toolbar.style_clicked.connect(self._toggle_style_panel)
        self.toolbar.confirm_clicked.connect(self._confirm)

        self.style_panel = StylePanel(self, show_pen_arrows=True)
        self.style_panel.hide()
        self.style_panel.style_changed.connect(self._apply_style)

        # 取字：逐行盖回原文位置的覆盖层 + 识别中/降级用的浮层面板，
        # 两者都是普通子控件，稳定浮在遮罩上方且不会被置顶窗口遮挡。
        self.ocr_panel = OcrPanel(self)
        self.ocr_panel.hide()
        self.ocr_panel.closed.connect(self.hide_ocr_panel)
        self.ocr_layer = OcrLayer(self)
        self.ocr_layer.hide()
        self.ocr_layer.closed.connect(self.hide_ocr_panel)

        self._text_edit: QLineEdit | None = None
        self._editing_shape: Shape | None = None

    # ---------------------------------------------------------------- 工具
    @staticmethod
    def _make_dim(img: QImage) -> QImage:
        out = img.copy()
        p = QPainter(out)
        p.fillRect(out.rect(), QColor(0, 0, 0, DIM_ALPHA))
        p.end()
        return out

    def _scale_to_logical(self, img: QImage) -> QImage:
        """把物理像素图一次性缩到逻辑尺寸，供 paintEvent 直接 1:1 绘制。"""
        d = self.dpr
        if abs(d - 1.0) < 1e-6:
            return img
        w = max(1, int(round(img.width() / d)))
        h = max(1, int(round(img.height() / d)))
        return img.scaled(w, h, Qt.IgnoreAspectRatio, Qt.FastTransformation)

    def to_phys(self, r: QRect) -> QRect:
        d = self.dpr
        return QRect(
            int(round(r.x() * d)),
            int(round(r.y() * d)),
            max(1, int(round(r.width() * d))),
            max(1, int(round(r.height() * d))),
        )

    # ------------------------------------------------------------ 截图模式
    def set_long_mode(self, on: bool = True, window_picker=None) -> None:
        """切换为独立「滚动长截图」流程：悬停高亮窗口 → 单击即自动滚屏拼接。

        与旧版不同，这里**不框选、不点「确定」**：单击目标窗口后立刻把
        它的客户区矩形交给宿主启动拼接，滚动过程中的左键 / 右键 / 打勾
        才控制暂停与结束。

        window_picker 为 None 时（例如某些自测场景没有 Win32 窗口枚举）
        退回框选 + 确定的兼容路径，避免卡在 picking 状态无法操作。
        """
        self.long_mode = on
        self.auto_ocr = False
        self.sel = None
        self.shapes.clear()
        self._selected = None
        self._window_regrab = None       # 长截图自行逐帧抓图，不需要重抓底图
        self._hover_hwnd = 0
        self._hover_rect = None
        self._hover_title = ""
        self._last_pick_time = 0.0
        self._last_pick_pos = QPoint(-9999, -9999)
        self.toolbar.set_confirm_tip(
            "开始滚动拼接 (Enter)" if on else "确认选区，进入程序窗口继续编辑 (Enter)"
        )
        if on:
            self.mode_strip.hide()
        else:
            self._place_strip()
            self.mode_strip.show()
            self.mode_strip.raise_()
        if on and window_picker is not None:
            self.capture_mode = "window"
            self._window_picker = window_picker
            self._mode = "picking"
        else:
            self.capture_mode = "rect"
            self._window_picker = None
            self._mode = "idle"
        self.update()

    def lock_input(self) -> None:
        """v28：遮罩 show 之前上闩，暂时屏蔽鼠标输入与十字光标。

        遮罩 show() 后窗口立即可收鼠标事件、光标立刻变十字，但首帧画面还在
        事件循环里排队绘制。快速拖动时输入会跑在画面前面，出现「选区已完成、
        画面才跳出来」的错位。上闩后等首帧真正画完（paintEvent 里调
        unlock_input）再开放输入，保证「看到画面」先于「能操作画面」。
        """
        self._ready = False
        # 准备阶段用等待光标，明确告诉用户画面还在加载
        self.setCursor(Qt.WaitCursor)
        self._cursor_cache = Qt.WaitCursor
        # 兜底：万一 paintEvent 因异常未走到解锁分支，200ms 后强制解锁，
        # 绝不让用户卡在「画面已出却不能操作」的状态。unlock_input 幂等。
        QTimer.singleShot(200, self.unlock_input)

    def unlock_input(self) -> None:
        """首帧绘制完成后调用：恢复十字光标并开放鼠标输入（幂等）。"""
        if self._ready:
            return
        self._ready = True
        self.setCursor(Qt.CrossCursor)
        self._cursor_cache = Qt.CrossCursor

    def set_window_regrab(self, regrab=None) -> None:
        """v35：设置「选中窗口后重抓底图」回调。

        regrab(hwnd:int) -> QImage | None。返回新的物理像素底图时，Overlay
        会原子替换 base / base_logical / dim_logical，使后续裁剪取到点击
        瞬间的最新画面（而不是进入截图模式时的旧快照）。
        """
        self._window_regrab = regrab

    def update_base(self, img: QImage) -> bool:
        """v35：替换截图底图并同步预生成图（纯逻辑方法，便于自测）。"""
        if img is None or img.isNull():
            return False
        self.base = img
        self.base_logical = self._scale_to_logical(img)
        self.dim_logical = self._make_dim(self.base_logical)
        self.update()
        return True

    def set_record_mode(self, on: bool = True, window_picker=None,
                        mode: str = "rect") -> None:
        """v52：切换为录屏选区流程。框选松开 / 窗口单击即发 record_selected。

        与长截图一样复用 Overlay 的框选 / 窗口高亮交互，但确认后不进编辑器，
        而是把局部逻辑矩形交给宿主换算物理区域并开始录制。

        v53.3：mode 为录屏方式——"rect" 拖动框选；"window" 悬停高亮窗口、
        单击即录（与长截图同款 picking 交互；没有 window_picker 时退回框选）。
        """
        self.record_mode = on
        self.long_mode = False
        self.auto_ocr = False
        self.sel = None
        self.shapes.clear()
        self._selected = None
        self._window_regrab = None
        self._hover_hwnd = 0
        self._hover_rect = None
        self._hover_title = ""
        self._last_pick_time = 0.0
        self._last_pick_pos = QPoint(-9999, -9999)
        self.toolbar.set_confirm_tip(
            "开始录屏 (Enter)" if on else "确认选区，进入程序窗口继续编辑 (Enter)"
        )
        if on:
            if mode == "window" and window_picker is not None:
                # 窗口录屏：进入 picking 态，悬停高亮窗口，单击 / 回车即录
                self.capture_mode = "window"
                self._window_picker = window_picker
                self._mode = "picking"
            else:
                self.capture_mode = "rect"
                self._window_picker = None
                self._mode = "idle"
            self.mode_strip.hide()
        else:
            self.capture_mode = "rect"
            self._window_picker = None
            self._mode = "idle"
            self._place_strip()
            self.mode_strip.show()
            self.mode_strip.raise_()
        self.update()

    def set_capture_mode(self, mode: str, window_picker=None) -> None:
        """在 setGeometry 之后、show 之前调用。

        rect       —— 用户拖动框选（默认）
        window     —— 悬停高亮窗口、单击确认；window_picker 返回该窗口矩形
        fullscreen —— 直接选中整个虚拟屏幕（含多显示器）
        """
        self.capture_mode = mode if mode in ("rect", "window", "fullscreen") else "rect"
        self.auto_ocr = False
        self._window_picker = window_picker
        self._window_regrab = None       # 切换到新模式：清掉上次的回调
        self._hover_hwnd = 0
        self.sel = None
        self.shapes.clear()
        self._selected = None
        self._hover_rect = None
        self._hover_title = ""
        self._last_pick_time = 0.0
        self._last_pick_pos = QPoint(-9999, -9999)
        if self.capture_mode == "fullscreen":
            self._apply_selection(QRect(0, 0, self.width(), self.height()))
        elif self.capture_mode == "window" and window_picker is not None:
            self._mode = "picking"
            self.update()
        else:
            if self.capture_mode == "window":
                # 没有窗口探测能力就退回框选，避免卡在 picking 无法操作
                self.capture_mode = "rect"
            self._mode = "idle"
            self.update()
        if not self.long_mode:
            self.mode_strip.set_mode(self.capture_mode)
            self._place_strip()
            self.mode_strip.show()
            self.mode_strip.raise_()

    def _apply_selection(self, r: QRect, near: QPoint | None = None) -> None:
        """把矩形直接确定为选区并进入编辑态（框选 / 窗口 / 全屏共用）。

        near 为「选择结束时鼠标所在位置」（框选松开点 / 窗口点击点）。
        用于把「确定」按钮浮在鼠标附近，方便立即点选；之后不再随鼠标漂移。
        """
        r = self._clamp_to_widget(r.normalized())
        if r.width() < MIN_SELECT or r.height() < MIN_SELECT:
            self._mode = "idle"
            self.sel = None
            self.update()
            return
        self.sel = r
        self._mode = "editing"
        self._confirm_mode = True
        # v42：记住选择结束时的鼠标位置，确认条据此浮在鼠标旁（见 _place_toolbar）
        self._confirm_pos = QPoint(near) if near is not None else None
        # 选择阶段只给「确定 / 取消」：标注等其它操作移到程序窗口里做
        self.toolbar.set_confirm_mode(True)
        self._place_toolbar(near=near)
        self.toolbar.show()
        self.toolbar.raise_()
        self.setFocus()
        self.toolbar.setFocusPolicy(Qt.NoFocus)
        self._set_tool("select")
        self.toolbar._on_tool("select")
        self.update()
        if self.auto_ocr:
            QTimer.singleShot(0, self._auto_ocr_now)

    def set_auto_ocr(self, on: bool = True) -> None:
        """选区确定后立即取字（主窗口「OCR 取字」快捷入口用）。"""
        self.auto_ocr = bool(on)
        if on and self.sel and self._mode == "editing":
            QTimer.singleShot(0, self._auto_ocr_now)

    def _auto_ocr_now(self) -> None:
        if not self.auto_ocr or not self.sel or self._ocr_active():
            return
        self.ocr.emit(self.raw_crop())

    def _update_hover(self, pos: QPoint, force: bool = False) -> None:
        """窗口模式：查询鼠标下的窗口并刷新高亮。枚举窗口较贵，做 50ms 节流。"""
        if self._window_picker is None:
            return
        now = time.monotonic()
        if not force and (
            (now - self._last_pick_time) * 1000.0 < 50.0
            and (pos - self._last_pick_pos).manhattanLength() < 8
        ):
            return
        self._last_pick_time = now
        self._last_pick_pos = QPoint(pos)
        result = self._window_picker(pos)
        hwnd = 0
        if isinstance(result, tuple):
            rect = result[0] if result else None
            title = result[1] if len(result) > 1 else ""
            hwnd = result[2] if len(result) > 2 else 0
        else:
            rect, title = result, ""
        if rect is not None:
            rect = self._clamp_to_widget(QRect(rect).normalized())
        if (
            rect == self._hover_rect
            and (title or "") == self._hover_title
            and hwnd == self._hover_hwnd
        ):
            return
        self._hover_rect = rect
        self._hover_title = title or ""
        self._hover_hwnd = hwnd
        self.update()

    def _regrab_for_window(self, hwnd: int = 0) -> bool:
        """v35：选中窗口瞬间重抓一帧底图，避免截到进入截图模式时的旧画面。

        回调由宿主提供（负责前置目标窗口、临时隐藏遮罩、重新抓屏）。任何
        异常都吞掉并保留旧底图，保证功能降级后截图仍可用。
        """
        cb = getattr(self, "_window_regrab", None)
        if cb is None:
            return False
        try:
            fresh = cb(hwnd)
        except Exception:  # noqa: BLE001
            return False
        return self.update_base(fresh)

    def _set_tool(self, key: str) -> None:
        self._tool = key
        # 马赛克没有可调样式：切到马赛克工具时立刻收起已打开的样式面板
        if key == "mosaic":
            self.style_panel.hide()
        if key == "text":
            cur = Qt.IBeamCursor
        elif key == "select":
            cur = Qt.SizeAllCursor if self.sel else Qt.CrossCursor
        else:
            # v36：绘图工具未按下时不显示“+”，用普通箭头；
            # 实际按下开始绘制时才临时切回十字
            cur = Qt.ArrowCursor
        if cur != self._cursor_cache:
            self.setCursor(cur)
            self._cursor_cache = cur
        self.update()

    def undo(self) -> None:
        if self.shapes:
            self.shapes.pop()
            self._selected = None
            self.update()

    # ------------------------------------------------------------ 样式
    def _style_panel_allowed(self) -> bool:
        """马赛克不需要样式面板：马赛克工具激活或选中马赛克标注时都不显示。"""
        if getattr(self, "_tool", "") == "mosaic":
            return False
        sel = getattr(self, "_selected", None)
        return not (sel is not None and getattr(sel, "kind", "") == "mosaic")

    def _toggle_style_panel(self) -> None:
        if not self._style_panel_allowed():
            self.style_panel.hide()
            return
        if self.style_panel.isVisible():
            self.style_panel.hide()
            return
        self._refresh_style_panel()
        self._place_style_panel()
        self.style_panel.show()
        self.style_panel.raise_()

    def _refresh_style_panel(self) -> None:
        """把当前状态（选中标注优先，否则用默认值）回填到样式面板。"""
        defaults = {
            "color": self._color,
            "width": self._width,
            "font_size": self._font_size,
            "bg_color": self._bg_color,
            "bg_border": self._bg_border,
            "bg_border_color": self._bg_border_color,
            "bg_border_width": self._bg_border_width,
            "bg_border_style": self._bg_border_style,
            "line_style": self._line_style,
            "pen_arrow_start": self._pen_arrow_start,
            "pen_arrow_end": self._pen_arrow_end,
        }
        self.style_panel.set_state(self._selected, defaults)

    def _place_style_panel(self) -> None:
        if not self.sel:
            return
        self.style_panel.adjustSize()
        sp = self.style_panel.sizeHint()
        gap = 8
        # 优先放选区上方（避免与底部工具栏重叠）；上方不够就放右侧
        x = self.sel.left()
        y = self.sel.top() - sp.height() - gap
        if y < 0:
            x = self.sel.right() + gap
            y = self.sel.top()
        if x + sp.width() > self.width():
            x = self.sel.left()
            y = self.sel.bottom() + gap
        x = max(0, x)
        y = max(0, y)
        self.style_panel.setGeometry(x, y, sp.width(), sp.height())

    # ------------------------------------------------------------ 取字结果
    def _ocr_active(self) -> bool:
        """识别中 / 结果展示中：遮罩的鼠标键盘交互都让给取字层。"""
        return self.ocr_panel.isVisible() or self.ocr_layer.isVisible()

    def _place_ocr_panel(self) -> None:
        """优先放选区上方且不遮原图；空间不够依次退到右侧、下方，最后才覆盖在图上。"""
        if not self.sel:
            return
        gap = 8
        h_min = 180          # 标题 + 编辑框 + 按钮 + 内边距的最小可用高度
        sw, sh = self.width(), self.height()
        sel = self.sel.normalized()
        w = min(max(360, min(640, sel.width())), max(240, sw - 16))
        h_max = max(h_min, sh - 16)

        # 1) 选区上方：按可用空间压缩高度，保证面板完整落在原图之外
        avail = sel.top() - gap
        if avail >= h_min:
            h = min(300, avail, h_max)
            x = max(0, min(sel.left(), sw - w))
            self.ocr_panel.setGeometry(x, sel.top() - h - gap, w, h)
            return

        # 2) 右侧 → 3) 下方 → 4) 实在放不下才贴着选区浮在图上
        h = min(300, max(220, sel.height() // 2), h_max)
        if sel.right() + gap + w <= sw:
            x, y = sel.right() + gap, max(0, min(sel.top(), sh - h))
        elif sel.bottom() + gap + h <= sh:
            x, y = max(0, min(sel.left(), sw - w)), sel.bottom() + gap
        else:
            x = max(0, min(sel.left(), sw - w))
            y = max(0, min(sel.top(), sh - h))
        self.ocr_panel.setGeometry(x, y, w, h)

    def _show_ocr_panel(self) -> None:
        self._place_ocr_panel()
        self.ocr_panel.show()
        self.ocr_panel.raise_()

    def show_ocr_busy(self) -> None:
        """点「取字」后：收起工具条/样式面板，浮出识别中提示，遮罩保持显示。"""
        self._commit_text()
        self.toolbar.hide()
        self.style_panel.hide()
        self.ocr_layer.hide()
        self.ocr_panel.set_busy()
        self._show_ocr_panel()

    def show_ocr_lines(self, lines: list, backend: str = "") -> None:
        """方案 B：把每行文字按识别框盖回原文位置，可就地拖选 / 复制。"""
        if not self.sel:
            return
        usable = [d for d in lines if isinstance(d, dict) and d.get("box")]
        if not usable:
            # 后端没有位置信息（Windows OCR / Tesseract 兜底）时降级成整块
            # 文本面板，保证「可选取、可复制」不丢。
            self.show_ocr_result(_ocr_copy_text(lines), backend)
            return

        self._commit_text()
        self.toolbar.hide()
        self.style_panel.hide()
        self.ocr_panel.hide()
        sel = self.sel.normalized()
        # 覆盖层与遮罩等大；行块坐标已经是遮罩的逻辑坐标
        self.ocr_layer.setGeometry(0, 0, self.width(), self.height())
        self.ocr_layer.set_lines(lines, sel, self.dpr, backend)
        self.ocr_layer.place_bar(sel)
        self.ocr_layer.show()
        self.ocr_layer.raise_()
        self.ocr_layer.arm()
        if self._cursor_cache != Qt.ArrowCursor:
            self.setCursor(Qt.ArrowCursor)
            self._cursor_cache = Qt.ArrowCursor

    def show_ocr_result(self, text: str, backend: str = "") -> None:
        """降级路径：无坐标时用整块文本面板展示。"""
        self.ocr_layer.hide()
        self.ocr_panel.set_result(text, backend)
        self._show_ocr_panel()
        # 让 Ctrl+A / Ctrl+C 直接作用于结果文本，而不是落到遮罩上
        self.ocr_panel.focus_edit()

    def show_ocr_message(self, msg: str) -> None:
        """识别失败 / 空结果时的轻提示，不弹模态框打断截图。"""
        self.ocr_layer.hide()
        self.ocr_panel.set_message(msg)
        self._show_ocr_panel()

    def hide_ocr_panel(self) -> None:
        """复制完成 / 点关闭 / Esc：收起取字层，恢复工具条与正常编辑态。"""
        self.ocr_panel.hide()
        self.ocr_layer.hide()
        if self.sel:
            self._place_toolbar()
            self.toolbar.show()
            self.toolbar.raise_()
        if self._selected and self._style_panel_allowed():
            self._place_style_panel()
            self.style_panel.show()
            self.style_panel.raise_()
        else:
            self.style_panel.hide()
        self._set_tool(self._tool)      # 把光标从箭头改回绘制/选择态
        self.setFocus()
        self.update()

    def _apply_style(self, changes: dict) -> None:
        """样式面板的增量修改：更新当前样式，并应用到选中标注。"""
        # 先更新全局默认样式（新建标注会用这些值）
        if "color" in changes:
            self._color = QColor(changes["color"])
        if "width" in changes:
            self._width = int(changes["width"])
        if "font_size" in changes:
            self._font_size = int(changes["font_size"])
        if "line_style" in changes:
            self._line_style = changes["line_style"]
        if "bg_color" in changes:
            bg = changes["bg_color"]
            self._bg_color = QColor(bg) if bg else None
        if "bg_border" in changes:
            self._bg_border = bool(changes["bg_border"])
        if "bg_border_color" in changes:
            bc = changes["bg_border_color"]
            self._bg_border_color = QColor(bc) if bc else None
        if "bg_border_width" in changes:
            self._bg_border_width = int(changes["bg_border_width"])
        if "bg_border_style" in changes:
            self._bg_border_style = changes["bg_border_style"]
        if "pen_arrow_start" in changes:
            self._pen_arrow_start = bool(changes["pen_arrow_start"])
        if "pen_arrow_end" in changes:
            self._pen_arrow_end = bool(changes["pen_arrow_end"])

        # 应用到选中标注
        if self._selected:
            s = self._selected
            if "color" in changes:
                s.color = QColor(changes["color"])
            if "width" in changes:
                s.width = int(changes["width"])
            if "font_size" in changes:
                s.font_size = int(changes["font_size"])
            if "bold" in changes:
                s.bold = bool(changes["bold"])
            if "line_style" in changes:
                s.line_style = changes["line_style"]
            if "bg_color" in changes:
                s.bg_color = QColor(changes["bg_color"]) if changes["bg_color"] else None
            if "bg_border" in changes:
                s.bg_border = bool(changes["bg_border"])
            if "bg_border_color" in changes:
                bc = changes["bg_border_color"]
                s.bg_border_color = QColor(bc) if bc else None
            if "bg_border_width" in changes:
                s.bg_border_width = int(changes["bg_border_width"])
            if "bg_border_style" in changes:
                s.bg_border_style = changes["bg_border_style"]
            if "fill_color" in changes:
                fc = changes["fill_color"]
                s.fill_color = QColor(fc) if fc else None
            if "pen_arrow_start" in changes:
                s.pen_arrow_start = bool(changes["pen_arrow_start"])
            if "pen_arrow_end" in changes:
                s.pen_arrow_end = bool(changes["pen_arrow_end"])
            if "angle" in changes and s.kind in ROTATABLE_KINDS:
                s.angle = normalize_angle(float(changes["angle"]))
        self.update()

    def _select_shape_at(self, pos: QPoint) -> None:
        """点击选中一条标注（用于改样式）。返回是否命中。

        可旋转标注先把点击点逆变换回局部坐标，再用未旋转的包围盒判定。
        """
        for s in reversed(self.shapes):
            local = (
                shape_unrotate_point(s, pos).toPoint()
                if s.kind in ROTATABLE_KINDS else pos
            )
            if s.kind in ("rect", "ellipse") and s.rect and s.rect.adjusted(-6, -6, 6, 6).contains(local):
                self._selected = s
                self._on_select_changed()
                return True
            if s.kind == "mosaic" and s.rect and s.rect.adjusted(-6, -6, 6, 6).contains(pos):
                self._selected = s
                self._on_select_changed()
                return True
            if s.kind in ("arrow", "line") and s.start and s.end:
                # 用点到线段的距离判定命中（阈值随线宽自适应，最小 10 像素），不限制箭头长度
                hit = max(10, s.width + 6)
                if self._dist_to_segment(pos, s.start, s.end) <= hit:
                    self._selected = s
                    self._on_select_changed()
                    return True
            if s.kind == "pen" and len(s.points) >= 2:
                # 画笔：逐个线段判断，阈值随线宽自适应
                hit = max(10, s.width + 6)
                for i in range(len(s.points) - 1):
                    if self._dist_to_segment(pos, s.points[i], s.points[i + 1]) <= hit:
                        self._selected = s
                        self._on_select_changed()
                        return True
            if s.kind == "text" and s.pos:
                # 与 shape_text_box 共用同一套包围盒，旋转中心才不会和
                # 命中中心错开；外扩一圈方便点选 / 拖动。
                box = shape_text_box(s).adjusted(-8, -6, 16, 16)
                if box.contains(local):
                    self._selected = s
                    self._on_select_changed()
                    return True
        self._selected = None
        self._on_select_changed()
        return False

    @staticmethod
    def _dist_to_segment(p: QPoint, a: QPoint, b: QPoint) -> float:
        """计算点 p 到线段 ab 的距离。"""
        ax, ay = a.x(), a.y()
        bx, by = b.x(), b.y()
        px, py = p.x(), p.y()
        dx, dy = bx - ax, by - ay
        if dx == 0 and dy == 0:
            return ((px - ax) ** 2 + (py - ay) ** 2) ** 0.5
        t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        cx, cy = ax + t * dx, ay + t * dy
        return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5

    @staticmethod
    def _shape_geometry(s: Shape) -> dict:
        """快照一条标注的几何属性，用于拖动时还原+平移。"""
        return {
            "rect": QRect(s.rect) if s.rect else None,
            "start": QPoint(s.start) if s.start else None,
            "end": QPoint(s.end) if s.end else None,
            "points": list(s.points) if s.points else [],
            "pos": QPoint(s.pos) if s.pos else None,
            "path": (QPainterPath(s.path)
                     if getattr(s, "path", None) is not None else None),
        }

    @staticmethod
    def _translate_shape(s: Shape, delta: QPoint) -> None:
        """把一条标注整体平移 delta 像素。"""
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
        elif s.kind == "text" and s.pos:
            s.pos += delta

    @staticmethod
    def _restore_shape_geometry(s: Shape, snap: dict) -> None:
        """把标注几何还原到快照值。"""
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
        if snap.get("path") is not None:
            s.path = QPainterPath(snap["path"])

    def _on_select_changed(self) -> None:
        """选中标注变化后：自动弹出样式面板并回填，或隐藏。

        马赛克是纯像素化效果，没有颜色 / 线宽 / 线型可调，按需求不弹面板。
        """
        if not self._style_panel_allowed():
            self.style_panel.hide()
        elif self._selected is not None:
            # 选中了标注 → 自动打开样式面板，方便立即编辑
            self._refresh_style_panel()
            self._place_style_panel()
            self.style_panel.show()
            self.style_panel.raise_()
        self.update()

    # ------------------------------------------------------------ 选区几何
    def _normalized(self) -> QRect | None:
        if not self.sel:
            return None
        self.sel = self.sel.normalized()
        return self.sel

    def _hit_handle(self, pos: QPoint) -> str:
        r = self.sel
        if not r:
            return ""
        x, y = pos.x(), pos.y()
        hs = HANDLE_HIT
        edges = []
        if abs(x - r.left()) <= hs:
            edges.append("w")
        elif abs(x - r.right()) <= hs:
            edges.append("e")
        if abs(y - r.top()) <= hs:
            edges.append("n")
        elif abs(y - r.bottom()) <= hs:
            edges.append("s")
        if edges and r.adjusted(-hs, -hs, hs, hs).contains(pos):
            return "".join(edges)
        return ""

    def _handle_cursor(self, edge: str):
        return {
            "n": Qt.SizeVerCursor,
            "s": Qt.SizeVerCursor,
            "e": Qt.SizeHorCursor,
            "w": Qt.SizeHorCursor,
            "ne": Qt.SizeBDiagCursor,
            "sw": Qt.SizeBDiagCursor,
            "nw": Qt.SizeFDiagCursor,
            "se": Qt.SizeFDiagCursor,
        }.get(edge, None)

    # -------------------------------------------------------------- 鼠标
    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        """选择阶段不处理双击：标注已移到程序窗口，这里只负责选区域与「确定」。"""
        if self._ocr_active():
            return
        # 选择阶段双击无任何编辑动作（拖动选区 / 拖控制点 / 确定 才是该阶段功能）

    def _copy_only(self) -> None:
        """确认阶段点「复制」：取选区原图（不含标注）交给宿主放进剪贴板，
        随后直接收起遮罩，不打开程序窗口编辑器。"""
        self._commit_text()
        if not self.sel:
            self.cancel()
            return
        img = self.raw_crop()
        if img.isNull():
            return
        self._teardown()
        self.copy_only.emit(img)

    def _pin_only(self) -> None:
        """确认阶段点「钉在桌面」（v34）：取当前截图结果（含标注）交给宿主
        贴成桌面浮窗，随后直接收起遮罩，不打开程序窗口编辑器。"""
        self._commit_text()
        if not self.sel:
            self.cancel()
            return
        img = self.compose()
        if img.isNull():
            return
        self._teardown()
        self.pin_requested.emit(img)

    def _confirm(self) -> None:
        """选择阶段点「确定」/ 回车。

        普通截图：把选区（物理像素）裁剪出来，交给窗口化编辑器继续编辑。
        长截图模式：发出局部逻辑选区，由 App 换算成屏幕物理矩形后直接拼接。
        """
        self._commit_text()
        if not self.sel:
            self.cancel()
            return
        r = self.sel.normalized()
        if self.long_mode:
            if r.width() < 8 or r.height() < 8:
                return
            # 与工具条「长截图」按钮保持一致：发 Overlay 局部逻辑坐标，
            # 由 App 加上虚拟屏幕原点并乘 dpr 换算成物理像素矩形。
            self._teardown()
            self.long_shot.emit(QRect(r))
            return
        if self.record_mode:
            if r.width() < 8 or r.height() < 8:
                return
            self._teardown()
            self.record_selected.emit(QRect(r))
            return
        phys = self.to_phys(r).intersected(
            QRect(0, 0, self.base.width(), self.base.height())
        )
        if phys.width() < 1 or phys.height() < 1:
            self.cancel()
            return
        cropped = self.base.copy(phys)
        self._teardown()
        self.to_editor.emit(cropped, [])

    # ------------------------------------------------------------ 形状四角 / 旋转
    def _shape_corner_points(self) -> list[QPoint]:
        """当前选中的矩形 / 椭圆的四个角（旋转后的逻辑坐标）。"""
        s = self._selected
        if s is None or s.kind not in ("rect", "ellipse") or not s.rect:
            return []
        return shape_rotated_corners(s)

    def _hit_shape_corner(self, pos: QPoint) -> str:
        return shape_hit_rotated_corner(self._selected, pos)

    def _rotate_handle_dist(self) -> int:
        return ROTATE_HANDLE_DIST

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
        d = QPointF(pos) - QPointF(h)
        return d.x() * d.x() + d.y() * d.y() <= ROTATE_HANDLE_HIT ** 2

    def _begin_shape_rotate(self, pos: QPoint) -> None:
        s = self._selected
        self._mode = "rotating_shape"
        self._rotating_shape = s
        self._rotate_base_angle = shape_angle(s)
        self._rotate_start_pos = QPoint(pos)
        self._rotate_center = shape_rotate_center(s)
        self.setCursor(rotate_cursor())
        self._cursor_cache = rotate_cursor()

    def _apply_shape_rotate(self, pos: QPoint, snap: bool = False) -> None:
        s = self._rotating_shape
        if s is None:
            return
        s.angle = rotate_angle_from_drag(
            self._rotate_base_angle, self._rotate_center,
            self._rotate_start_pos, pos, snap,
        )
        self._repaint()

    # ------------------------------------------------------------ 箭头端点
    def _hit_arrow_endpoint(self, pos: QPoint, selected_only: bool = False):
        """命中箭头的起点/终点 → (shape, "start"/"end")，否则 None。"""
        if selected_only:
            candidates = [self._selected] if (
                self._selected and self._selected.kind in ("arrow", "line")
            ) else []
        else:
            # 当前选中的优先，其余按从上层到下层的顺序
            candidates = []
            if self._selected and self._selected.kind in ("arrow", "line"):
                candidates.append(self._selected)
            candidates += [
                s for s in reversed(self.shapes)
                if s.kind in ("arrow", "line") and s is not self._selected
            ]
        r2 = ARROW_HANDLE_HIT * ARROW_HANDLE_HIT
        for s in candidates:
            for which in ("start", "end"):
                pt = s.start if which == "start" else s.end
                if pt is None:
                    continue
                d = pos - pt
                if d.x() * d.x() + d.y() * d.y() <= r2:
                    return (s, which)
        return None

    def _begin_arrow_reshape(self, hit) -> None:
        """开始拉伸箭头的某一端（可改变方向与长度）。"""
        s, which = hit
        if s is not self._selected:
            self._selected = s
            self._on_select_changed()
        self._mode = "reshaping_arrow"
        self._reshape_arrow = s
        self._reshape_which = which
        cur = Qt.SizeAllCursor
        if cur != self._cursor_cache:
            self.setCursor(cur)
            self._cursor_cache = cur

    def mousePressEvent(self, ev) -> None:
        # v28 输入门闩：首帧画面还没画出来前，吞掉鼠标按下，避免用户框选
        # 的画面还没渲染就已完成操作（表现为「窗口才跳出来」）。
        if not self._ready:
            return
        # 取字结果面板可见时，鼠标事件完全交给面板，不触发画标注/拖选区
        if self._ocr_active():
            return
        self._commit_text()
        pos = ev.position().toPoint()

        if self._mode == "picking":
            if ev.button() == Qt.RightButton:
                self.cancel()
                return
            if ev.button() == Qt.LeftButton:
                # 点击时强制重新探测，避免节流期间鼠标刚移进窗口却选中上一个
                self._update_hover(pos, force=True)
                if self._hover_rect:
                    if self.long_mode:
                        # 滚动长截图：单击窗口即开始自动滚屏，不再进入确认阶段。
                        # 发 Overlay 局部逻辑坐标，宿主会加虚拟屏原点并乘 dpr。
                        r = QRect(self._hover_rect)
                        self._teardown()
                        self.long_shot.emit(r)
                    elif self.record_mode and self._hover_rect:
                        # v52：窗口录屏——单击即录该窗口
                        r = QRect(self._hover_rect)
                        self._teardown()
                        self.record_selected.emit(r)
                    else:
                        # v35：先重抓最新画面（宿主会前置目标窗口），再进入确认，
                        # 保证「所见即所得」——高亮框里看到的正是将要截到的内容。
                        self._regrab_for_window(self._hover_hwnd)
                        self._apply_selection(self._hover_rect, near=pos)
                else:
                    # 该位置没有可用窗口 → 退回手动框选
                    self.capture_mode = "rect"
                    self._mode = "idle"
                    self._hover_rect = None
                    self.update()
            return

        if ev.button() == Qt.RightButton:
            # v31：右键结束当前粘滞工具，回到「选择」态（不取消整个截图）
            if self._tool != "select":
                self._set_tool("select")
                self.toolbar._on_tool("select")
            return
        if ev.button() != Qt.LeftButton:
            return

        if self._mode == "editing" and self.sel:
            # 1) 当前选中箭头的两端控制柄：优先级最高，按住即可拉伸改方向。
            #    限定在选区内，避免在选区外点击（重新框选）时被误判成拉伸。
            hit = (
                self._hit_arrow_endpoint(pos, selected_only=True)
                if self.sel.contains(pos) else None
            )
            if hit:
                self._begin_arrow_reshape(hit)
                return

            # 1.4) 旋转柄（矩形 / 椭圆 / 文字）：优先于四角，通常浮在形状上方
            if self._hit_rotate_handle(pos):
                self._begin_shape_rotate(pos)
                return

            # 1.5) 选中矩形 / 椭圆的四角控制柄：优先于选区八点，
            #      形状角恰好压在选区角上时按「调形状」处理。
            corner = self._hit_shape_corner(pos) if self.sel.contains(pos) else ""
            if corner:
                self._mode = "resizing_shape"
                self._resize_shape = self._selected
                self._resize_shape_corner = corner
                self._resize_shape_base = QRect(self._selected.rect)
                self._resize_shape_center = shape_rotate_center(self._selected)
                self._resize_shape_angle = shape_angle(self._selected)
                cur = shape_corner_cursor(corner)
                if cur is not None and cur != self._cursor_cache:
                    self.setCursor(cur)
                    self._cursor_cache = cur
                return

            edge = self._hit_handle(pos)
            if edge:
                self._mode = "resizing"
                self._resize_edge = edge
                self._sel_at_drag_start = QRect(self.sel)
                return

            # 选区内点击：先尝试选中已有标注（任何工具态下都能点选标注进行编辑/拖动）
            if self.sel.contains(pos):
                # 2) 任意箭头的端点：直接选中并拉伸，不必先点一下选中
                hit = self._hit_arrow_endpoint(pos)
                if hit:
                    self._begin_arrow_reshape(hit)
                    return

                if self._select_shape_at(pos):
                    # 选中标注后进入「拖动标注」模式：用户按住拖动即可移动这条标注
                    self._mode = "dragging_shape"
                    self._drag_shape = self._selected
                    self._drag_shape_origin = pos
                    self._drag_shape_snapshot = self._shape_geometry(self._selected)
                    return

                # 没选中标注 → 在「选择」态下拖动选区；在绘图工具态下绘制新标注
                if self._tool == "select":
                    self._mode = "moving"
                    self._move_origin = pos
                    self._sel_at_drag_start = QRect(self.sel)
                    return

                start = pos
                if self._tool == "text":
                    self._begin_text(pos)
                    return
                self._draft = Shape(
                    kind=self._tool,
                    color=QColor(self._color),
                    width=self._width,
                    line_style=self._line_style,
                    pen_arrow_start=self._pen_arrow_start,
                    pen_arrow_end=self._pen_arrow_end,
                )
                if self._tool == "pen":
                    self._draft.points = [start]
                elif self._tool in ("arrow", "line"):
                    self._draft.start = start
                    self._draft.end = start
                else:
                    # 矩形 / 椭圆 / 马赛克：start/end 充当绘制锚点，
                    # 保证从任一角落起笔都能正确拖出形状
                    self._draft.start = start
                    self._draft.end = start
                    self._draft.rect = QRect(start, start)
                self._mode = "drawing"
                # v36：真正开始绘制才显示“+”，松开鼠标后回到箭头
                if self._cursor_cache != Qt.CrossCursor:
                    self.setCursor(Qt.CrossCursor)
                    self._cursor_cache = Qt.CrossCursor
                self.update()
                return

            # 点选区外：确认模式下按钮已固定在鼠标处，不要再开始新框选
            # （否则按钮会被重新定位、发生漂移）；仅恢复常态编辑才允许重选。
            if self._confirm_mode:
                return
            self._selected = None
            self.sel = QRect(pos, pos)
            self._mode = "selecting"
            self._drag_origin = pos
            self.toolbar.hide()
            self.update()
            return

        # idle 或 选区外 → 框选
        self.sel = QRect(pos, pos)
        self._mode = "selecting"
        self._drag_origin = pos
        self.toolbar.hide()
        self.update()

    def _repaint(self) -> None:
        """只重绘选区周边区域，并对连续拖动做节流，避免 paint 事件积压。"""
        if not self.sel:
            self.update()
            return
        # 脏区 = 当前选区 ∪ 拖动起始选区 ∪ 上一次画出的选区(擦残影)，
        # 外扩一圈容纳边框 / 控制点 / 尺寸标签。
        r = self.sel.normalized()
        if self._sel_at_drag_start:
            r = r.united(self._sel_at_drag_start.normalized())
        if self._last_painted_sel:
            r = r.united(self._last_painted_sel.normalized())
        pad = HANDLE_SIZE + 30
        r = r.adjusted(-pad, -pad, pad, pad).intersected(self.rect())
        if r.isEmpty():
            return
        self._dirty = r if self._dirty is None else self._dirty.united(r)

        now = time.monotonic()
        elapsed_ms = (now - self._last_repaint) * 1000.0
        if elapsed_ms >= REPAINT_INTERVAL_MS:
            self._last_repaint = now
            self.update(self._dirty)
            self._dirty = None
        elif not self._pending_repaint:
            # 被节流掉的状态不能丢：排一个单次定时器补画最终画面
            self._pending_repaint = True
            wait = max(1, int(REPAINT_INTERVAL_MS - elapsed_ms))
            QTimer.singleShot(wait, self._flush_repaint)

    def _flush_repaint(self) -> None:
        """节流后的补画：把累积脏区一次性提交，保证最终状态准确。"""
        self._pending_repaint = False
        self._last_repaint = time.monotonic()
        if self._dirty is not None:
            self.update(self._dirty)
            self._dirty = None

    def mouseMoveEvent(self, ev) -> None:
        # v28 输入门闩：首帧未绘制前不处理移动，也不更新悬停高亮
        if not self._ready:
            return
        if self._ocr_active():
            # 面板期间截图区不可交互，光标统一为常规箭头
            if self._cursor_cache != Qt.ArrowCursor:
                self.setCursor(Qt.ArrowCursor)
                self._cursor_cache = Qt.ArrowCursor
            return
        pos = ev.position().toPoint()

        if self._mode == "picking":
            self._update_hover(pos)
            return

        if self._mode == "selecting" and self._drag_origin:
            self.sel = QRect(self._drag_origin, pos).normalized()
            self._repaint()
            return

        if self._mode == "moving" and self._sel_at_drag_start and self._move_origin:
            delta = pos - self._move_origin
            r = self._sel_at_drag_start.translated(delta)
            self.sel = self._clamp_to_widget(r)
            self._place_toolbar()
            self._repaint()
            return

        if self._mode == "dragging_shape" and self._drag_shape and self._drag_shape_origin:
            # 拖动标注：还原初始几何再整体平移，避免累加误差
            self._restore_shape_geometry(self._drag_shape, self._drag_shape_snapshot)
            delta = pos - self._drag_shape_origin
            self._translate_shape(self._drag_shape, delta)
            # 标注始终在选区内，_repaint 的选区脏区足够覆盖其新旧位置
            self._repaint()
            return

        if self._mode == "reshaping_arrow" and self._reshape_arrow:
            s = self._reshape_arrow
            anchor = s.end if self._reshape_which == "start" else s.start
            if anchor is not None:
                # 端点限制在选区内（标注只在选区内渲染），并保持最小长度，
                # 允许拖过另一端以翻转箭头方向。
                r = self.sel.normalized().adjusted(1, 1, -1, -1)
                pt = QPoint(
                    max(r.left(), min(pos.x(), r.right())),
                    max(r.top(), min(pos.y(), r.bottom())),
                )
                d = pt - anchor
                if d.x() * d.x() + d.y() * d.y() >= ARROW_MIN_LEN ** 2:
                    if self._reshape_which == "start":
                        s.start = pt
                    else:
                        s.end = pt
            self._repaint()
            return

        if self._mode == "rotating_shape" and self._rotating_shape is not None:
            self._apply_shape_rotate(
                pos, snap=bool(ev.modifiers() & Qt.ShiftModifier)
            )
            return

        if (
            self._mode == "resizing_shape"
            and self._resize_shape and self._resize_shape_base
        ):
            # 角点限制在选区内（标注只在选区内渲染），其余角保持固定
            r = self.sel.normalized().adjusted(1, 1, -1, -1)
            pt = QPoint(
                max(r.left(), min(pos.x(), r.right())),
                max(r.top(), min(pos.y(), r.bottom())),
            )
            # 形状可能带旋转：把屏幕点逆变换回局部坐标再缩放，
            # 中心/角度用拖动开始时的快照，避免 rect 变化导致中心漂移。
            local = unrotate_point_about(
                pt, self._resize_shape_center, self._resize_shape_angle
            ).toPoint()
            self._resize_shape.rect = shape_resize_rect(
                self._resize_shape_base, self._resize_shape_corner, local
            )
            self._repaint()
            return

        if self._mode == "resizing" and self._sel_at_drag_start:
            self.sel = self._resize_rect(self._sel_at_drag_start, self._resize_edge, pos)
            self._place_toolbar()
            self._repaint()
            return

        if self._mode == "drawing" and self._draft:
            d = self._draft
            if d.kind == "pen":
                # 丢弃几乎重合的采样点；关闭平滑档时阈值为 1（不丢点），
                # 其余档配合 _smooth_polyline 的中点平滑消除锯齿
                if (not d.points
                        or (pos - d.points[-1]).manhattanLength() >= pen_smooth_min_step()):
                    d.points.append(pos)
            elif d.kind in ("arrow", "line"):
                d.end = pos
            else:
                # 锚定按下的起点（而非运行中的左上角），四个角都能作为起笔点
                d.rect = (QRect(d.start, pos).normalized()
                          if d.start else QRect(pos, pos))
            self._repaint()
            return

        # 悬停反馈（仅当光标真的变化时才 setCursor，避免每次 move 都触发系统光标切换）
        if self._mode == "editing" and self.sel:
            corner = self._hit_shape_corner(pos) if self.sel.contains(pos) else ""
            if self.sel.contains(pos) and self._hit_arrow_endpoint(pos):
                cur = Qt.SizeAllCursor          # 箭头端点：提示可拉伸
            elif self._hit_rotate_handle(pos):
                cur = rotate_cursor()           # 旋转柄：环形箭头提示可旋转
            elif corner:
                cur = shape_corner_cursor(corner)   # 形状四角：斜向缩放
            else:
                edge = self._hit_handle(pos)
                cur = self._handle_cursor(edge)
                if cur is None:
                    if self._tool == "select" and self.sel.contains(pos):
                        cur = Qt.SizeAllCursor
                    elif self._tool == "text":
                        cur = Qt.IBeamCursor
                    else:
                        # v36：绘图工具悬停不显示“+”，用普通箭头
                        cur = Qt.ArrowCursor
            if cur != self._cursor_cache:
                self.setCursor(cur)
                self._cursor_cache = cur

    def mouseReleaseEvent(self, ev) -> None:
        # v28 输入门闩：首帧未绘制前忽略松开，避免与吞掉的 press 状态错配
        if not self._ready:
            return
        pos = ev.position().toPoint()

        if self._mode == "selecting":
            r = self._normalized()
            if self.record_mode:
                # v52 框选录屏：松开即开始录，不进确认阶段
                if r and r.width() >= 8 and r.height() >= 8:
                    self._teardown()
                    self.record_selected.emit(QRect(r))
                else:
                    self._mode = "idle"
                    self.sel = None
                    self.update()
                return
            if r and r.width() > MIN_SELECT and r.height() > MIN_SELECT:
                self._apply_selection(r, near=pos)
            else:
                self._mode = "idle"
                self.sel = None
                self.update()
            return

        if self._mode == "drawing" and self._draft:
            d = self._draft
            keep = False
            if d.kind == "pen" and len(d.points) >= 2:
                keep = True
            elif d.kind in ("arrow", "line") and d.start and d.end and (
                d.start - d.end
            ).manhattanLength() > 4:
                keep = True
            elif d.rect and d.rect.width() > 3 and d.rect.height() > 3:
                keep = True
            if keep:
                self.shapes.append(d)
                self._selected = d
            self._draft = None
            self._mode = "editing"
            # v36：绘制结束回到箭头光标（工具保持粘滞，悬停也是箭头）
            if self._cursor_cache != Qt.ArrowCursor:
                self.setCursor(Qt.ArrowCursor)
                self._cursor_cache = Qt.ArrowCursor
            # v31 粘滞工具：画完保持当前绘制工具与按钮亮起，可继续画下一个；
            # 只有再次点该工具 / 点别的工具 / 右键才切回「选择」态。
            if self._selected is not None:
                self._on_select_changed()
            self.update()
            return

        if self._mode in ("moving", "resizing"):
            self._mode = "editing"
            self._place_toolbar()
            self.update()

        if self._mode == "dragging_shape":
            # 结束拖动标注：保持选中，回到编辑态
            self._mode = "editing"
            self._drag_shape = None
            self._drag_shape_origin = None
            self._drag_shape_snapshot = None
            self._place_style_panel()
            self.update()

        if self._mode == "reshaping_arrow":
            # 结束拉伸端点：保持选中，回到编辑态
            self._mode = "editing"
            self._reshape_arrow = None
            self._reshape_which = ""
            self._place_style_panel()
            self.update()

        if self._mode == "rotating_shape":
            # 结束旋转：保持选中，样式面板回填新角度
            self._mode = "editing"
            self._rotating_shape = None
            self._place_style_panel()
            self.update()

        if self._mode == "resizing_shape":
            # 结束拖角缩放：保持选中，回到编辑态
            self._mode = "editing"
            self._resize_shape = None
            self._resize_shape_corner = ""
            self._resize_shape_base = None
            self._resize_shape_center = QPointF()
            self._resize_shape_angle = 0.0
            self._place_style_panel()
            self.update()

    # ------------------------------------------------------------ 选区辅助
    def _clamp_to_widget(self, r: QRect) -> QRect:
        w, h = self.width(), self.height()
        r = QRect(r)
        if r.left() < 0:
            r.moveLeft(0)
        if r.top() < 0:
            r.moveTop(0)
        if r.right() >= w:
            r.moveRight(w - 1)
        if r.bottom() >= h:
            r.moveBottom(h - 1)
        return r

    def _resize_rect(self, base: QRect, edge: str, pos: QPoint) -> QRect:
        r = QRect(base)
        if "n" in edge:
            r.setTop(pos.y())
        if "s" in edge:
            r.setBottom(pos.y())
        if "w" in edge:
            r.setLeft(pos.x())
        if "e" in edge:
            r.setRight(pos.x())
        r = r.normalized()
        if r.width() < MIN_SELECT:
            r.setWidth(MIN_SELECT)
        if r.height() < MIN_SELECT:
            r.setHeight(MIN_SELECT)
        return self._clamp_to_widget(r)

    def raw_crop(self) -> QImage:
        """选区未加标注的原始图像（物理像素），OCR 用这个更准。"""
        if not self.sel:
            return QImage()
        r = self.sel.normalized()
        phys = self.to_phys(r).intersected(
            QRect(0, 0, self.base.width(), self.base.height())
        )
        if phys.isEmpty():
            return QImage()
        return self.base.copy(phys)

    # -------------------------------------------------------------- 文字工具
    def _begin_text(self, pos: QPoint, existing: Shape | None = None) -> None:
        self._commit_text()
        e = QLineEdit(self)
        e.setStyleSheet(
            "QLineEdit { background: rgba(0,0,0,140); color: %s; "
            "border: 1px dashed #0aaeff; padding: 2px; }" % _text_edit_color(self._color)
        )
        fs = existing.font_size if existing else self._font_size
        if existing is not None:
            # 编辑已有文字：回填内容、字号、颜色，并记录被编辑对象
            e.setText(existing.text)
            e.setStyleSheet(
                "QLineEdit { background: rgba(0,0,0,140); color: %s; "
                "border: 1px dashed #0aaeff; padding: 2px; }" % _text_edit_color(existing.color)
            )
            self._editing_shape = existing
        else:
            self._editing_shape = None
        f = e.font()
        f.setPixelSize(fs)
        e.setFont(f)
        e.resize(300, fs + 16)
        e.show()
        # 输入框左上角 ≠ Shape.pos（基线）。先算出这段偏移，编辑已有文字时
        # 把输入框反放到原字上；提交时再把 e.pos() 加回来，文字才不跳位。
        off = text_edit_baseline_offset(e)
        if existing is not None:
            e.move(existing.pos - off)
        else:
            e.move(pos)
        e.setFocus()
        e.selectAll()
        e.returnPressed.connect(self._commit_text)
        self._text_edit = e

    def _commit_text(self) -> None:
        e = self._text_edit
        if not e:
            return
        self._text_edit = None
        txt = e.text().strip()
        # 输入框左上角是「视觉起点」，Shape.pos 是文字基线，二者差一个
        # ascent + 输入框内边距；直接沿用 e.pos() 会让提交后的文字上跳。
        pos = e.pos() + text_edit_baseline_offset(e)
        editing = getattr(self, "_editing_shape", None)
        e.deleteLater()
        if editing is not None:
            # 编辑已有文字：更新内容，若清空则删除该标注
            if txt:
                editing.text = txt
                self._selected = editing
            else:
                if editing in self.shapes:
                    self.shapes.remove(editing)
                self._selected = None
        elif txt:
            s = Shape(
                kind="text",
                text=txt,
                pos=pos,
                font_size=self._font_size,
                color=QColor(self._color),
                bg_color=QColor(self._bg_color) if self._bg_color else None,
                bg_border=bool(self._bg_border),
                bg_border_color=(QColor(self._bg_border_color)
                                 if self._bg_border_color else None),
                bg_border_width=int(self._bg_border_width),
                bg_border_style=self._bg_border_style,
                line_style=self._line_style,
            )
            self.shapes.append(s)
            self._selected = s
        self._editing_shape = None
        self.setFocus()
        # v31 粘滞工具：文字提交后保持文字工具，可连续输入下一个；
        # 结束方式同样是再次点该工具 / 点别的工具 / 右键。
        if self._selected is not None:
            self._on_select_changed()
        self.update()

    # -------------------------------------------------------------- 键盘
    def keyPressEvent(self, ev) -> None:
        k = ev.key()
        mods = ev.modifiers()
        if self._ocr_active():
            if k == Qt.Key_Escape:
                if self.ocr_panel.isVisible() and self.ocr_panel.is_busy():
                    # 识别中按 Esc = 放弃整次截图；否则结果出来后面板会自己又弹出
                    self.cancel()
                else:
                    # 结果态（逐行覆盖层或文本面板）按 Esc 只收起，回到正常截图编辑态
                    self.hide_ocr_panel()
                return
            # 面板显示期间回车不把截图直接复制走
            if k in (Qt.Key_Return, Qt.Key_Enter):
                return
            # Ctrl+A / Ctrl+C 等交给结果编辑框（焦点已在 edit 上）
            super().keyPressEvent(ev)
            return
        if self._mode == "picking":
            if k == Qt.Key_Escape:
                self.cancel()
            elif k in (Qt.Key_Return, Qt.Key_Enter) and self._hover_rect:
                if self.long_mode:
                    r = QRect(self._hover_rect)
                    self._teardown()
                    self.long_shot.emit(r)
                elif self.record_mode:
                    r = QRect(self._hover_rect)
                    self._teardown()
                    self.record_selected.emit(r)
                else:
                    # v35：与鼠标点击路径一致，回车确认也重抓最新底图
                    self._regrab_for_window(self._hover_hwnd)
                    self._apply_selection(self._hover_rect, near=self._last_pick_pos)
            return
        if k == Qt.Key_Escape:
            self.cancel()
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            self._confirm()
        elif k == Qt.Key_Z and mods & Qt.ControlModifier:
            self.undo()
        else:
            super().keyPressEvent(ev)

    # -------------------------------------------------------------- 合成
    def compose(self) -> QImage:
        """把当前选区+标注渲染成最终图像（物理像素）。"""
        if not self.sel:
            return QImage()
        r = self.sel.normalized()
        phys = self.to_phys(r)
        phys = phys.intersected(QRect(0, 0, self.base.width(), self.base.height()))
        out = QImage(phys.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing, True)
        # 先铺底图（源矩形=物理坐标，目标=整张输出）
        p.drawImage(
            QRect(0, 0, out.width(), out.height()),
            self.base,
            phys,
        )
        # 再把标注按 dpr 缩放后画上去
        p.scale(self.dpr, self.dpr)
        p.translate(-r.x(), -r.y())
        for s in self.shapes:
            draw_shape(p, s, self.base, self.dpr)
        if self._draft:
            draw_shape(p, self._draft, self.base, self.dpr)
        p.end()
        return out

    def cancel(self) -> None:
        self._teardown()
        self.cancelled.emit()

    def _teardown(self) -> None:
        self.toolbar.hide()
        self.style_panel.hide()
        self.ocr_panel.hide()
        self.ocr_layer.hide()
        self._confirm_mode = False
        self._confirm_pos = None
        if self._text_edit:
            self._text_edit.deleteLater()
            self._text_edit = None
        self.hide()

    def hideEvent(self, ev) -> None:  # noqa: N802
        # 兜底：遮罩被隐藏时，工具条/样式面板/取字层也一定收起来
        self.toolbar.hide()
        self.mode_strip.hide()
        self.style_panel.hide()
        self.ocr_panel.hide()
        self.ocr_layer.hide()
        super().hideEvent(ev)

    # -------------------------------------------------------------- 模式条
    def _switch_mode(self, mode: str) -> None:
        """点顶部模式条图标：就地换模式，不用退出重来。

        已框选 / 已有标注时切换会清空当前选区（模式之间互不通用），
        这是用户主动点图标的结果，不做二次确认。
        """
        if self.long_mode:
            return
        if mode == "window" and self._window_picker is None:
            mode = "rect"
        self.toolbar.hide()
        self.sel = None
        self.shapes.clear()
        self._selected = None
        self._confirm_mode = False
        self._confirm_pos = None
        self._hover_rect = None
        self._hover_title = ""
        self._hover_hwnd = 0
        self.capture_mode = mode
        if mode == "fullscreen":
            self._apply_selection(QRect(0, 0, self.width(), self.height()))
        elif mode == "window":
            self._mode = "picking"
        else:
            self._mode = "idle"
        self.mode_strip.set_mode(mode)
        self._place_strip()
        self.update()

    def _place_strip(self) -> None:
        self.mode_strip.adjustSize()
        hint = self.mode_strip.sizeHint()
        x = max(8, (self.width() - hint.width()) // 2)
        self.mode_strip.setGeometry(x, 16, hint.width(), hint.height())

    def resizeEvent(self, ev) -> None:  # noqa: N802
        self._place_strip()
        if self.toolbar.isVisible():
            self._place_toolbar()
        if self.style_panel.isVisible():
            self._place_style_panel()
        super().resizeEvent(ev)

    def showEvent(self, ev) -> None:  # noqa: N802
        self._place_strip()
        super().showEvent(ev)

    # -------------------------------------------------------------- 绘制
    def _place_toolbar(self, near: QPoint | None = None) -> None:
        """放置「确定/取消」工具条。

        - 确认模式（选择刚完成）：v43 起把「确定」按钮的水平中心对准鼠标、
          整条浮在鼠标正下方——用选择结束瞬间记下的 _confirm_pos（或本次
          传入的 near）作锚点，只做「贴边收缩」保证整条完整可见，不镜像
          翻转，也不会随后续鼠标漂移。没有锚点时（全屏/窗口截图未给出
          鼠标位置）退回选区外侧定位。
        - 非确认模式（取字收起恢复等）：跟随选区下方。
        """
        if not self.sel:
            return
        self.toolbar.adjustSize()
        tb = self.toolbar.sizeHint()
        gap = 14

        def clamp(x: int, y: int) -> tuple[int, int]:
            # 贴边收缩：超出哪条边就贴哪条边，绝不镜像到对侧
            x = min(x, max(0, self.width() - tb.width()))
            y = min(y, max(0, self.height() - tb.height()))
            return max(0, x), max(0, y)

        # 确认模式：「确定」按钮浮在鼠标正下方，方便用户框完就直接点
        if self._confirm_mode:
            anchor = self._confirm_pos if self._confirm_pos is not None else near
            if anchor is not None:
                # 让「确定」按钮水平中心对准鼠标 x，整条落在鼠标下方 gap。
                # 用 sizeHint + 左边距算偏移：切到 confirm 阶段后按钮几何可能
                # 尚未随新布局刷新，直接读 conf_btn.x() 会拿到旧（最右）位置。
                conf_btn = self.toolbar._actions.get("确定")
                if conf_btn is not None:
                    left = self.toolbar.layout().getContentsMargins()[0]
                    btn_cx = left + conf_btn.sizeHint().width() / 2
                else:
                    btn_cx = 48          # 兜底：左边距 9 + 确定按钮半宽约 39
                x = round(anchor.x() - btn_cx)
                y = anchor.y() + gap
                x, y = clamp(x, y)
            else:
                # 无鼠标锚点（窗口/全屏截图）：退回选区下方，空间不足翻上方
                x = self.sel.left()
                y = self.sel.bottom() + gap
                if y + tb.height() > self.height():
                    above = self.sel.top() - tb.height() - gap
                    y = above if above >= 0 else y
                x, y = clamp(x, y)
            self.toolbar.setGeometry(x, y, tb.width(), tb.height())
            return
        if near is not None:
            x, y = clamp(near.x() + gap, near.y() + gap)
            self.toolbar.setGeometry(x, y, tb.width(), tb.height())
            return
        x = self.sel.left()
        y = self.sel.bottom() + 8
        if y + tb.height() > self.height():
            y = self.sel.top() - tb.height() - 8
        x, y = clamp(x, y)
        self.toolbar.setGeometry(x, y, tb.width(), tb.height())

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        p.setRenderHint(QPainter.SmoothPixmapTransform, False)

        # 只处理本次真正需要重绘的区域。paintEvent 里 QPainter 已自动裁剪到
        # ev.region()，把 blit 的目标/源矩形也缩到脏区，可避免整屏缩放路径。
        dirty = ev.rect().intersected(self.rect())

        # 1) 压暗底图：用「目标矩形 == 源矩形」的三参数形式做 1:1 拷贝。
        #    旧写法 drawImage(QRect(0,0,width,height), img) 在底图与窗口尺寸
        #    差 1px（高分屏取整）时会退化成整屏缩放，是拖框卡顿的主因。
        d = dirty.intersected(self.dim_logical.rect())
        if d != dirty:
            p.fillRect(dirty, QColor(0, 0, 0))
        if not d.isEmpty():
            p.drawImage(d, self.dim_logical, d)

        sel = self.sel.normalized() if self.sel else None

        if self._mode == "picking":
            # 窗口模式：只把悬停窗口恢复亮度，其余保持压暗，边框 + 标题标签
            hr = self._hover_rect
            if hr and not hr.isEmpty():
                lit = hr.intersected(self.base_logical.rect()).intersected(dirty)
                if not lit.isEmpty():
                    p.drawImage(lit, self.base_logical, lit)
                pen = QPen(BORDER_COLOR)
                pen.setWidth(2)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                p.drawRect(hr.adjusted(1, 1, -1, -1))

                label = f"{hr.width()} × {hr.height()}"
                if self._hover_title:
                    label = f"{self._hover_title}   {label}"
                p.setFont(self._label_font)
                fm = p.fontMetrics()
                tw, th = fm.horizontalAdvance(label) + 14, fm.height() + 6
                ly = hr.top() - th - 4
                if ly < 0:
                    ly = min(hr.bottom() + 4, self.height() - th - 4)
                p.setBrush(QColor(24, 24, 26, 190))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRect(hr.left(), max(0, ly), tw, th), 8, 8)
                p.setPen(QColor(255, 255, 255))
                p.drawText(QRect(hr.left(), max(0, ly), tw, th), Qt.AlignCenter, label)

            p.setFont(QFont("", 13))
            p.setPen(QColor(255, 255, 255, 220))
            hint = (
                t("单击选择要截长屏的窗口，自动向下滚屏    右键 / Esc 取消")
                if self.long_mode
                else t("窗口截图：移动鼠标到目标窗口，单击确认    右键 / Esc 取消")
            )
            p.drawText(
                self.rect().adjusted(0, 40, 0, 0),
                Qt.AlignHCenter | Qt.AlignTop,
                hint,
            )
            self._last_painted_sel = None
            p.end()
            # v28：窗口模式首帧也在这里画完，同样要解锁（见方法末尾说明）
            if not self._ready:
                QTimer.singleShot(0, self.unlock_input)
            return

        if sel and not sel.isEmpty():
            # 2) 选区恢复亮度：同样只 blit 脏区内的部分，严格 1:1
            lit = sel.intersected(self.base_logical.rect()).intersected(dirty)
            if not lit.isEmpty():
                p.drawImage(lit, self.base_logical, lit)

            # 3) 标注（只在选区内）。没有任何标注时跳过整块，省掉
            #    save/restore、抗锯齿切换与 clip 设置的每帧开销。
            if self.shapes or self._draft or self._selected:
                p.save()
                p.setRenderHint(QPainter.Antialiasing, True)
                p.setClipRect(sel)
                for s in self.shapes:
                    draw_shape(p, s, self.base, self.dpr)
                if self._draft:
                    draw_shape(p, self._draft, self.base, self.dpr)
                # 选中标注高亮虚线框
                if self._selected:
                    hl = QPen(QColor(255, 255, 0, 220))
                    hl.setStyle(Qt.DashLine)
                    hl.setWidth(1)
                    p.setPen(hl)
                    p.setBrush(Qt.NoBrush)
                    s = self._selected
                    if s.kind in ROTATABLE_KINDS:
                        # 可旋转标注：虚线框也跟着一起转
                        box = shape_rotate_rect(s)
                        if not box.isNull():
                            tf = shape_rotation_transform(s)
                            p.save()
                            if not tf.isIdentity():
                                p.setTransform(tf, True)
                            p.drawRect(box.adjusted(-4, -4, 4, 4))
                            p.restore()
                    elif s.kind == "mosaic" and s.rect:
                        p.drawRect(s.rect.adjusted(-4, -4, 4, 4))
                    elif s.kind in ("arrow", "line") and s.start and s.end:
                        # 箭头改用沿轴虚线 + 两端控制柄表示选中，不再画大矩形框
                        p.drawLine(s.start, s.end)
                p.restore()

            # 选中箭头的两端控制柄：画在选区裁剪之外，端点贴近选区边缘时
            # 也能完整看到并拖动。拖动任一端即可改变方向/长度。
            if self._selected and self._selected.kind in ("arrow", "line"):
                s = self._selected
                p.save()
                p.setRenderHint(QPainter.Antialiasing, True)
                r = ARROW_HANDLE_R
                for pt in (s.start, s.end):
                    if pt is None:
                        continue
                    p.setPen(QPen(QColor(255, 255, 255), 2))
                    p.setBrush(QBrush(BORDER_COLOR))
                    p.drawEllipse(QRectF(pt.x() - r, pt.y() - r, 2 * r, 2 * r))
                p.restore()

            # 选中矩形 / 椭圆的四角控制柄：同样画在裁剪之外，贴着选区
            # 边缘时也能完整看到并拖动。拖动任一角即可改宽高与形状。
            paint_shape_corner_handles(p, self._shape_corner_points())
            # 旋转柄：矩形 / 椭圆 / 文字都有，拖动即可绕中心任意旋转
            paint_shape_rotate_handle(p, self._selected, self._rotate_handle_dist())

            # 4) 边框（设计稿 .sel：1.5px 浅橙）
            pen = QPen(BORDER_SOFT)
            pen.setWidthF(1.5)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(sel.adjusted(0, 0, -1, -1))

            if self._mode in (
                "selecting", "editing", "moving", "resizing", "drawing",
                "dragging_shape", "reshaping_arrow", "resizing_shape",
                "rotating_shape",
            ):
                # 5) 八个控制点：白底圆点 + 橙描边
                p.setBrush(QBrush(QColor("#ffffff")))
                p.setPen(QPen(BORDER_COLOR, 2))
                for pt in self._handle_points(sel):
                    p.drawEllipse(QPointF(pt), HANDLE_SIZE / 2.0, HANDLE_SIZE / 2.0)
                # 6) 尺寸标签（字体度量按内容缓存，避免每帧重算）
                label = f"{sel.width()} × {sel.height()}"
                p.setFont(self._label_font)
                if self._label_cache is None or self._label_cache[0] != label:
                    fm = p.fontMetrics()
                    self._label_cache = (
                        label, fm.horizontalAdvance(label) + 12, fm.height() + 6,
                    )
                tw, th = self._label_cache[1], self._label_cache[2]
                ly = sel.top() - th - 4
                if ly < 0:
                    ly = sel.top() + 4
                p.setBrush(QColor(24, 24, 26, 190))
                p.setPen(Qt.NoPen)
                p.drawRoundedRect(QRect(sel.left(), ly, tw, th), 8, 8)
                p.setPen(QColor(255, 255, 255))
                p.drawText(QRect(sel.left(), ly, tw, th), Qt.AlignCenter, label)

        elif self._mode == "idle":
            # 没开始框选时给个提示；长截图模式说明「确定」即开始拼接
            p.setFont(QFont("", 13))
            p.setPen(QColor(255, 255, 255, 210))
            hint = (
                t("框选要滚动的区域，点「确定」开始自动拼接    Esc 取消")
                if self.long_mode
                else t("按住鼠标左键框选区域    Esc 取消")
            )
            p.drawText(
                self.rect().adjusted(0, 40, 0, 0),
                Qt.AlignHCenter | Qt.AlignTop,
                hint,
            )

        # 记录本次实际画出的选区，供下一次 _repaint 计算「擦残影」脏区
        self._last_painted_sel = QRect(sel) if sel and not sel.isEmpty() else None
        p.end()

        # v28：首帧画面真正绘制完成，开放鼠标输入。用 singleShot(0) 再让出
        # 一次事件循环，让这一帧先被合成器提交上屏，再接受用户的拖动。
        if not self._ready:
            QTimer.singleShot(0, self.unlock_input)

    @staticmethod
    def _handle_points(r: QRect) -> list[QPoint]:
        cx = (r.left() + r.right()) // 2
        cy = (r.top() + r.bottom()) // 2
        return [
            QPoint(r.left(), r.top()),
            QPoint(cx, r.top()),
            QPoint(r.right(), r.top()),
            QPoint(r.right(), cy),
            QPoint(r.right(), r.bottom()),
            QPoint(cx, r.bottom()),
            QPoint(r.left(), r.bottom()),
            QPoint(r.left(), cy),
        ]

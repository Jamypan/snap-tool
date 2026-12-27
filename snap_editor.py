# -*- coding: utf-8 -*-
"""
snap_editor.py —— 窗口化截图编辑器。

「全屏截图」双击后，把整张截图缩放进一个普通程序窗口，在这里继续做标注编辑：
矩形 / 椭圆 / 箭头 / 画笔 / 马赛克 / 文字，支持选中、拖动、改样式、撤销，
也可 OCR 取字、复制到剪贴板、另存为文件。

复用 snapeditor 里的数据模型（Shape）与绘制原语（draw_shape）、浮动工具条
（Toolbar）、样式面板（StylePanel）、OCR 结果面板（OcrPanel）、逐行盖回原文的
取字层（OcrLayer），避免重复造轮子。

坐标约定：所有标注都以「物理像素图像坐标」存储（与截图原图 1:1），显示时再按
view_scale 缩放并 letterbox 居中。这样导出的图像始终是全分辨率，不丢细节。
OCR 的 bbox 也是原图物理像素，取字层按同样的视图变换铺回原文位置。
"""
from __future__ import annotations

import time

import numpy as np

from PySide6.QtCore import (
    QObject, QPoint, QPointF, QRect, QRectF, QSize, QThread, Qt, QTimer, Signal,
)
from PySide6.QtGui import (
    QAction,
    QBrush,
    QColor,
    QFont,
    QFontMetrics,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
    QTransform,
)
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QSizeGrip,
    QVBoxLayout,
    QWidget,
)

from snapeditor import (
    ARROW_HANDLE_HIT,
    ARROW_HANDLE_R,
    ARROW_MIN_LEN,
    CLOSED_TOOLS,
    DEFAULT_PEN,
    FONT_SIZE,
    HANDLE_SIZE,
    HEAL_HINT,
    HEAL_MSG_CLEARED,
    HEAL_MSG_EMPTY,
    HEAL_MSG_FAIL,
    HEAL_MSG_LARGE,
    HEAL_MSG_AI,
    HEAL_MSG_AI_RUNNING,
    HEAL_MSG_OK,
    HEAL_MSG_UNBLEND,
    MIN_SELECT,
    OcrLayer,
    poly_next_vertex,
    poly_prev_vertex,
    poly_ring_bounds,
    polygon_path,
    shape_outline_path,
    OcrPanel,
    PEN_WIDTH,
    pen_smooth_min_step,
    ROTATABLE_KINDS,
    ROTATE_HANDLE_DIST,
    ROTATE_HANDLE_HIT,
    SHAPE_HANDLE_HIT,
    Shape,
    StylePanel,
    Toolbar,
    _ocr_copy_text,
    _reading_order,
    _text_edit_color,
    toolbar_icon,
    text_edit_baseline_offset,
    draw_shape,
    normalize_angle,
    paint_shape_corner_handles,
    paint_shape_rotate_handle,
    rotate_angle_from_drag,
    rotate_cursor,
    shape_angle,
    shape_corner_cursor,
    shape_corner_points,
    shape_hit_corner,
    shape_resize_rect,
    shape_rotate_center,
    shape_rotate_handle_point,
    shape_rotate_point,
    shape_rotate_rect,
    shape_text_box,
    shape_rotated_bbox,
    shape_rotated_corners,
    shape_hit_rotated_corner,
    shape_unrotate_point,
    unrotate_point_about,
)
from i18n import LANG, app_name, t
from lic_gate import require_pro
from ui_theme import (
    CANVAS_BG,
    CREAM,
    FONT_QSS,
    HOVER,
    INK,
    INK2,
    INK3,
    LINE,
    ORANGE,
    SOFT,
    PillButton,
    IconButton,
    apply_shadow,
)

# 连续拖动时的重绘节流（毫秒），与 Overlay 一致
REPAINT_INTERVAL_MS = 10.0



class Canvas(QWidget):
    """窗口化编辑器的画布：缩放显示截图 + 对象化标注交互。"""

    copy_requested = Signal(QImage)
    save_requested = Signal(QImage)
    ocr_requested = Signal(QImage)
    pin_requested = Signal(QImage)    # v34 钉在桌面：当前画布结果（含标注）
    close_requested = Signal()
    zoom_changed = Signal(float)      # 当前显示比例（1.0 = 原始像素 100%）

    def __init__(self, image: QImage, shapes: list[Shape], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setCursor(Qt.ArrowCursor)   # v36：默认选择态用普通箭头

        self.base = image if not image.isNull() else QImage(800, 600, QImage.Format_RGB32)
        self.shapes: list[Shape] = [self._clone(s) for s in (shapes or [])]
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
        # 新建画笔的默认端点箭头（也可在样式面板里对选中的画笔单独改）
        self._pen_arrow_start = False
        self._pen_arrow_end = False
        self._selected: Shape | None = None
        # 布尔运算多选（Ctrl / Shift 点选封闭图形）
        self._multi: list[Shape] = []

        # 撤销栈：记录「新增标注 / 删除 / 布尔运算 / 整图变换」的顺序
        self._op_stack: list[str] = []
        self._transform_snapshots: list[tuple[QImage, list[Shape]]] = []
        self._delete_snapshots: list[tuple[int, Shape]] = []   # (原索引, 被删标注)
        self._bool_snapshots: list[tuple[list[int], list[Shape], Shape]] = []

        self._mode = "idle"  # idle | drawing | dragging_shape | reshaping_arrow
        self._drag_origin: QPoint | None = None
        self._drag_shape: Shape | None = None
        self._drag_shape_origin: QPoint | None = None
        self._drag_shape_snapshot: dict | None = None
        self._reshape_arrow: Shape | None = None
        self._reshape_which = ""
        # 选中矩形 / 椭圆后拖四角缩放
        self._resize_shape: Shape | None = None
        self._resize_shape_corner = ""               # nw / ne / se / sw
        self._resize_shape_base: QRect | None = None
        self._resize_shape_center = QPointF()        # 拖动开始时的旋转中心
        self._resize_shape_angle = 0.0              # 拖动开始时的角度
        # 拖动旋转柄旋转矩形 / 椭圆 / 文字
        self._rotating_shape: Shape | None = None
        self._rotate_base_angle = 0.0
        self._rotate_start_pos = QPoint()
        self._rotate_center = QPointF()

        # VA54：多边形锚点 / 贝塞尔控制柄拖动
        self._poly_vertex: tuple[Shape, int] | None = None
        self._poly_handle: tuple[Shape, int, int] | None = None
        self._poly_active_vertex = -1      # 样式面板「平滑 / 尖角」作用的锚点
        # VA54：裁剪 / 抠图参数与状态
        self._clip_keep = True
        self._clip_feather = 0
        # 从裁剪面板的「矩形/椭圆/多边形」引导按钮进入绘制时为 True；
        # 画完封闭区域后自动回到裁剪工具，保证「应用裁剪」按钮不消失。
        self._clip_pending = False
        self._matte_brush = "keep"      # 一阶段 keep=加入主体 / erase=剔除；二阶段同值=保留/擦除
        self._matte_size = 26
        self._matte_smooth = 3
        self._matte_active = False      # 已确认执行抠图，笔刷修正可用
        # VA54.1：PS「选择主体」式流程——先自动识别选区并高亮边缘，用户用
        # 笔刷把区域加入/剔出选区，确认后才执行抠图。
        self._matte_gc = None           # GrabCut 掩码（np.uint8）或 None
        self._matte_preview = None      # 0/255 前景预览选区
        self._matte_soft = None         # AI 输出的 0~255 连续 alpha（无则 None）
        self._matte_engine = ""         # "ai" | "grabcut"
        self._matte_add = None          # 绿色笔刷种子（加入主体）
        self._matte_rm = None           # 红色笔刷种子（从主体剔除）
        self._matte_overlay = None      # 缓存的遮罩层 QImage（贴底图绘制）
        self._matte_dirty = False       # 本轮笔刷画了新种子，松手需重算
        self._matte_source: QImage | None = None  # 执行抠图前的原图
        # VA54.8：人工辅助识别——用户描一圈主体轮廓，AI/GrabCut 各算后取优
        self._matte_outline_pending = False   # 面板点了「描轮廓辅助」，等待用户画
        self._matte_outline_pts: list = []    # 图像坐标轮廓点 [(x,y), ...]
        # VA54.8：磁性套索——预计算边缘强度图，采样点自动吸附到真实边界
        self._matte_edge_map = None           # np.ndarray | None
        self._matte_outline_raw = None        # 上一次鼠标原始位置（QPoint）
        self._matte_outline_cursor = None     # 当前鼠标位置（画吸附范围圈）
        # VA54.9：套索开始时缓存的 AI 结果，供识别复用（避免推理两次）
        self._matte_guide_ai_res = None
        # VA54.9：布尔后处理——"" 普通套索识别 / "intersect" 取交集 / "union" 取并集
        self._matte_bool_mode = ""

        # VA55.0：修复画笔——在图上涂抹要去掉的水印/杂物后修复
        # VA55.1：自动模式优先做半透明水印反解（还原底层颜色），不适用再 inpaint
        self._heal_size = 28                 # 笔刷直径（图像像素）
        self._heal_method = "auto"           # auto | ai | unblend | telea | ns
        self._heal_ai_busy = False           # AI 修补后台运行中
        self._heal_ai_thread = None
        self._heal_ai_worker = None
        self._heal_mask = None               # np.uint8 (h, w)，255=待修补
        self._heal_overlay = None            # QImage（红色半透明遮罩，贴底图绘制）
        self._heal_overlay_view = None       # overlay 的 numpy 视图（按圆盘写像素）
        self._heal_has_mask = False
        self._heal_stroke_last = None        # 上一笔位置（QPoint | None）
        self._heal_cursor = None             # 鼠标位置（画笔刷范围提示圈）

        # 视图变换：把物理图像坐标映射到画布像素
        self.view_scale = 1.0
        self._fit_scale = 1.0         # 「适应窗口」的基准比例
        self._zoom = 1.0              # 用户放缩倍率（相对适应窗口）
        self.off_x = 0.0
        self.off_y = 0.0
        self._pan_origin: QPoint | None = None
        self._pan_off = (0.0, 0.0)

        # 重绘节流
        self._last_repaint = 0.0
        self._pending_repaint = False
        self._dirty: QRect | None = None

        self._text_edit: QLineEdit | None = None
        self._editing_shape: Shape | None = None

        # 浮动工具条：排除「长截图」（编辑器无滚动拼接）；v41 再排除
        # 「钉在桌面 / 复制」——顶部图标栏已有这两个，底部 Dock 不重复。
        self.toolbar = Toolbar(
            self, exclude=("长截图", "确定", "钉在桌面", "复制"))
        self.toolbar.hide()
        self.toolbar.tool_changed.connect(self._set_tool)
        self.toolbar.undo_clicked.connect(self.undo)
        self.toolbar.close_clicked.connect(self.close_requested.emit)
        self.toolbar.copy_clicked.connect(lambda: self.copy_requested.emit(self.compose()))
        self.toolbar.pin_clicked.connect(lambda: self.pin_requested.emit(self.compose()))
        self.toolbar.save_clicked.connect(lambda: self.save_requested.emit(self.compose()))
        self.toolbar.ocr_clicked.connect(lambda: self.ocr_requested.emit(self.base.copy()))
        self.toolbar.style_clicked.connect(self._toggle_style_panel)
        # VA54：Dock 布尔按钮组（多边形与裁剪之间）弹出命令的执行入口
        self.toolbar.bool_op_requested.connect(self._on_bool_op)
        self.toolbar.set_bool_ready(False)
        self.toolbar.rot_cw_clicked.connect(lambda: self.transform_image("cw"))
        self.toolbar.rot_ccw_clicked.connect(lambda: self.transform_image("ccw"))
        self.toolbar.flip_h_clicked.connect(lambda: self.transform_image("flip_h"))
        self.toolbar.flip_v_clicked.connect(lambda: self.transform_image("flip_v"))

        self.style_panel = StylePanel(self, show_pen_arrows=True)
        self.style_panel.hide()
        self.style_panel.style_changed.connect(self._apply_style)

        # 取字：逐行盖回原文位置的覆盖层 + 识别中/降级用的整块文本面板
        self.ocr_panel = OcrPanel(self)
        self.ocr_panel.hide()
        self.ocr_panel.closed.connect(self._hide_ocr_panel)
        self.ocr_layer = OcrLayer(self)
        self.ocr_layer.hide()
        self.ocr_layer.closed.connect(self._hide_ocr_panel)
        self._ocr_lines: list[dict] = []
        self._ocr_backend = ""
        self._ocr_cancelled = False     # 识别中按 Esc：忽略迟到的识别结果

        self._fit()
        self._set_tool("select")
        self.toolbar._on_tool("select")

    # ------------------------------------------------------------ 视图变换
    def set_pen_arrows(self, start: bool, end: bool) -> None:
        """设新建画笔/直线的默认端点箭头；若正选中一条画笔或直线，也同时改它。"""
        self._pen_arrow_start = bool(start)
        self._pen_arrow_end = bool(end)
        if self._selected is not None and self._selected.kind in ("pen", "line"):
            self._selected.pen_arrow_start = self._pen_arrow_start
            self._selected.pen_arrow_end = self._pen_arrow_end
        self._refresh_style_panel()
        self.update()

    def _fit(self) -> None:
        """根据当前窗口大小计算缩放与居中偏移，使整张截图恰好装下。"""
        if self.base.isNull():
            return
        pad = 24
        avail_w = max(40, self.width() - 2 * pad - self._right_inset())
        avail_h = max(40, self.height() - 2 * pad)
        iw, ih = self.base.width(), self.base.height()
        scale = min(avail_w / iw, avail_h / ih, 1.0)
        if scale <= 0:
            scale = 0.1
        self._fit_scale = scale
        self.view_scale = scale * self._zoom
        # 放大到超过窗口时保持居中（偏移可为负），配合中键拖动浏览其它区域
        self.off_x = max(pad, (self.width() - self._right_inset() - iw * self.view_scale) / 2.0)
        self.off_y = (self.height() - ih * self.view_scale) / 2.0
        # v45：_fit 也可能由「适应窗口」命令（而非 resizeEvent）触发，
        # 此时 Qt 不会自动重绘——不显式 update() 就会出现「算了新比例但画面不动」。
        self.update()
        self.zoom_changed.emit(self.view_scale)

    # ------------------------------------------------------------ 视图放缩
    def _set_view_scale(self, scale: float, anchor: QPoint | None = None) -> None:
        """以 anchor（屏幕坐标）为不动点设置显示比例；不影响导出分辨率。"""
        scale = max(0.05, min(16.0, float(scale)))
        if anchor is None:
            anchor = QPoint(self.width() // 2, self.height() // 2)
        ip = self._to_image(anchor)                 # 用旧比例求锚点对应的图像坐标
        self.view_scale = scale
        self._zoom = scale / max(self._fit_scale, 1e-6)
        self.off_x = anchor.x() - ip.x() * scale
        self.off_y = anchor.y() - ip.y() * scale
        if self._text_edit is not None:
            self._commit_text()                     # 编辑中的文字框不跟着缩放，先提交
        self._place_ocr_layer()                     # 取字行块按新比例重新盖回
        self.zoom_changed.emit(self.view_scale)
        self.update()

    def zoom_in(self) -> None:
        if not require_pro(self):
            return
        self._set_view_scale(self.view_scale * 1.25)

    def zoom_out(self) -> None:
        if not require_pro(self):
            return
        self._set_view_scale(self.view_scale / 1.25)

    def zoom_actual(self) -> None:
        if not require_pro(self):
            return
        self._set_view_scale(1.0)

    def zoom_fit(self) -> None:
        """适应窗口：整张图缩放到恰好装下，并重新居中（v45 修复无重绘）。"""
        if not require_pro(self):
            return
        self._zoom = 1.0
        self._fit()
        self._place_ocr_layer()                     # 取字行块按新比例重新盖回

    def wheelEvent(self, ev) -> None:  # noqa: N802
        """Ctrl + 滚轮：以光标所在点为锚点放缩。"""
        if ev.modifiers() & Qt.ControlModifier:
            if not require_pro(self):
                ev.accept()
                return
            delta = ev.angleDelta().y()
            if delta:
                self._set_view_scale(
                    self.view_scale * (1.15 ** (delta / 120.0)),
                    ev.position().toPoint(),
                )
            ev.accept()
            return
        super().wheelEvent(ev)

    def _to_screen(self, ip: QPoint) -> QPoint:
        return QPoint(
            int(round(self.off_x + ip.x() * self.view_scale)),
            int(round(self.off_y + ip.y() * self.view_scale)),
        )

    def _to_image(self, sp: QPoint) -> QPoint:
        return QPoint(
            int(round((sp.x() - self.off_x) / self.view_scale)),
            int(round((sp.y() - self.off_y) / self.view_scale)),
        )

    @staticmethod
    def _clone(s: Shape) -> Shape:
        ns = Shape(kind=s.kind)
        ns.color = QColor(s.color)
        ns.width = s.width
        ns.line_style = s.line_style
        ns.text = s.text
        ns.font_size = s.font_size
        ns.bold = s.bold
        ns.bg_color = QColor(s.bg_color) if s.bg_color else None
        ns.bg_border = bool(getattr(s, "bg_border", False))
        ns.bg_border_color = (QColor(s.bg_border_color) if s.bg_border_color else None)
        ns.bg_border_width = int(getattr(s, "bg_border_width", 2))
        ns.bg_border_style = getattr(s, "bg_border_style", "solid")
        ns.fill_color = QColor(s.fill_color) if s.fill_color else None
        if s.rect is not None:
            ns.rect = QRect(s.rect)
        if s.start is not None:
            ns.start = QPoint(s.start)
        if s.end is not None:
            ns.end = QPoint(s.end)
        if s.points:
            ns.points = [QPoint(p) for p in s.points]
        if s.pos is not None:
            ns.pos = QPoint(s.pos)
        ns.pen_arrow_start = bool(getattr(s, "pen_arrow_start", False))
        ns.pen_arrow_end = bool(getattr(s, "pen_arrow_end", False))
        ns.angle = float(getattr(s, "angle", 0.0) or 0.0)
        ns.closed = bool(getattr(s, "closed", True))
        ns.smooth_flags = [bool(x) for x in getattr(s, "smooth_flags", [])]
        ns.rings = [int(n) for n in (getattr(s, "rings", None) or [])]
        ns.curved_edges = {
            int(i): (QPointF(c[0]), QPointF(c[1]))
            for i, c in (getattr(s, "curved_edges", {}) or {}).items()
            if c and len(c) == 2
        }
        sp = getattr(s, "path", None)
        if sp is not None:
            ns.path = QPainterPath(sp)
        return ns

    # ------------------------------------------------------------ 工具 / 样式
    def _set_tool(self, key: str) -> None:
        self._tool = key
        if key != "select":
            self._multi = []
        # VA54：切换工具即清空布尔选集，Dock 开关随之置灰
        self.toolbar.set_bool_ready(False)
        # VA55.0：离开修复画笔即丢弃未执行的涂抹遮罩与提示
        if key != "heal":
            self._heal_clear_mask(reset_status=False)
            self._heal_cursor = None
            self._heal_set_status("")
        # VA54：切到非封闭绘制工具时退出「裁剪引导」流程
        if key not in ("rect", "ellipse", "polygon", "clip"):
            self._clip_pending = False
        # VA54：切换工具时放弃未闭合的多边形草稿
        if self._mode == "polydrawing":
            self._draft = None
            self._mode = "idle"
        # 马赛克没有可调样式：切到马赛克工具时立刻收起已打开的样式面板
        if key == "mosaic":
            self.style_panel.hide()
        elif key in ("polygon", "clip", "matte", "heal"):
            # 三个新工具都有专属面板。
            # VA54 修复：进入裁剪工具时必须保留已选中的封闭区域——画完矩形
            # 后直接点 Dock 的裁剪图标是正常操作路径，旧代码在这里把
            # _selected 清掉，导致「应用裁剪」因拿不到选区而静默失败。
            if key == "clip":
                self._clip_pending = False
                sel = getattr(self, "_selected", None)
                if sel is None or sel.kind not in CLOSED_TOOLS:
                    self._selected = None
            elif key == "matte":
                self._clip_pending = False
                self._selected = None
                # VA54.1：进入抠图工具立即自动识别主体（不出选区时不抠图）
                self._matte_detect()
            elif key == "heal":
                self._clip_pending = False
                self._selected = None
                # VA55.0：进入修复画笔——清空上一轮涂抹，准备重新画
                self._heal_clear_mask(reset_status=False)
                self._heal_set_status("")
            self._refresh_style_panel()
            self._place_style_panel()
            self.style_panel.show()
            self.style_panel.raise_()
            self.update()
        elif key != "matte":
            # VA54.1：离开抠图工具时清掉 PS 式选区与抠图底图
            self._matte_clear_sel()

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
        else:
            self._refresh_style_panel()
            self._place_style_panel()
            self.style_panel.show()
            self.style_panel.raise_()

    def _refresh_style_panel(self) -> None:
        defaults = {
            "color": QColor(self._color),
            "width": self._width,
            "line_style": self._line_style,
            "font_size": self._font_size,
            "bg_color": QColor(self._bg_color) if self._bg_color else None,
            "bg_border": self._bg_border,
            "bg_border_color": (QColor(self._bg_border_color)
                                if self._bg_border_color else None),
            "bg_border_width": self._bg_border_width,
            "bg_border_style": self._bg_border_style,
            "fill_color": None,
            "pen_arrow_start": self._pen_arrow_start,
            "pen_arrow_end": self._pen_arrow_end,
        }
        self.style_panel.set_state(self._selected, defaults,
                                   tool=getattr(self, "_tool", None),
                                   multi=getattr(self, "_multi", None))
        # VA54：Ctrl/Shift 加选只走这里刷新，同步 Dock 布尔开关亮灭
        self.toolbar.set_bool_ready(len(self._multi) > 1)

    def _right_inset(self) -> int:
        """右侧样式面板占用的宽度（面板可见时画布要让开）。"""
        if not self.style_panel.isVisible():
            return 0
        return max(200, self.style_panel.sizeHint().width()) + 28

    def _place_style_panel(self) -> None:
        self.style_panel.adjustSize()
        sp = self.style_panel.sizeHint()
        w = max(196, min(sp.width(), max(196, self.width() // 3)))
        x = max(8, self.width() - w - 16)
        y = 16
        h = min(sp.height(), max(160, self.height() - 32))
        self.style_panel.setGeometry(x, y, w, h)

    def _apply_style(self, changes: dict) -> None:
        target = self._selected
        for key, value in changes.items():
            # VA54：功能按钮 / 参数键（先处理，不写进 Shape）
            if key == "delete_selected":
                self.delete_selected()
                continue
            if key == "bool_op":
                self.boolean_op(str(value))
                continue
            if key == "clip_tool":
                self._set_tool(str(value))
                self.toolbar._on_tool(str(value))
                self._clip_pending = str(value) in CLOSED_TOOLS
                continue
            if key == "clip_keep":
                self._clip_keep = bool(value)
                continue
            if key == "clip_feather":
                self._clip_feather = int(value)
                continue
            if key == "clip_apply":
                self.apply_clip()
                continue
            if key == "clip_undo":
                self.undo_clip()
                continue
            if key == "matte_auto":
                self.apply_matte()
                continue
            if key == "matte_redo":
                self._matte_detect(force=True)
                continue
            if key == "matte_guide":
                self._matte_guide_begin()
                continue
            if key == "matte_bool_intersect":
                self._matte_bool_begin("intersect")
                continue
            if key == "matte_bool_union":
                self._matte_bool_begin("union")
                continue
            if key == "matte_brush":
                self._matte_brush = str(value)
                continue
            if key == "matte_size":
                self._matte_size = int(value)
                continue
            if key == "matte_refine":
                self.refine_matte("refine")
                continue
            if key == "matte_dewhite":
                self.refine_matte("dewhite")
                continue
            if key == "matte_smooth":
                self._matte_smooth = int(value)
                if self._matte_active:
                    import matting
                    self.base = matting.smooth_edges(self.base, self._matte_smooth)
                    self.update()
                continue
            if key == "matte_done":
                self.finish_matte()
                continue
            if key == "heal_apply":
                self.apply_heal()
                continue
            if key == "heal_clear":
                self.clear_heal()
                continue
            if key == "heal_size":
                self._heal_size = int(value)
                continue
            if key == "heal_method":
                self._heal_method = str(value or "auto")
                continue
            if key in ("poly_smooth", "poly_sharp"):
                idx = self._poly_active_vertex
                if idx >= 0:
                    self.set_poly_smooth(idx, key == "poly_smooth")
                continue
            if key == "poly_all_curve":
                self.curve_all_poly_edges(True)
                continue
            if key == "poly_all_line":
                self.curve_all_poly_edges(False)
                continue
            if target is not None:
                if key == "color":
                    target.color = QColor(value)
                elif key == "width":
                    target.width = int(value)
                elif key == "line_style":
                    target.line_style = value
                elif key == "fill_color":
                    target.fill_color = QColor(value) if value else None
                elif key == "font_size":
                    target.font_size = int(value)
                elif key == "bold":
                    target.bold = bool(value)
                elif key == "bg_color":
                    target.bg_color = QColor(value) if value else None
                elif key == "bg_border":
                    target.bg_border = bool(value)
                elif key == "bg_border_color":
                    target.bg_border_color = QColor(value) if value else None
                elif key == "bg_border_width":
                    target.bg_border_width = int(value)
                elif key == "bg_border_style":
                    target.bg_border_style = value
                elif key == "pen_arrow_start":
                    target.pen_arrow_start = bool(value)
                elif key == "pen_arrow_end":
                    target.pen_arrow_end = bool(value)
                elif key == "angle" and target.kind in ROTATABLE_KINDS:
                    target.angle = normalize_angle(float(value))
            else:
                if key == "color":
                    self._color = QColor(value)
                elif key == "width":
                    self._width = int(value)
                elif key == "line_style":
                    self._line_style = value
                elif key == "font_size":
                    self._font_size = int(value)
                elif key == "bg_color":
                    self._bg_color = QColor(value) if value else None
                elif key == "bg_border":
                    self._bg_border = bool(value)
                elif key == "bg_border_color":
                    self._bg_border_color = QColor(value) if value else None
                elif key == "bg_border_width":
                    self._bg_border_width = int(value)
                elif key == "bg_border_style":
                    self._bg_border_style = value
                elif key == "pen_arrow_start":
                    self._pen_arrow_start = bool(value)
                elif key == "pen_arrow_end":
                    self._pen_arrow_end = bool(value)
        self.update()

    def _on_select_changed(self) -> None:
        # VA54：布尔开关按钮跟随选集数量亮灭（多边形与裁剪之间的 Dock 组）
        self.toolbar.set_bool_ready(len(self._multi) > 1)
        if not self._style_panel_allowed():
            # 马赛克工具 / 选中马赛克：不弹面板，已经开着的也收起
            self.style_panel.hide()
        elif self._selected is not None:
            self._refresh_style_panel()
            self._place_style_panel()
            self.style_panel.show()
            self.style_panel.raise_()
        else:
            self.style_panel.hide()
        self.update()

    def undo(self) -> None:
        if self._draft is not None:
            self._draft = None
            self._mode = "idle"
            self.update()
            return
        # 按操作顺序撤销：整图变换恢复快照，新增标注则弹掉最后一条
        op = self._op_stack.pop() if self._op_stack else "shape"
        if op == "transform":
            if self._transform_snapshots:
                base, shapes = self._transform_snapshots.pop()
                self.base = base
                self.shapes = shapes
            self._selected = None
            self.style_panel.hide()
            self._heal_clear_mask(reset_status=False)
            if self._tool == "heal":
                # 撤销修复后保持修复画笔面板可见，方便缩小范围重试
                self._heal_set_status("")
                self._refresh_style_panel()
                self.style_panel.show()
                self.style_panel.raise_()
            self._fit()
            self._place_toolbar()
            if self._tool == "heal":
                self._place_style_panel()
            self.update()
            return
        if op == "delete":
            if self._delete_snapshots:
                idx, shape = self._delete_snapshots.pop()
                self.shapes.insert(min(idx, len(self.shapes)), shape)
                self._selected = shape
                self._on_select_changed()
            else:
                self._selected = None
                self.update()
            return
        if op == "bool":
            if self._bool_snapshots:
                indices, saved, result = self._bool_snapshots.pop()
                if result in self.shapes:
                    self.shapes.remove(result)
                for i, s in zip(indices, saved):
                    self.shapes.insert(min(i, len(self.shapes)), s)
                self._multi = list(saved)
                self._selected = saved[0] if saved else None
                self._on_select_changed()
            return
        if self.shapes:
            self._selected = None
            self.shapes.pop()
            self._on_select_changed()
        else:
            self._selected = None
            self.update()

    # ------------------------------------------------------- 删除 / 布尔运算
    def delete_selected(self) -> bool:
        """删除当前选中的标注，进撤销栈（Ctrl+Z 可恢复）。"""
        if self._selected is None:
            return False
        self._commit_text()
        s = self._selected
        if s is None:
            return False
        try:
            idx = self.shapes.index(s)
        except ValueError:
            return False
        self.shapes.pop(idx)
        self._delete_snapshots.append((idx, self._clone(s)))
        self._op_stack.append("delete")
        self._selected = None
        self._multi = [m for m in self._multi if m is not s]
        self._on_select_changed()
        self.update()
        return True

    def _on_bool_op(self, mode: str) -> None:
        """Dock 布尔按钮组弹出命令 → 执行并 / 差 / 交 / 异或。"""
        self.boolean_op(mode)

    def boolean_op(self, mode: str) -> bool:
        """对多选封闭图形做并 / 差 / 交 / 异或，结果是可编辑的多环多边形。"""
        if mode not in ("union", "subtract", "intersect", "xor"):
            return False
        shapes = [s for s in self._multi
                  if s in self.shapes and (
                      s.kind in CLOSED_TOOLS
                      or getattr(s, "path", None) is not None)]
        if len(shapes) < 2:
            return False
        self._commit_text()
        paths = [shape_outline_path(s) for s in shapes]
        if any(p.isEmpty() for p in paths):
            return False
        result = QPainterPath(paths[0])
        for p in paths[1:]:
            if mode == "union":
                result = result.united(p)
            elif mode == "subtract":
                result = result.subtracted(p)
            elif mode == "intersect":
                result = result.intersected(p)
            else:
                # Qt6 的 QPainterPath 没有 xored：用 (A-B)∪(B-A)
                a = result
                result = a.subtracted(p).united(p.subtracted(a))
        if result.isEmpty():
            return False
        # 布尔结果拆成顶点环（外环 + 挖孔环）：像普通多边形一样可以
        # 拖锚点、双击边加曲线，而不是一条不可编辑的死路径。
        pts: list[QPoint] = []
        sizes: list[int] = []
        for poly in result.toSubpathPolygons():
            n = poly.count()
            if n < 3:
                continue
            sizes.append(n)
            pts.extend(
                QPoint(int(round(pf.x())), int(round(pf.y()))) for pf in poly)
        if not pts:
            return False
        out = self._clone(shapes[0])
        out.kind = "polygon"
        out.path = None
        out.rect = None
        out.points = pts
        out.rings = sizes
        out.angle = 0.0
        out.closed = True
        out.smooth_flags = [False] * len(pts)
        out.curved_edges = {}
        indices = [self.shapes.index(s) for s in shapes]
        snapshot = [self._clone(s) for s in shapes]
        for s in shapes:
            self.shapes.remove(s)
        self.shapes.append(out)
        self._bool_snapshots.append((indices, snapshot, out))
        self._op_stack.append("bool")
        self._selected = out
        self._multi = []
        self._on_select_changed()
        self.update()
        return True

    # ------------------------------------------------------------ 命中检测
    @staticmethod
    def _bbox(s: Shape) -> QRect | None:
        sp = getattr(s, "path", None)
        if sp is not None and not sp.isEmpty():
            return sp.boundingRect().toRect()
        if s.kind in ("rect", "ellipse", "mosaic") and s.rect:
            return QRect(s.rect)
        if s.kind in ("arrow", "line") and s.start and s.end:
            return QRect(s.start, s.end).normalized()
        if s.kind in ("pen", "polygon") and len(s.points) >= 2:
            r = QRect(s.points[0], s.points[0])
            for p in s.points:
                r = r.united(QRect(p, p))
            return r
        if s.kind == "text" and s.pos:
            # 与 shape_text_box 保持一致（含 bold），旋转中心才准确
            return shape_text_box(s)
        return None

    def _select_shape_at(self, pos: QPoint) -> bool:
        for s in reversed(self.shapes):
            bb = self._bbox(s)
            if bb is None:
                continue
            local = (
                shape_unrotate_point(s, pos).toPoint()
                if s.kind in ROTATABLE_KINDS else pos
            )
            if s.kind == "text":
                if bb.contains(local):
                    self._selected = s
                    self._on_select_changed()
                    return True
                continue
            # 线条类：点到图形边界的容差命中
            tol = max(6, int(self._width / self.view_scale) + 6) if s.kind != "pen" else 6
            if s.kind in ("rect", "ellipse", "mosaic"):
                grown = bb.adjusted(-tol, -tol, tol, tol)
                if grown.contains(local):
                    self._selected = s
                    self._on_select_changed()
                    return True
            elif s.kind in ("arrow", "line"):
                if self._near_seg(pos, s.start, s.end, tol):
                    self._selected = s
                    self._on_select_changed()
                    return True
            elif s.kind == "pen":
                if self._near_any_seg(pos, s.points, tol):
                    self._selected = s
                    self._on_select_changed()
                    return True
            elif s.kind == "polygon":
                sp = getattr(s, "path", None)
                if sp is not None and not sp.isEmpty():
                    # 布尔结果：路径命中 + 边界容差探针
                    hit = sp.contains(QPointF(pos))
                    if not hit:
                        probe = QPainterPath()
                        probe.addEllipse(QRectF(
                            pos.x() - tol, pos.y() - tol, 2 * tol, 2 * tol))
                        hit = sp.intersects(probe)
                    if hit:
                        self._selected = s
                        self._on_select_changed()
                        return True
                    continue
                segs = self._poly_segments(s)
                if any(self._near_seg(pos, a, b, tol) for a, b in segs):
                    self._selected = s
                    self._on_select_changed()
                    return True
        self._selected = None
        self._on_select_changed()
        return False

    @staticmethod
    def _poly_segments(s: Shape) -> list[tuple[QPoint, QPoint]]:
        """多边形所有边（多环感知）：返回 [(起点, 终点), ...]。"""
        segs: list[tuple[QPoint, QPoint]] = []
        for start, n in poly_ring_bounds(s):
            count = n if getattr(s, "closed", True) else n - 1
            for i in range(start, start + count):
                segs.append((s.points[i], s.points[poly_next_vertex(s, i)]))
        return segs

    @staticmethod
    def _dist_to_seg(p: QPoint, a: QPoint, b: QPoint) -> float:
        dx, dy = b.x() - a.x(), b.y() - a.y()
        if dx == 0 and dy == 0:
            return ((p.x() - a.x()) ** 2 + (p.y() - a.y()) ** 2) ** 0.5
        t = ((p.x() - a.x()) * dx + (p.y() - a.y()) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        cx, cy = a.x() + t * dx, a.y() + t * dy
        return ((p.x() - cx) ** 2 + (p.y() - cy) ** 2) ** 0.5

    def _near_seg(self, p: QPoint, a: QPoint, b: QPoint, tol: int) -> bool:
        return self._dist_to_seg(p, a, b) <= tol

    def _near_any_seg(self, p: QPoint, pts: list[QPoint], tol: int) -> bool:
        return any(
            self._near_seg(p, pts[i], pts[i + 1], tol) for i in range(len(pts) - 1)
        )

    def _hit_arrow_endpoint(self, pos: QPoint, selected_only: bool = False):
        cands = (
            [self._selected]
            if (selected_only and self._selected and self._selected.kind in ("arrow", "line"))
            else (
                ([self._selected] if (self._selected and self._selected.kind in ("arrow", "line")) else [])
                + [s for s in reversed(self.shapes) if s.kind in ("arrow", "line") and s is not self._selected]
            )
        )
        r2 = (ARROW_HANDLE_HIT / max(self.view_scale, 1e-3)) ** 2
        for s in cands:
            if s is None:
                continue
            for which in ("start", "end"):
                pt = s.start if which == "start" else s.end
                if pt is None:
                    continue
                d = pos - pt
                if d.x() * d.x() + d.y() * d.y() <= r2:
                    return (s, which)
        return None

    # ------------------------------------------------------------ VA54 多边形锚点
    def _poly_candidates(self) -> list[Shape]:
        cands: list[Shape] = []
        if self._selected is not None and self._selected.kind == "polygon":
            cands.append(self._selected)
        cands += [s for s in reversed(self.shapes)
                  if s.kind == "polygon" and s is not self._selected]
        return cands

    def _poly_hit_vertex(self, pos: QPoint):
        r = SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)
        for s in self._poly_candidates():
            for i, pt in enumerate(s.points):
                if self._dist_to_seg(pos, pt, pt) <= r:
                    return (s, i)
        return None

    @staticmethod
    def _poly_default_controls(s: Shape, i: int) -> tuple[QPointF, QPointF]:
        """边的默认控制点：先沿边均匀分布，拖控制柄再改曲率。"""
        pts = s.points
        a, b = QPointF(pts[i]), QPointF(pts[poly_next_vertex(s, i)])
        d = b - a
        return (a + d / 3.0, a + d * 2.0 / 3.0)

    @staticmethod
    def _poly_smooth_controls(s: Shape, i: int) -> tuple[QPointF, QPointF]:
        """平滑节点的控制点：用相邻点切线（Catmull-Rom 近似）。"""
        pts = s.points
        p0 = QPointF(pts[poly_prev_vertex(s, i)])
        p1 = QPointF(pts[i])
        p2 = QPointF(pts[poly_next_vertex(s, i)])
        p3 = QPointF(pts[poly_next_vertex(s, poly_next_vertex(s, i))])
        return (p1 + (p2 - p0) / 6.0, p2 - (p3 - p1) / 6.0)

    def _poly_controls(self, s: Shape, i: int) -> tuple[QPointF, QPointF]:
        ctrl = (getattr(s, "curved_edges", {}) or {}).get(i)
        if ctrl and len(ctrl) == 2:
            return (QPointF(ctrl[0]), QPointF(ctrl[1]))
        return self._poly_default_controls(s, i)

    def _poly_hit_handle(self, pos: QPoint):
        r = SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)
        for s in self._poly_candidates():
            edges = getattr(s, "curved_edges", {}) or {}
            for i in sorted(edges):
                for which, pt in enumerate(self._poly_controls(s, i)):
                    if self._dist_to_seg(pos, pt, pt) <= r:
                        return (s, i, which)
        return None

    def _poly_hit_edge(self, pos: QPoint):
        """双击边：返回多边形与最靠近的边序号（多环感知）。"""
        tol = max(8, SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3))
        best = None
        best_d = tol + 1
        for s in self._poly_candidates():
            for start, n in poly_ring_bounds(s):
                count = n if getattr(s, "closed", True) else n - 1
                for i in range(start, start + count):
                    a = s.points[i]
                    b = s.points[poly_next_vertex(s, i)]
                    d = self._dist_to_seg(pos, a, b)
                    if d < best_d:
                        best_d, best = d, (s, i)
        return best

    def set_poly_smooth(self, index: int, smooth: bool) -> bool:
        """样式面板：把第 index 个锚点设为平滑 / 尖角。"""
        s = self._selected
        if s is None or s.kind != "polygon" or index < 0 or index >= len(s.points):
            return False
        flags = list(getattr(s, "smooth_flags", []) or [])
        while len(flags) < len(s.points):
            flags.append(False)
        flags[index] = bool(smooth)
        s.smooth_flags = flags
        # 与该锚点相连的两条边（边键 = 边起点顶点的全局下标）
        for e in (poly_prev_vertex(s, index), index):
            if smooth:
                s.curved_edges[e] = self._poly_smooth_controls(s, e)
            elif not flags[e] and not flags[poly_next_vertex(s, e)]:
                s.curved_edges.pop(e, None)
        self.update()
        return True

    def curve_poly_edge(self, s: Shape, index: int, on: bool = True) -> bool:
        """双击边 / 面板按钮：把一条边转成曲线或还原直线。"""
        if s is None or s.kind != "polygon" or not s.points:
            return False
        if on:
            s.curved_edges[index] = self._poly_default_controls(s, index)
        else:
            s.curved_edges.pop(index, None)
        self.update()
        return True

    def curve_all_poly_edges(self, on: bool = True) -> bool:
        s = self._selected
        if s is None or s.kind != "polygon" or not s.points:
            return False
        for start, n in poly_ring_bounds(s):
            count = n if getattr(s, "closed", True) else n - 1
            for i in range(start, start + count):
                self.curve_poly_edge(s, i, on)
        return True

    # ------------------------------------------------------------ 形状四角
    def _selected_corner_rect(self) -> QRect | None:
        """仅当选中矩形 / 椭圆时返回它的外接矩形，其它标注返回 None。"""
        s = self._selected
        if s is None or s.kind not in ("rect", "ellipse") or not s.rect:
            return None
        return s.rect.normalized()

    def _hit_shape_corner(self, pos: QPoint) -> str:
        """pos 是图像坐标；四角按旋转后的位置命中，半径按显示比例反算。"""
        hit = max(1, int(SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)))
        return shape_hit_rotated_corner(self._selected, pos, hit)

    def _shape_corner_points(self) -> list[QPoint]:
        """四角控制柄的屏幕坐标（随形状旋转，半径固定为屏幕像素）。"""
        s = self._selected
        if s is None or s.kind not in ("rect", "ellipse"):
            return []
        return [self._to_screen(pt) for pt in shape_rotated_corners(s)]

    # ---------------------------------------------------------- 形状旋转
    def _rotate_handle_dist(self) -> int:
        """旋转柄与顶边的图像坐标距离：让屏幕上的距离大致恒定。"""
        return max(18, int(round(ROTATE_HANDLE_DIST / max(self.view_scale, 0.05))))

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
        hit = ROTATE_HANDLE_HIT / max(self.view_scale, 1e-3)
        d = QPointF(pos) - QPointF(h)
        return d.x() * d.x() + d.y() * d.y() <= hit * hit

    def _begin_shape_rotate(self, pos: QPoint) -> None:
        s = self._selected
        self._mode = "rotating_shape"
        self._rotating_shape = s
        self._rotate_base_angle = shape_angle(s)
        self._rotate_start_pos = QPoint(pos)
        self._rotate_center = shape_rotate_center(s)
        self.setCursor(rotate_cursor())

    def _apply_shape_rotate(self, pos: QPoint, snap: bool = False) -> None:
        s = self._rotating_shape
        if s is None:
            return
        s.angle = rotate_angle_from_drag(
            self._rotate_base_angle, self._rotate_center,
            self._rotate_start_pos, pos, snap,
        )
        self._repaint()

    def rotate_selected(self, degrees: float) -> bool:
        """菜单 / 快捷键：把选中形状按 90° 步进旋转。"""
        s = self._selected
        if s is None or s.kind not in ROTATABLE_KINDS:
            return False
        s.angle = normalize_angle(shape_angle(s) + float(degrees))
        self._refresh_style_panel()
        self.update()
        return True

    # ------------------------------------------------------------ 几何辅助
    @staticmethod
    def _shape_geometry(s: Shape) -> dict:
        return {
            "rect": QRect(s.rect) if s.rect else None,
            "start": QPoint(s.start) if s.start else None,
            "end": QPoint(s.end) if s.end else None,
            "points": list(s.points) if s.points else [],
            "pos": QPoint(s.pos) if s.pos else None,
            "curved_edges": {
                i: (QPointF(c[0]), QPointF(c[1]))
                for i, c in (getattr(s, "curved_edges", {}) or {}).items()
            },
            "smooth_flags": list(getattr(s, "smooth_flags", []) or []),
            "path": (QPainterPath(s.path)
                     if getattr(s, "path", None) is not None else None),
        }

    @staticmethod
    def _translate_shape(s: Shape, delta: QPoint) -> None:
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
        elif s.kind == "polygon" and s.points:
            d = QPointF(delta)
            s.points = [p + delta for p in s.points]
            s.curved_edges = {
                i: (c[0] + d, c[1] + d)
                for i, c in (getattr(s, "curved_edges", {}) or {}).items()
            }
        elif s.kind == "text" and s.pos:
            s.pos += delta

    @staticmethod
    def _restore_shape_geometry(s: Shape, snap: dict) -> None:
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
        if "curved_edges" in snap and s.kind == "polygon":
            s.curved_edges = dict(snap["curved_edges"])
        if "smooth_flags" in snap and s.kind == "polygon":
            s.smooth_flags = list(snap["smooth_flags"])
        if snap.get("path") is not None:
            s.path = QPainterPath(snap["path"])

    # ------------------------------------------------------------ 文字工具
    def _begin_text(self, ipos: QPoint, existing: Shape | None = None) -> None:
        self._commit_text()
        e = QLineEdit(self)
        fs = (existing.font_size if existing else self._font_size)
        e.setStyleSheet(
            "QLineEdit { background: rgba(0,0,0,160); color: %s; "
            "border: 1px dashed #0aaeff; padding: 2px; }" % (
                _text_edit_color(existing.color if existing else QColor(self._color))
            )
        )
        if existing is not None:
            e.setText(existing.text)
            self._editing_shape = existing
        else:
            self._editing_shape = None
        f = e.font()
        f.setPixelSize(max(9, int(round(fs * self.view_scale))))
        e.setFont(f)
        e.resize(300, max(20, int(round(fs * self.view_scale)) + 16))
        e.show()
        # 输入框左上角 ≠ Shape.pos（基线）：编辑已有文字时把输入框反放到
        # 原字上；旋转过的文字先将其基线点映射到旋转后坐标。
        off = text_edit_baseline_offset(e)
        if existing is not None:
            base = shape_rotate_point(existing, existing.pos)
            e.move(self._to_screen(base) - off)
        else:
            e.move(self._to_screen(ipos))
        e.setFocus()
        e.selectAll()
        e.returnPressed.connect(self._commit_text)
        self._text_edit = e

    def _commit_text(self) -> None:
        e = self._text_edit
        if e is None:
            return
        self._text_edit = None
        txt = e.text().strip()
        # e.pos() 是输入框左上角；加上「左上角→文字基线」的偏移后才是
        # Shape.pos。偏移按屏幕字号计算，_to_image 会随 view_scale 还原。
        ipos = self._to_image(e.pos() + text_edit_baseline_offset(e))
        editing = self._editing_shape
        e.deleteLater()
        if editing is not None:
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
                pos=ipos,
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
            self._op_stack.append("shape")
            self._selected = s
        self._editing_shape = None
        # v31 粘滞工具：文字提交后保持文字工具，可连续输入下一个
        if self._selected is not None:
            self._on_select_changed()
        self.setFocus()
        self.update()

    # ------------------------------------------------------------ 键盘
    def keyPressEvent(self, ev) -> None:
        k = ev.key()
        mods = ev.modifiers()
        if self._ocr_active():
            if k == Qt.Key_Escape:
                # 识别过程中按 Esc = 放弃本次取字；迟到的结果不再弹出
                if self.ocr_panel.isVisible() and self.ocr_panel.is_busy():
                    self._ocr_cancelled = True
                self._hide_ocr_panel()
                return
            super().keyPressEvent(ev)
            return
        if k == Qt.Key_Escape:
            # VA54.8：磁性套索描点中按 Esc 放弃本次套索，不关闭编辑器
            if self._mode == "matte_outline":
                self._matte_outline_cancel()
                return
            # VA54：画多边形时 Esc 只放弃草稿，不关闭编辑器
            if self._mode == "polydrawing":
                self._draft = None
                self._mode = "idle"
                self.update()
                return
            self.close_requested.emit()
            return
        if k in (Qt.Key_Return, Qt.Key_Enter):
            # VA54：多边形逐点绘制时回车闭合，不触发复制
            if self._mode == "polydrawing":
                self._commit_polygon()
                return
            self.copy_requested.emit(self.compose())
            return
        if k in (Qt.Key_Delete, Qt.Key_Backspace):
            # VA54.8：磁性套索描点中，退格/Delete 删除最近一个吸附点
            if self._mode == "matte_outline" and self._matte_outline_pts:
                self._matte_outline_pts.pop()
                if not self._matte_outline_pts:
                    self._matte_outline_raw = None
                self.update()
                return
            # 删除当前选中的标注（可 Ctrl+Z 恢复）
            self.delete_selected()
            return
        if k == Qt.Key_Z and mods & Qt.ControlModifier:
            self.undo()
            return
        if k == Qt.Key_S and mods & Qt.ControlModifier:
            self.save_requested.emit(self.compose())
            return
        super().keyPressEvent(ev)

    # ------------------------------------------------------------ VA54 交互落地
    def _commit_polygon(self) -> None:
        """把逐点草稿闭合提交进标注列表（Ctrl+Z 可撤销）。"""
        d = self._draft
        self._draft = None
        self._mode = "idle"
        if d is not None and d.kind == "polygon" and len(d.points) >= 3:
            if d.points[0] == d.points[-1]:
                d.points.pop()
            d.closed = True
            d.smooth_flags = [False] * len(d.points)
            self.shapes.append(d)
            self._op_stack.append("shape")
            self._selected = d
        self._on_select_changed()
        # VA54 修复：裁剪面板引导画出的多边形闭合后回到裁剪工具
        if self._clip_pending and self._selected is not None and (
                self._selected.kind == "polygon"):
            self._clip_pending = False
            self._set_tool("clip")
            self.toolbar._on_tool("clip")
        self.update()

    def _poly_click(self, pos: QPoint) -> None:
        """多边形工具：逐点放顶点；点回起点或足够多点时闭合。"""
        d = self._draft
        if d is None or d.kind != "polygon":
            d = Shape(kind="polygon", color=QColor(self._color),
                      width=self._width, line_style=self._line_style,
                      fill_color=QColor(10, 132, 255, 60))
            d.points = []
            d.smooth_flags = []
            d.closed = True
            self._draft = d
            self._mode = "polydrawing"
        pts = d.points
        r = SHAPE_HANDLE_HIT / max(self.view_scale, 1e-3)
        if len(pts) >= 3 and self._dist_to_seg(pos, pts[0], pts[0]) <= r:
            self._commit_polygon()
            return
        pts.append(QPoint(pos))
        self.update()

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
        if result is None:
            self._heal_set_status(HEAL_MSG_FAIL)
            self.update()
            return
        self._finish_heal_apply(result, how, ratio)

    def _finish_heal_apply(self, result, how: str, ratio: float) -> None:
        """统一的撤销栈 / 底图替换 / 遮罩清理与状态提示。"""
        self._push_image_snapshot()
        self.base = result
        self._heal_clear_mask(reset_status=False)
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

    def _matte_rect_arg(self):
        """兼容旧接口：现流程不再使用矩形选区，恒返回 None（全图）。"""
        return None

    # ------------------------------------------------------------ 鼠标
    def mouseDoubleClickEvent(self, ev) -> None:
        if self._ocr_active():
            return
        pos = self._to_image(ev.position().toPoint())
        if ev.button() != Qt.LeftButton:
            return
        # VA54：双击闭合正在画的多边形
        if self._mode == "polydrawing":
            self._commit_polygon()
            return
        # VA54：双击多边形的一条边，把它转成贝塞尔曲线
        if self._tool == "select":
            hit = self._poly_hit_edge(pos)
            if hit:
                s, edge_index = hit
                if s is not self._selected:
                    self._selected = s
                    self._on_select_changed()
                self.curve_poly_edge(s, edge_index, True)
                return
        if self._selected is not None and self._selected.kind == "text":
            if self._bbox(self._selected).contains(pos):
                self._selected = self._selected
                self._on_select_changed()
                self._begin_text(pos, existing=self._selected)
                return

    def mousePressEvent(self, ev) -> None:
        if self._ocr_active():
            return
        self._commit_text()
        if ev.button() == Qt.MiddleButton:
            self._mode = "panning"
            self._pan_origin = ev.position().toPoint()
            self._pan_off = (self.off_x, self.off_y)
            self.setCursor(Qt.ClosedHandCursor)
            ev.accept()
            return
        if ev.button() == Qt.RightButton:
            # v31：右键结束当前粘滞工具，回到「选择」态（不关闭编辑器）
            if self._tool != "select":
                self._set_tool("select")
                self.toolbar._on_tool("select")
            ev.accept()
            return
        pos = self._to_image(ev.position().toPoint())
        if ev.button() != Qt.LeftButton:
            return

        # VA54：多边形控制柄 / 锚点（选择态下优先于整体拖动）
        if self._tool == "select":
            ph = self._poly_hit_handle(pos)
            if ph:
                s, edge_index, which = ph
                self._selected = s
                self._poly_handle = (s, edge_index, which)
                self._mode = "poly_handle"
                self.setCursor(Qt.SizeAllCursor)
                self._on_select_changed()
                return
            pv = self._poly_hit_vertex(pos)
            if pv:
                s, index = pv
                self._selected = s
                self._poly_active_vertex = index
                self._poly_vertex = (s, index)
                self._mode = "poly_vertex"
                self.setCursor(Qt.SizeAllCursor)
                self._on_select_changed()
                return

        # 箭头端点控制柄优先
        hit = self._hit_arrow_endpoint(pos, selected_only=self._selected is not None)
        if hit:
            self._begin_arrow_reshape(hit)
            return

        # 旋转柄（矩形 / 椭圆 / 文字）优先于四角与点选
        if self._hit_rotate_handle(pos):
            self._begin_shape_rotate(pos)
            return

        # 选中矩形 / 椭圆后，四角控制柄优先于「点选 / 拖动 / 画新图形」
        corner = self._hit_shape_corner(pos)
        if corner:
            self._mode = "resizing_shape"
            self._resize_shape = self._selected
            self._resize_shape_corner = corner
            self._resize_shape_base = QRect(self._selected.rect)
            self._resize_shape_center = shape_rotate_center(self._selected)
            self._resize_shape_angle = shape_angle(self._selected)
            self.setCursor(shape_corner_cursor(corner))
            return

        if self._tool == "select":
            multi_mod = bool(ev.modifiers() & (
                Qt.ControlModifier | Qt.ShiftModifier))
            hit = self._select_shape_at(pos)
            if multi_mod:
                # Ctrl / Shift 点选：切换封闭图形的布尔运算选集，不拖动
                if hit and self._selected is not None:
                    s = self._selected
                    if s in self._multi:
                        self._multi.remove(s)
                    elif (s.kind in CLOSED_TOOLS
                          or getattr(s, "path", None) is not None):
                        self._multi.append(s)
                self._refresh_style_panel()
                self.update()
                return
            self._multi = []
            if hit:
                # 选中标注 → 进入拖动
                self._mode = "dragging_shape"
                self._drag_shape = self._selected
                self._drag_shape_origin = pos
                self._drag_shape_snapshot = self._shape_geometry(self._selected)
                return
            self._selected = None
            self._on_select_changed()
            return

        if self._tool == "text":
            self._begin_text(pos)
            return

        # VA54：多边形逐点绘制
        if self._tool == "polygon":
            self._poly_click(pos)
            return
        # VA54：裁剪工具——点选一个封闭区域作为裁剪依据
        if self._tool == "clip":
            self._select_shape_at(pos)
            if self._selected is not None and self._selected.kind not in CLOSED_TOOLS:
                self._selected = None
                self._on_select_changed()
            return
        # VA54.8：磁性套索——点一下定起点，之后鼠标轨迹自动吸附；
        # 点回起点附近即闭合并识别，点其它位置则补一个吸附点。
        if self._tool == "matte" and self._matte_outline_pending:
            self._mode = "matte_outline"
            import matting
            if self._matte_edge_map is None:
                self._matte_edge_map = matting.build_edge_map(self.base)
            pts = self._matte_outline_pts
            if pts:
                first = pts[0]
                # 点回起点 → 闭合结束（留足阈值，缩放后也好点中）
                if (pos - first).manhattanLength() <= 18:
                    if len(pts) >= 3:
                        pts.append(QPoint(first))
                    self._matte_guide_apply()
                    return
                # 点别处 → 吸附补一个点，方便跳点定位
                last = pts[-1]
                sx, sy = matting.snap_to_edge(
                    self._matte_edge_map, pos.x(), pos.y(), radius=14,
                    prev=(last.x(), last.y()))
                for mx, my in matting.magnetic_segment(
                        self._matte_edge_map, (last.x(), last.y()), (sx, sy)):
                    pts.append(QPoint(mx, my))
            else:
                # 第一下：吸附定起点
                sx, sy = matting.snap_to_edge(
                    self._matte_edge_map, pos.x(), pos.y(), radius=18)
                pts.append(QPoint(sx, sy))
            self._matte_outline_raw = QPoint(pos)
            self._matte_outline_cursor = QPoint(pos)
            self.setCursor(Qt.CrossCursor)
            self.update()
            return

        # VA54.1：抠图工具——确认抠图后是 alpha 修正笔刷；
        # 否则是选区笔刷（加入主体 / 从主体剔除），松手自动更新边缘
        if self._tool == "matte":
            if self._matte_active:
                self._matte_paint(pos)
            else:
                self._mode = "matte_seeding"
                self._matte_paint_seed(pos)
                self.setCursor(Qt.CrossCursor)
            return

        # VA55.0：修复画笔——按下开始涂抹（红色半透明遮罩）
        if self._tool == "heal":
            if getattr(self, "_heal_ai_busy", False) or not require_pro(self):
                return
            self._mode = "heal_painting"
            self._heal_stroke_last = QPoint(pos)
            self._heal_dab(pos)
            self._heal_set_status("")
            self.setCursor(Qt.CrossCursor)
            self.update()
            return

        # 绘图工具：新建标注
        self._draft = Shape(
            kind=self._tool,
            color=QColor(self._color),
            width=self._width,
            line_style=self._line_style,
            pen_arrow_start=self._pen_arrow_start,
            pen_arrow_end=self._pen_arrow_end,
        )
        if self._tool == "pen":
            self._draft.points = [pos]
        elif self._tool in ("arrow", "line"):
            self._draft.start = pos
            self._draft.end = pos
        else:
            # 矩形 / 椭圆 / 马赛克：start/end 充当绘制锚点，
            # 保证从任一角落起笔都能正确拖出形状
            self._draft.start = pos
            self._draft.end = pos
            self._draft.rect = QRect(pos, pos)
        self._mode = "drawing"
        # v36：真正开始绘制才显示“+”，松开鼠标后回到箭头
        self.setCursor(Qt.CrossCursor)
        self.update()

    def mouseMoveEvent(self, ev) -> None:
        if self._ocr_active():
            return
        if self._mode == "panning" and self._pan_origin is not None:
            d = ev.position().toPoint() - self._pan_origin
            self.off_x = self._pan_off[0] + d.x()
            self.off_y = self._pan_off[1] + d.y()
            self._place_ocr_layer()
            self.update()
            return
        pos = self._to_image(ev.position().toPoint())

        # VA54：拖多边形锚点
        if self._mode == "poly_vertex" and self._poly_vertex:
            s, index = self._poly_vertex
            if 0 <= index < len(s.points):
                s.points[index] = QPoint(pos)
                flags = getattr(s, "smooth_flags", []) or []
                if index < len(flags) and flags[index]:
                    for e in (poly_prev_vertex(s, index), index):
                        s.curved_edges[e] = self._poly_smooth_controls(s, e)
            self._repaint()
            return
        # VA54：拖贝塞尔控制柄
        if self._mode == "poly_handle" and self._poly_handle:
            s, edge_index, which = self._poly_handle
            c0, c1 = self._poly_controls(s, edge_index)
            if which == 0:
                c0 = QPointF(pos)
            else:
                c1 = QPointF(pos)
            s.curved_edges[edge_index] = (c0, c1)
            self._repaint()
            return
        # VA54.8：磁性套索——无需按住鼠标，鼠标轨迹自动吸附采点。
        # 有了起点才采点；每移 8px 取一个吸附点并插值补点。
        if self._mode == "matte_outline" and self._matte_outline_pts:
            pts = self._matte_outline_pts
            self._matte_outline_cursor = QPoint(pos)
            raw = self._matte_outline_raw
            if raw is not None and (pos - raw).manhattanLength() < 8:
                return
            self._matte_outline_raw = QPoint(pos)
            import matting
            last = pts[-1]
            sx, sy = matting.snap_to_edge(
                self._matte_edge_map, pos.x(), pos.y(), radius=14,
                prev=(last.x(), last.y()))
            for mx, my in matting.magnetic_segment(
                    self._matte_edge_map, (last.x(), last.y()), (sx, sy)):
                pts.append(QPoint(mx, my))
            self.update()
            return

        # VA55.0：修复画笔——不按时只更新笔刷范围提示圈，按住左键才涂抹
        if self._tool == "heal":
            self._heal_cursor = QPoint(pos)
            if ev.buttons() & Qt.LeftButton and not getattr(self, "_heal_ai_busy", False):
                if self._mode != "heal_painting":
                    self._mode = "heal_painting"
                    self._heal_stroke_last = QPoint(pos)
                    self._heal_dab(pos)
                elif self._heal_stroke_last is not None:
                    self._heal_dab_line(self._heal_stroke_last, pos)
                self._heal_stroke_last = QPoint(pos)
            self.update()
            return

        # VA54.1：抠图笔刷拖动（一阶段画种子，二阶段改 alpha）
        if self._tool == "matte" and (ev.buttons() & Qt.LeftButton):
            self._matte_paint(pos)
            return
        if self._mode == "polydrawing":
            self._poly_cursor = QPoint(pos)
            self.update()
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
            # 角点限制在图像内，对角保持固定；用起始快照重算避免累积误差
            r = QRect(0, 0, self.base.width(), self.base.height())
            pt = QPoint(
                max(r.left(), min(pos.x(), r.right())),
                max(r.top(), min(pos.y(), r.bottom())),
            )
            # 旋转过的形状：把屏幕点逆变换回局部坐标再缩放，中心/角度用
            # 拖动开始时的快照，避免 rect 变化导致旋转中心漂移。
            local = unrotate_point_about(
                pt, self._resize_shape_center, self._resize_shape_angle
            ).toPoint()
            self._resize_shape.rect = shape_resize_rect(
                self._resize_shape_base, self._resize_shape_corner, local
            )
            self._repaint()
            return

        if self._mode == "dragging_shape" and self._drag_shape and self._drag_shape_origin:
            self._restore_shape_geometry(self._drag_shape, self._drag_shape_snapshot)
            delta = pos - self._drag_shape_origin
            self._translate_shape(self._drag_shape, delta)
            self._repaint()
            return

        if self._mode == "reshaping_arrow" and self._reshape_arrow:
            s = self._reshape_arrow
            anchor = s.end if self._reshape_which == "start" else s.start
            if anchor is not None:
                r = QRect(0, 0, self.base.width(), self.base.height())
                pt = QPoint(
                    max(r.left(), min(pos.x(), r.right())),
                    max(r.top(), min(pos.y(), r.bottom())),
                )
                d = pt - anchor
                if d.x() * d.x() + d.y() * d.y() >= (ARROW_MIN_LEN * ARROW_MIN_LEN):
                    if self._reshape_which == "start":
                        s.start = pt
                    else:
                        s.end = pt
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

        # 悬停光标提示（v36：不画图时一律普通箭头，绘制按下时才显示“+”）
        if self._tool == "select":
            corner = self._hit_shape_corner(pos)
            if self._hit_arrow_endpoint(pos):
                self.setCursor(Qt.SizeAllCursor)
            elif self._hit_rotate_handle(pos):
                self.setCursor(rotate_cursor())   # 环形箭头：提示可旋转
            elif corner:
                self.setCursor(shape_corner_cursor(corner))
            elif self._select_shape_at_hint(pos):
                self.setCursor(Qt.SizeAllCursor)
            else:
                self.setCursor(Qt.ArrowCursor)
        elif self._tool == "text":
            self.setCursor(Qt.IBeamCursor)
        else:
            self.setCursor(Qt.ArrowCursor)

    def _select_shape_at_hint(self, pos: QPoint) -> bool:
        for s in reversed(self.shapes):
            bb = self._bbox(s)
            if bb is None:
                continue
            local = (
                shape_unrotate_point(s, pos).toPoint()
                if s.kind in ROTATABLE_KINDS else pos
            )
            tol = max(6, int(self._width / self.view_scale) + 6)
            if s.kind in ("rect", "ellipse", "mosaic", "text"):
                if bb.adjusted(-tol, -tol, tol, tol).contains(local):
                    return True
            elif s.kind in ("arrow", "line"):
                if self._near_seg(pos, s.start, s.end, tol):
                    return True
            elif s.kind == "pen":
                if self._near_any_seg(pos, s.points, tol):
                    return True
            elif s.kind == "polygon":
                segs = self._poly_segments(s)
                if any(self._near_seg(pos, a, b, tol) for a, b in segs):
                    return True
        return False

    def mouseReleaseEvent(self, ev) -> None:
        if self._ocr_active():
            return
        if self._mode == "panning" and ev.button() == Qt.MiddleButton:
            self._mode = "idle"
            self._pan_origin = None
            self._set_tool(self._tool)
            ev.accept()
            return
        # VA54：锚点 / 控制柄拖动收尾
        if self._mode in ("poly_vertex", "poly_handle"):
            self._mode = "idle"
            self._poly_vertex = None
            self._poly_handle = None
            self._place_style_panel()
            self.update()
            return

        # VA55.0：修复画笔松手结束当前一笔
        if self._mode == "heal_painting":
            self._mode = "idle"
            self._heal_stroke_last = None
            self.update()
            return

        # VA54.1：选区笔刷收尾——松手自动重算边缘（GrabCut 种子迭代）
        if self._mode == "matte_seeding":
            self._mode = "idle"
            self.setCursor(Qt.ArrowCursor)
            if self._matte_dirty:
                self._matte_update()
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
                self._op_stack.append("shape")
                self._selected = d
            self._draft = None
            self._mode = "idle"
            # v36：绘制结束回到箭头光标（工具保持粘滞，悬停也是箭头）
            self.setCursor(Qt.ArrowCursor)
            # v31 粘滞工具：画完保持当前工具，可连续画同类型标注；
            # 再次点该工具 / 点别的工具 / 右键才切回「选择」态。
            if self._selected is not None:
                self._on_select_changed()
            # VA54 修复：从裁剪面板引导画出的封闭区域，画完自动回到裁剪
            # 工具，否则「应用裁剪」按钮会随工具留在矩形态而消失。
            if self._clip_pending and keep and d.kind in CLOSED_TOOLS:
                self._clip_pending = False
                self._set_tool("clip")
                self.toolbar._on_tool("clip")
            self.update()
            return

        if self._mode == "dragging_shape":
            self._mode = "idle"
            self._drag_shape = None
            self._drag_shape_origin = None
            self._drag_shape_snapshot = None
            self._place_style_panel()
            self.update()
            return

        if self._mode == "reshaping_arrow":
            self._mode = "idle"
            self._reshape_arrow = None
            self._reshape_which = ""
            self._place_style_panel()
            self.update()
            return

        if self._mode == "rotating_shape":
            self._mode = "idle"
            self._rotating_shape = None
            self._place_style_panel()
            self.update()
            return

        if self._mode == "resizing_shape":
            self._mode = "idle"
            self._resize_shape = None
            self._resize_shape_corner = ""
            self._resize_shape_base = None
            self._resize_shape_center = QPointF()
            self._resize_shape_angle = 0.0
            self._place_style_panel()
            self.update()
            return

    def _begin_arrow_reshape(self, hit) -> None:
        s, which = hit
        if s is not self._selected:
            self._selected = s
            self._on_select_changed()
        self._mode = "reshaping_arrow"
        self._reshape_arrow = s
        self._reshape_which = which

    # ------------------------------------------------------------ 重绘节流
    def _repaint(self) -> None:
        if self.base.isNull():
            self.update()
            return
        r = self.rect()
        self._dirty = r if self._dirty is None else self._dirty.united(r)
        now = time.monotonic()
        elapsed = (now - self._last_repaint) * 1000.0
        if elapsed >= REPAINT_INTERVAL_MS:
            self._last_repaint = now
            self.update(self._dirty)
            self._dirty = None
        elif not self._pending_repaint:
            self._pending_repaint = True
            wait = max(1, int(REPAINT_INTERVAL_MS - elapsed))
            QTimer.singleShot(wait, self._flush_repaint)

    def _flush_repaint(self) -> None:
        self._pending_repaint = False
        self._last_repaint = time.monotonic()
        if self._dirty is not None:
            self.update(self._dirty)
            self._dirty = None

    # ------------------------------------------------------------ 绘制
    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.fillRect(self.rect(), QColor(CANVAS_BG))

        if self.base.isNull():
            return

        # 图片外框：先画投影，再画底图（顺序反了投影会盖住图）
        ir = QRect(
            int(round(self.off_x)),
            int(round(self.off_y)),
            int(round(self.base.width() * self.view_scale)),
            int(round(self.base.height() * self.view_scale)),
        )
        p.save()
        p.setPen(Qt.NoPen)
        for grow, alpha in ((20, 8), (12, 12), (6, 18)):
            p.setBrush(QColor(60, 45, 30, alpha))
            p.drawRoundedRect(ir.adjusted(-grow, -grow + 10, grow, grow + 12), 12, 12)
        p.restore()

        # VA54：透明区域棋盘格（裁剪 / 抠图后能看到透明部分）
        if not hasattr(self, "_checker_tile"):
            tile = QPixmap(20, 20)
            tile.fill(QColor("#f6f3ee"))
            tp = QPainter(tile)
            tp.fillRect(QRect(0, 0, 10, 10), QColor("#dedad2"))
            tp.fillRect(QRect(10, 10, 10, 10), QColor("#dedad2"))
            tp.end()
            self._checker_tile = tile
        p.save()
        p.setPen(Qt.NoPen)
        p.drawTiledPixmap(ir, self._checker_tile)
        p.restore()

        # 截图底图（缩放、letterbox）
        p.save()
        p.translate(self.off_x, self.off_y)
        p.scale(self.view_scale, self.view_scale)
        p.drawImage(QRectF(0, 0, self.base.width(), self.base.height()), self.base)
        for s in self.shapes:
            draw_shape(p, s, self.base, 1.0)
        if self._draft:
            draw_shape(p, self._draft, self.base, 1.0)
        p.restore()

        pen = QPen(QColor("#e6e0d6"))
        pen.setWidth(1)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRect(ir)

        # 布尔运算多选：其余封闭图形用橙色虚线框标识（黄色仍是当前选中）
        if len(getattr(self, "_multi", ())) > 1:
            p.save()
            ml = QPen(QColor(249, 115, 22, 230))
            ml.setStyle(Qt.DashLine)
            ml.setWidth(2)
            p.setPen(ml)
            p.setBrush(Qt.NoBrush)
            for ms in self._multi:
                if ms is self._selected:
                    continue
                mbb = self._bbox(ms)
                if mbb is None:
                    continue
                hb = QRect(
                    int(round(self.off_x + mbb.x() * self.view_scale)),
                    int(round(self.off_y + mbb.y() * self.view_scale)),
                    int(round(mbb.width() * self.view_scale)),
                    int(round(mbb.height() * self.view_scale)),
                )
                p.drawRect(hb.adjusted(-3, -3, 3, 3))
            p.restore()

        # 选中标注高亮 + 箭头端点控制柄
        if self._selected:
            bb = (
                shape_rotated_bbox(self._selected)
                if self._selected.kind in ROTATABLE_KINDS
                else self._bbox(self._selected)
            )
            if bb is not None:
                hb = QRect(
                    int(round(self.off_x + bb.x() * self.view_scale)),
                    int(round(self.off_y + bb.y() * self.view_scale)),
                    int(round(bb.width() * self.view_scale)),
                    int(round(bb.height() * self.view_scale)),
                )
                hl = QPen(QColor(255, 255, 0, 220))
                hl.setStyle(Qt.DashLine)
                hl.setWidth(1)
                p.setPen(hl)
                p.setBrush(Qt.NoBrush)
                p.drawRect(hb.adjusted(-3, -3, 3, 3))
            if self._selected.kind in ("arrow", "line"):
                s = self._selected
                r = ARROW_HANDLE_R
                for pt in (s.start, s.end):
                    if pt is None:
                        continue
                    sp = self._to_screen(pt)
                    p.setPen(QPen(QColor(255, 255, 255), 2))
                    p.setBrush(QBrush(QColor(10, 132, 255)))
                    p.drawEllipse(QRectF(sp.x() - r, sp.y() - r, 2 * r, 2 * r))

            # 选中矩形 / 椭圆的四角控制柄（屏幕像素固定大小，不随放缩变粗）
            paint_shape_corner_handles(p, self._shape_corner_points())
            # VA54：多边形锚点（橙色方块）与贝塞尔控制柄（蓝色圆点）
            if self._selected.kind == "polygon":
                s = self._selected
                r = 5
                p.setPen(QPen(QColor("#f97316"), 2))
                p.setBrush(QBrush(QColor("#ffffff")))
                for pt in s.points:
                    sp = self._to_screen(pt)
                    p.drawRect(QRectF(sp.x() - r, sp.y() - r, 2 * r, 2 * r))
                cp = QPen(QColor(10, 132, 255), 1)
                cp.setStyle(Qt.DashLine)
                p.setPen(cp)
                p.setBrush(Qt.NoBrush)
                for i in sorted((getattr(s, "curved_edges", {}) or {}).keys()):
                    c0, c1 = self._poly_controls(s, i)
                    a = self._to_screen(s.points[i])
                    b = self._to_screen(s.points[poly_next_vertex(s, i)])
                    s0 = self._to_screen(c0.toPoint())
                    s1 = self._to_screen(c1.toPoint())
                    p.drawLine(a, s0)
                    p.drawLine(b, s1)
                    p.setPen(QPen(QColor(10, 132, 255), 2))
                    p.setBrush(QBrush(QColor(10, 132, 255)))
                    for h in (s0, s1):
                        p.drawEllipse(QRectF(h.x() - 5, h.y() - 5, 10, 10))
                    p.setPen(cp)
                    p.setBrush(Qt.NoBrush)
            # 旋转柄：矩形 / 椭圆 / 文字通用，画布放缩后仍是固定屏幕大小
            paint_shape_rotate_handle(
                p, self._selected, self._rotate_handle_dist(),
                map_point=self._to_screen,
            )

        # VA54：多边形逐点绘制时的预览线
        if self._mode == "polydrawing" and self._draft and self._draft.points:
            p.save()
            pen = QPen(QColor("#f97316"), 2)
            pen.setStyle(Qt.DashLine)
            p.setPen(pen)
            pts = self._draft.points
            for a, b in zip(pts, pts[1:]):
                p.drawLine(self._to_screen(a), self._to_screen(b))
            cur = getattr(self, "_poly_cursor", None)
            if cur is not None:
                p.drawLine(self._to_screen(pts[-1]), self._to_screen(cur))
            p.restore()

        # VA54.8：磁性套索——画吸附后的轮廓、锚点与吸附范围提示圈
        if self._mode == "matte_outline" and len(self._matte_outline_pts) >= 2:
            p.save()
            guide = QPen(QColor("#0d9488"), 2)
            guide.setStyle(Qt.DashLine)
            p.setPen(guide)
            p.setBrush(Qt.NoBrush)
            pts = self._matte_outline_pts
            for qa, qb in zip(pts, pts[1:]):
                p.drawLine(self._to_screen(qa), self._to_screen(qb))
            # 吸附锚点（像 PS 磁性套索那样显示节点）
            p.setPen(QPen(QColor("#ffffff"), 1))
            p.setBrush(QBrush(QColor("#0d9488")))
            step = max(1, len(pts) // 40)
            for q in pts[::step]:
                s = self._to_screen(q)
                p.drawEllipse(QRectF(s.x() - 2, s.y() - 2, 4, 4))
            # 起点画个小圆圈，提示「绕回起点闭合」
            s0 = self._to_screen(pts[0])
            p.setPen(QPen(QColor("#0d9488"), 2))
            p.setBrush(QBrush(QColor("#ffffff")))
            p.drawEllipse(QRectF(s0.x() - 4, s0.y() - 4, 8, 8))
            # 鼠标处的吸附搜索范围
            cur = getattr(self, "_matte_outline_cursor", None)
            if cur is not None:
                sc = self._to_screen(cur)
                rr = 14 * self.view_scale
                p.setPen(QPen(QColor("#0d9488"), 1, Qt.DotLine))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(QRectF(sc.x() - rr, sc.y() - rr, 2 * rr, 2 * rr))
            p.restore()

        # VA54.1：抠图选区遮罩层（选区外压暗 + 边缘高亮 + 种子标记）
        if self._tool == "matte" and self._matte_overlay is not None:
            p.save()
            p.setRenderHint(QPainter.SmoothPixmapTransform, False)
            p.drawImage(
                QRectF(self.off_x, self.off_y,
                       self.base.width() * self.view_scale,
                       self.base.height() * self.view_scale),
                self._matte_overlay)
            p.restore()

        # VA55.0：修复画笔——红色半透明涂抹遮罩 + 笔刷范围提示圈
        if self._tool == "heal":
            if self._heal_overlay is not None:
                p.save()
                p.setRenderHint(QPainter.SmoothPixmapTransform, False)
                p.drawImage(
                    QRectF(self.off_x, self.off_y,
                           self.base.width() * self.view_scale,
                           self.base.height() * self.view_scale),
                    self._heal_overlay)
                p.restore()
            cur = getattr(self, "_heal_cursor", None)
            if cur is not None:
                sc = self._to_screen(cur)
                rr = max(2.0, (self._heal_size / 2.0) * self.view_scale)
                p.save()
                p.setBrush(Qt.NoBrush)
                p.setPen(QPen(QColor(255, 255, 255, 230), 2))
                p.drawEllipse(QRectF(sc.x() - rr, sc.y() - rr, 2 * rr, 2 * rr))
                p.setPen(QPen(QColor(249, 115, 22, 230), 1))
                p.drawEllipse(QRectF(sc.x() - rr - 1, sc.y() - rr - 1,
                                     2 * rr + 2, 2 * rr + 2))
                p.restore()

    def resizeEvent(self, ev) -> None:  # noqa: N802
        self._fit()
        self._place_toolbar()
        self._place_style_panel()
        self._place_ocr_panel()
        self._place_ocr_layer()   # 窗口缩放后，取字行块要跟着重新盖回原文位置
        super().resizeEvent(ev)

    def _place_toolbar(self) -> None:
        """底部 Dock：水平居中、离底边 16px（设计稿 .dock）。"""
        self.toolbar.adjustSize()
        tb = self.toolbar.sizeHint()
        x = max(8, (self.width() - tb.width()) // 2)
        y = max(8, self.height() - tb.height() - 16)
        self.toolbar.setGeometry(x, y, tb.width(), tb.height())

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

    # ------------------------------------------------------------ 整图变换
    @staticmethod
    def _map_point(pt: QPoint, mode: str, w: int, h: int) -> QPoint:
        """物理像素坐标 → 变换后坐标（w/h 为变换前的图尺寸）。"""
        x, y = pt.x(), pt.y()
        # 点/端点按像素中心换算（减 1），与 QImage 的旋转结果严格对齐；
        # 矩形另用 _map_rect 的边界换算，两者差 1px 是正常的。
        if mode == "cw":
            return QPoint(h - 1 - y, x)
        if mode == "ccw":
            return QPoint(y, w - 1 - x)
        if mode == "flip_h":
            return QPoint(w - 1 - x, y)
        return QPoint(x, h - 1 - y)                        # flip_v

    @staticmethod
    def _map_point_f(pt: QPointF, mode: str, w: int, h: int) -> QPointF:
        """浮点版坐标映射：文字包围盒中心用它换算，避免基线起点取整偏差。"""
        x, y = pt.x(), pt.y()
        if mode == "cw":
            return QPointF(h - 1 - y, x)
        if mode == "ccw":
            return QPointF(y, w - 1 - x)
        if mode == "flip_h":
            return QPointF(w - 1 - x, y)
        return QPointF(x, h - 1 - y)                    # flip_v

    @classmethod
    def _map_rect(cls, r: QRect, mode: str, w: int, h: int) -> QRect:
        """矩形随整图变换；旋转 90° 时宽高互换。"""
        x, y, rw, rh = r.x(), r.y(), r.width(), r.height()
        if mode == "cw":
            return QRect(int(round(h - y - rh)), int(round(x)), int(round(rh)), int(round(rw)))
        if mode == "ccw":
            return QRect(int(round(y)), int(round(w - x - rw)), int(round(rh)), int(round(rw)))
        if mode == "flip_h":
            return QRect(int(round(w - x - rw)), int(round(y)), int(round(rw)), int(round(rh)))
        return QRect(int(round(x)), int(round(h - y - rh)), int(round(rw)), int(round(rh)))

    def transform_image(self, mode: str) -> None:
        """整图变换：底图 + 全部标注坐标一起变，导出仍是全分辨率。

        mode: cw 顺时针 90° / ccw 逆时针 90° / flip_h 左右镜像 / flip_v 上下镜像。
        变换进撤销栈，Ctrl+Z 可恢复。文字标注跟着底图一起旋转（不再保持水平），
        矩形 / 椭圆自身的角度保持不变——它们的几何已由外接矩形映射完成旋转。
        """
        if self.base.isNull() or mode not in ("cw", "ccw", "flip_h", "flip_v"):
            return
        if not require_pro(self):
            return
        if self._ocr_active():
            self._hide_ocr_panel()
        self._commit_text()
        self._draft = None
        self._mode = "idle"
        self._selected = None
        self.style_panel.hide()
        self._heal_clear_mask(reset_status=False)

        w, h = self.base.width(), self.base.height()
        self._transform_snapshots.append(
            (self.base.copy(), [self._clone(s) for s in self.shapes])
        )
        self._op_stack.append("transform")

        if mode == "cw":
            tf = QTransform().rotate(90)
        elif mode == "ccw":
            tf = QTransform().rotate(-90)
        elif mode == "flip_h":
            tf = QTransform(-1, 0, 0, 1, w, 0)
        else:
            tf = QTransform(1, 0, 0, -1, 0, h)
        self.base = self.base.transformed(tf)

        # 布尔结果自带 path：用与 _map_point_f 完全一致的仿射变换映射，
        # 保证与底图/其它标注严格对齐（含 1px 的像素中心偏移）。
        if mode == "cw":
            ptf = QTransform(0, 1, -1, 0, h - 1, 0)
        elif mode == "ccw":
            ptf = QTransform(0, -1, 1, 0, 0, w - 1)
        elif mode == "flip_h":
            ptf = QTransform(-1, 0, 0, 1, w - 1, 0)
        else:
            ptf = QTransform(1, 0, 0, -1, 0, h - 1)

        for s in self.shapes:
            sp = getattr(s, "path", None)
            if sp is not None and not sp.isEmpty():
                s.path = ptf.map(sp)
            if s.rect is not None and s.kind in ("rect", "ellipse", "mosaic"):
                s.rect = self._map_rect(s.rect, mode, w, h)
            if s.start is not None:
                s.start = self._map_point(s.start, mode, w, h)
            if s.end is not None:
                s.end = self._map_point(s.end, mode, w, h)
            if s.points:
                s.points = [self._map_point(p, mode, w, h) for p in s.points]
            if s.pos is not None:
                if s.kind == "text":
                    # 文字：按「包围盒中心」映射，字形再跟着底图转 90°。
                    # 只搬基线起点会让旋转后的文字偏离原位置；以中心为基准
                    # 旋转不改变中心，所以映射中心 + 保持相对偏移最稳。
                    box = shape_text_box(s)
                    c = QRectF(box).center()
                    offset = QPointF(s.pos) - c
                    s.pos = (self._map_point_f(c, mode, w, h) + offset).toPoint()
                    old = shape_angle(s)
                    if mode == "cw":
                        s.angle = normalize_angle(old + 90)
                    elif mode == "ccw":
                        s.angle = normalize_angle(old - 90)
                    else:
                        # 镜像：字形不做反字（仍可读），只把方向按镜像取负
                        s.angle = normalize_angle(-old)
                else:
                    s.pos = self._map_point(s.pos, mode, w, h)
            # 马赛克缓存取自旧图，变换后必须丢弃重算
            if hasattr(s, "_mosaic_cache"):
                delattr(s, "_mosaic_cache")

        self._fit()
        self._place_toolbar()
        self.update()

    # ------------------------------------------------------------ VA54 裁剪 / 抠图
    def _push_image_snapshot(self) -> None:
        """整图变换（裁剪 / 抠图）进撤销栈，Ctrl+Z 可恢复。"""
        self._commit_text()
        self._draft = None
        self._mode = "idle"
        self._selected = None
        self.style_panel.hide()
        self._transform_snapshots.append(
            (self.base.copy(), [self._clone(s) for s in self.shapes])
        )
        self._op_stack.append("transform")

    def apply_clip(self) -> bool:
        """形状裁剪：对选中的封闭区域生成 alpha 遮罩，走授权闸门。"""
        if not require_pro(self):
            return False
        s = self._selected
        if s is None or s.kind not in CLOSED_TOOLS:
            return False
        import matting
        path = QPainterPath()
        if s.kind == "rect" and s.rect:
            path.addRect(QRectF(s.rect))
        elif s.kind == "ellipse" and s.rect:
            path.addEllipse(QRectF(s.rect))
        elif s.kind == "polygon":
            path = polygon_path(s)
        else:
            return False
        if path.isEmpty():
            return False
        mask = QImage(self.base.size(), QImage.Format_Grayscale8)
        mask.fill(0)
        mp = QPainter(mask)
        mp.setRenderHint(QPainter.Antialiasing, True)
        mp.setPen(Qt.NoPen)
        mp.setBrush(QBrush(Qt.white))
        mp.drawPath(path)
        mp.end()
        h = mask.height()
        stride = mask.bytesPerLine()
        arr = np.frombuffer(mask.bits(), dtype=np.uint8).reshape(h, stride)[:, :self.base.width()]
        # 裁剪区域只是辅助图形：烘焙进 alpha 后必须移除，否则 draw_shape
        # 会把它（含填充色）重新画到 compose() 上，透明区被盖住，看起来
        # 就像「裁剪没生效」。
        self._push_image_snapshot()
        if s in self.shapes:
            self.shapes.remove(s)
        self.base = matting.apply_alpha_mask(
            self.base, np.ascontiguousarray(arr),
            self._clip_feather, self._clip_keep)
        self._fit()
        self.update()
        return True

    def undo_clip(self) -> bool:
        """撤销上一次裁剪 / 抠图（只在栈顶是整图变换时生效）。"""
        if not self._op_stack or self._op_stack[-1] != "transform":
            return False
        self.undo()
        return True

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

    # -------------------------------------------------------------- 合成
    def compose(self) -> QImage:
        """把底图 + 标注渲染成最终图像（物理像素，与原图同分辨率）。"""
        if self.base.isNull():
            return QImage()
        out = QImage(self.base.size(), QImage.Format_ARGB32_Premultiplied)
        out.fill(Qt.transparent)
        p = QPainter(out)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.drawImage(0, 0, self.base)
        for s in self.shapes:
            draw_shape(p, s, self.base, 1.0)
        if self._draft:
            draw_shape(p, self._draft, self.base, 1.0)
        p.end()
        return out


# ---------------------------------------------------------------------------
# 窗口化编辑器主窗口
# ---------------------------------------------------------------------------
class _TopBar(QWidget):
    """编辑器顶部工具行：按住空白处可拖动整个无边框窗口。"""

    def __init__(self, parent: QWidget, window: QWidget) -> None:
        super().__init__(parent)
        self._window = window
        self._from: QPoint | None = None
        self.setMouseTracking(True)

    def paintEvent(self, ev) -> None:  # noqa: N802
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(CANVAS_BG))
        p.end()

    def mousePressEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.LeftButton:
            self._from = ev.globalPosition().toPoint()

    def mouseMoveEvent(self, ev) -> None:  # noqa: N802
        if self._from is not None and (ev.buttons() & Qt.LeftButton):
            pos = ev.globalPosition().toPoint()
            self._window.move(self._window.pos() + (pos - self._from))
            self._from = pos

    def mouseReleaseEvent(self, ev) -> None:  # noqa: N802
        self._from = None

    def mouseDoubleClickEvent(self, ev) -> None:  # noqa: N802
        if ev.button() == Qt.LeftButton:
            if self._window.isMaximized():
                self._window.showNormal()
            else:
                self._window.showMaximized()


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


class EditorWindow(QMainWindow):
    """无标题栏的标注编辑器：顶部工具行 + 画布 + 底部 Dock + 右侧样式浮层。"""

    open_requested = Signal()          # VA55.0：打开本机图片（App 负责弹窗与载入）
    copy_requested = Signal(QImage)
    save_requested = Signal(QImage)
    ocr_requested = Signal(QImage)
    pin_requested = Signal(QImage)
    closed = Signal()

    def __init__(self, image: QImage, shapes: list[Shape], save_dir, parent=None) -> None:
        super().__init__(parent)
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setWindowTitle(t("{app} - 截图编辑", app=app_name()))
        self._save_dir = save_dir
        self._actions: dict[str, QAction] = {}
        self._menus: dict[str, QMenu] = {}
        # v45：顶部 12 个按钮 + 窗口控制需要约 800px，最小宽度随之提高，
        # 避免窗口拖窄后顶部命令被裁掉。
        self.setMinimumSize(880, 480)

        central = QWidget(self)
        central.setObjectName("edRoot")
        central.setStyleSheet(
            f"QWidget#edRoot {{ background:{CANVAS_BG}; }}"
            f"QMenu {{ background:#fcfbf9; border:1px solid {LINE}; border-radius:12px;"
            f" padding:6px; {FONT_QSS} }}"
            f"QMenu::item {{ padding:7px 26px 7px 12px; border-radius:8px;"
            f" color:{INK}; font-size:12.5px; }}"
            f"QMenu::item:selected {{ background:{SOFT}; color:{INK}; }}"
            f"QMenu::item:disabled {{ color:{INK3}; }}"
            f"QMenu::separator {{ height:1px; background:{LINE}; margin:5px 8px; }}"
            f"QMenu::section {{ padding:8px 12px 3px 12px; color:{INK3};"
            f" font-size:10.5px; font-weight:700; }}"
        )
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.topbar = _TopBar(central, self)
        self.topbar.setFixedHeight(54)
        outer.addWidget(self.topbar)
        self._build_topbar()

        self.canvas = Canvas(image, shapes, self)
        outer.addWidget(self.canvas, 1)

        # 画布信号向外转发到窗口级信号（App 统一处理复制 / 保存 / 取字 / 关闭）
        self.canvas.copy_requested.connect(self.copy_requested.emit)
        self.canvas.save_requested.connect(self.save_requested.emit)
        self.canvas.ocr_requested.connect(self.ocr_requested.emit)
        self.canvas.pin_requested.connect(self.pin_requested.emit)
        self.canvas.close_requested.connect(self.closed.emit)

        self._build_menu()
        self._build_hamburger()   # 仅作兼容占位，界面上不再有 ☰

        self._grip = QSizeGrip(self.canvas)
        self._grip.setFixedSize(14, 14)
        self._grip.setStyleSheet("background:transparent;")

        self.resize(1140, 760)
        self.canvas.toolbar.set_phase("dock")
        self.canvas.toolbar.show()
        self.canvas.toolbar.raise_()
        LANG.changed.connect(self.retranslate_ui)
        self._round_corners()

    # ------------------------------------------------------------ 外观
    def _round_corners(self) -> None:
        """Win11：请 DWM 给无边框窗口加圆角（失败就算了，不影响功能）。"""
        try:
            import ctypes

            hwnd = int(self.winId())
            value = ctypes.c_int(2)          # DWMWCP_ROUND
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(value), ctypes.sizeof(value)
            )
        except Exception:  # noqa: BLE001
            pass

    def _build_topbar(self) -> None:
        """v40：顶部按钮与底部 Dock 同款（纯图标），居中放在正上方。

        「保存」与「另存为」行为完全相同（都弹同一个保存对话框），
        因此去掉重复的「另存为」，只保留「保存」并放到「复制」旁边。
        右上角是最小化 / 最大化 / 关闭三个标准窗口控制。
        """
        bar = self.topbar
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(14, 6, 14, 6)
        lay.setSpacing(3)

        # 左侧留一段与窗口控制等宽的空白，让图标组相对整个窗口真正居中
        lay.addSpacing(118)
        lay.addStretch(1)

        # v42：顶部动作按钮装进与底部 Dock 同款的圆角容器（复用其 QSS），
        # 使上下两排按钮的「大小 / 边框 / 底色」完全一致。
        top_dock = QWidget(bar)
        top_dock.setObjectName("dock")
        top_dock.setAttribute(Qt.WA_StyledBackground, True)
        top_dock.setStyleSheet(Toolbar._qss())
        top_dock.setFixedHeight(52)          # 与底部 Dock 完全同高（38 按钮 + 上下各 7 留白）
        self._top_dock = top_dock
        dock_lay = QHBoxLayout(top_dock)
        dock_lay.setContentsMargins(9, 7, 9, 7)
        dock_lay.setSpacing(3)

        def icon_btn(icon_name: str, tip: str, slot, objname: str,
                     primary: bool = False, pro: bool = False) -> QPushButton:
            """与 Dock 完全一致的 38×38 纯图标按钮。

            primary=True 时套用 Dock「复制」主按钮的黑色底 + 白图标，
            但依旧不带文字（用户要求：复制黑底、不要文字）。
            pro=True 时套用高级功能金色底 + 深墨图标（v44）。
            """
            b = QPushButton(top_dock)
            b.setObjectName(objname)
            b.setProperty("pro", pro)
            b.setCursor(Qt.PointingHandCursor)
            b.setFocusPolicy(Qt.NoFocus)
            b.setToolTip(tip)
            b.setIcon(toolbar_icon(icon_name, "#ffffff" if primary
                                   else ("#1c1c1e" if pro else None)))
            b.setIconSize(QSize(19, 19))
            b.setFixedSize(38, 38)
            if primary:
                b.setStyleSheet(
                    "QPushButton{background:#1c1c1e;border:none;border-radius:13px;}"
                    "QPushButton:hover{background:#34302c;}"
                )
            elif pro:
                b.setStyleSheet(
                    "QPushButton{background:#e8a33d;border:none;border-radius:13px;}"
                    "QPushButton:hover{background:#d99426;}"
                )
            # v42：非主按钮不写死样式，交给 Dock 容器的 QSS 统一管理，
            # 与底部 Dock 的普通按钮（透明底 + 悬停浅底 + 13px 圆角）完全一致。
            b.clicked.connect(slot)
            return b

        # v45：原来收在下拉菜单里的「图像变换」「缩放」全部平铺成独立按钮，
        # 与复制 / 保存同款（38×38 纯图标、同样的圆角与悬停）。分三组，
        # 组间加一条与 Dock 一致的细分隔线：
        #   复制 / 保存 / 钉在桌面 / 取字
        #   ｜ 顺旋 / 逆旋 / 左右镜像 / 上下镜像
        #   ｜ 放大 / 缩小 / 实际大小 1:1 / 适应窗口
        self._top_buttons: dict[str, QPushButton] = {}
        # 提示语随语言切换重建：key -> (文案 key, 快捷键, 是否高级功能)
        self._top_tip_keys: dict[str, tuple[str, str, bool]] = {}

        def add_sep() -> None:
            sep = QLabel("")
            sep.setFixedSize(1, 24)
            sep.setStyleSheet("QLabel { background:#e9e4dc; }")
            holder = QWidget(top_dock)
            hl = QHBoxLayout(holder)
            hl.setContentsMargins(4, 0, 4, 0)
            hl.setSpacing(0)
            hl.addWidget(sep)
            dock_lay.addWidget(holder)

        def add(key: str, icon_name: str, label_key: str, shortcut: str,
                slot, pro: bool = False, primary: bool = False) -> QPushButton:
            self._top_tip_keys[key] = (label_key, shortcut, pro)
            b = icon_btn(icon_name, self._top_tip(key), slot, f"top_{key}",
                         primary=primary, pro=pro)
            dock_lay.addWidget(b)
            self._top_buttons[key] = b
            return b

        # ① 基础动作（VA55.0：最左先「打开图片」，方便直接打开本机图片抠图 / 去水印）
        add("open", "打开", "打开图片", "Ctrl+O",
            lambda _=False: self.open_requested.emit())
        add("copy", "复制", "复制", "Ctrl+Enter",
            lambda _=False: self.copy_requested.emit(self.canvas.compose()),
            primary=True)
        add("save", "保存", "保存", "Ctrl+S",
            lambda _=False: self.save_requested.emit(self.canvas.compose()))
        # v44：钉在桌面 / 取字是高级功能，金色底 + PRO 标识
        add("pin", "钉在桌面", "钉在桌面", "",
            lambda _=False: self.pin_requested.emit(self.canvas.compose()), pro=True)
        add("ocr", "取字", "取字", "",
            lambda _=False: self.ocr_requested.emit(self.canvas.base.copy()), pro=True)

        # ② 图像变换（整图，可撤销）
        add_sep()
        add("cw", "顺旋", "顺时针旋转 90°", "Ctrl+R",
            lambda _=False: self.canvas.transform_image("cw"))
        add("ccw", "逆旋", "逆时针旋转 90°", "Ctrl+Shift+R",
            lambda _=False: self.canvas.transform_image("ccw"))
        # v44：镜像属于高级功能
        add("flip_h", "左右", "左右镜像", "Ctrl+H",
            lambda _=False: self.canvas.transform_image("flip_h"), pro=True)
        add("flip_v", "上下", "上下镜像", "Ctrl+Shift+H",
            lambda _=False: self.canvas.transform_image("flip_v"), pro=True)

        # ③ 视图放缩（只改显示比例，导出仍是全分辨率原图）
        add_sep()
        add("zoom_in", "放大", "放大", "Ctrl+=",
            lambda _=False: self.canvas.zoom_in())
        add("zoom_out", "缩小", "缩小", "Ctrl+-",
            lambda _=False: self.canvas.zoom_out())
        add("zoom_actual", "实际大小", "实际大小 1:1", "Ctrl+1",
            lambda _=False: self.canvas.zoom_actual())
        add("zoom_fit", "适应窗口", "适应窗口", "Ctrl+0",
            lambda _=False: self.canvas.zoom_fit())

        # 容器加入顶部栏居中，窗口控制三键仍挂在外层、靠右上角
        # v45：12 个 38×38 固定按钮，锁住容器尺寸——否则窄窗口下布局会把
        # 按钮挤压/裁切，导致最后几个命令点不到。
        top_dock.setFixedSize(dock_lay.sizeHint())
        lay.addWidget(top_dock)
        lay.addStretch(1)

        # v39：标准窗口控制——最小化 / 最大化(还原) / 关闭
        self.btn_min = PillButton("—", None, "plain", bar, height=30)
        self.btn_min.setObjectName("winMin")
        self.btn_min.setFixedWidth(34)
        self.btn_min.setToolTip(t("最小化"))
        self.btn_min.clicked.connect(lambda _=False: self.showMinimized())
        lay.addWidget(self.btn_min)

        self.btn_max = PillButton("□", None, "plain", bar, height=30)
        self.btn_max.setObjectName("winMax")
        self.btn_max.setFixedWidth(34)
        self.btn_max.setToolTip(t("最大化"))
        self.btn_max.clicked.connect(lambda _=False: self._toggle_maximized())
        lay.addWidget(self.btn_max)

        # 兼容旧代码：btn_menu 仍指向一个隐藏按钮，☰ 不再出现在界面上
        self.btn_menu = QPushButton(bar)
        self.btn_menu.setVisible(False)

        # v40：关闭按钮只留一个 X——此前文字 "✕" + close 图标（也是 X）叠出两个。
        self.btn_close = PillButton("✕", None, "plain", bar, height=30)
        self.btn_close.setObjectName("winClose")
        self.btn_close.setFixedWidth(38)
        self.btn_close.setToolTip(t("关闭"))
        self.btn_close.clicked.connect(lambda _=False: self.closed.emit())
        lay.addWidget(self.btn_close)

        # btn_save 兼容引用（现在就是顶部「保存」图标按钮）
        self.btn_save = self._top_buttons["save"]

    def resizeEvent(self, ev) -> None:  # noqa: N802
        super().resizeEvent(ev)
        grip = getattr(self, "_grip", None)
        if grip is not None:
            grip.move(self.canvas.width() - 16, self.canvas.height() - 16)
            grip.raise_()

    def _top_tip(self, key: str) -> str:
        """顶部图标按钮的悬浮提示（v45：文案 + 快捷键 + PRO 标记）。"""
        label_key, shortcut, pro = self._top_tip_keys.get(key, ("", "", False))
        text = t(label_key) if label_key else ""
        if shortcut:
            text += f" ({shortcut})"
        if pro:
            text += "  · PRO 高级功能"
        return text

    def _toggle_maximized(self) -> None:
        """最大化 / 还原切换，按钮图标与提示同步。"""
        if self.isMaximized():
            self.showNormal()
        else:
            self.showMaximized()
        mx = self.isMaximized()
        self.btn_max.setText("❐" if mx else "□")
        self.btn_max.setToolTip(t("还原") if mx else t("最大化"))

    # 菜单文案的简体中文 key，retranslate_ui 与构造共用
    _FILE_TEXTS = ("打开图片…\tCtrl+O", "复制到剪贴板\tCtrl+Enter",
                   "另存为…\tCtrl+S", "钉在桌面", "关闭编辑器\tEsc")
    _EDIT_TEXTS = ("撤销\tCtrl+Z", "OCR 取字", "样式面板")
    _TRANSFORM_TEXTS = ("顺时针旋转 90°", "逆时针旋转 90°", "左右镜像", "上下镜像")
    # 只旋转「选中的矩形 / 椭圆 / 文字」，与上面的整图旋转区分开
    _ROTATE_TEXTS = ("顺时针旋转选中 90°", "逆时针旋转选中 90°")
    _PEN_TEXTS = ("不加箭头", "只加起点", "只加终点", "两端都加")
    _VIEW_TEXTS = ("放大", "缩小", "实际大小 1:1", "适应窗口")

    def _build_menu(self) -> None:
        mb = self.menuBar()
        mb.hide()          # 方案 E 不再显示菜单栏，命令都从左上角 ☰ 弹出
        m_file = mb.addMenu(t("文件(&F)"))
        self._menus["file"] = m_file
        for i, (text_key, slot) in enumerate(zip(self._FILE_TEXTS, (
            lambda: self.open_requested.emit(),
            lambda: self.copy_requested.emit(self.canvas.compose()),
            lambda: self.save_requested.emit(self.canvas.compose()),
            lambda: self.pin_requested.emit(self.canvas.compose()),
            self.closed.emit,
        ))):
            a = QAction(t(text_key), self)
            if i == 0:      # VA55.0：Ctrl+O 打开本机图片（显式注册快捷键）
                a.setShortcut("Ctrl+O")
            a.triggered.connect(slot)
            if i < 4:  # v39：关闭编辑器从菜单移除，顶部已有 ✕；打开图片排最前
                m_file.addAction(a)
            self._actions[f"file{i}"] = a

        m_edit = mb.addMenu(t("编辑(&E)"))
        self._menus["edit"] = m_edit
        for i, (text_key, slot) in enumerate(zip(self._EDIT_TEXTS, (
            self.canvas.undo,
            lambda: self.ocr_requested.emit(self.canvas.base.copy()),
            self.canvas._toggle_style_panel,
        ))):
            a = QAction(t(text_key), self)
            a.triggered.connect(slot)
            if i == 1:  # v39：撤销 / 样式面板属于重复命令，已从菜单移除
                m_edit.addAction(a)
            self._actions[f"edit{i}"] = a

        # 整图变换：底图和标注一起变，可用 Ctrl+Z 撤销
        m_transform = m_edit.addMenu(t("图像变换"))
        self._menus["transform"] = m_transform
        for i, (text_key, mode, shortcut, icon_name) in enumerate(zip(
            self._TRANSFORM_TEXTS,
            ("cw", "ccw", "flip_h", "flip_v"),
            ("Ctrl+R", "Ctrl+Shift+R", "Ctrl+H", "Ctrl+Shift+H"),
            ("顺旋", "逆旋", "左右", "上下"),
        )):
            # v44：左右 / 上下镜像是高级功能，图标用金色 + 文案带 PRO 标记；
            # 顺旋 / 逆旋仍是基础功能，保持原样。
            is_pro = mode in ("flip_h", "flip_v")
            ico = toolbar_icon(icon_name, "#e8a33d") if is_pro else toolbar_icon(icon_name)
            label = t(text_key) + ("  · PRO" if is_pro else "")
            a = QAction(ico, label, self)
            a.setProperty("pro", is_pro)
            a.setShortcut(shortcut)
            a.triggered.connect(lambda _=False, m=mode: self.canvas.transform_image(m))
            m_transform.addAction(a)
            self._actions[f"transform{i}"] = a

        # 形状旋转：只作用于当前选中的矩形 / 椭圆 / 文字，90° 步进
        m_rotate = QMenu(t("旋转选中形状"), self)  # v39：不挂到菜单，仅留兼容对象
        self._menus["rotate"] = m_rotate
        for i, (text_key, deg, shortcut) in enumerate(zip(
            self._ROTATE_TEXTS, (90, -90), ("Ctrl+[", "Ctrl+]"),
        )):
            a = QAction(t(text_key), self)
            a.setShortcut(shortcut)
            a.triggered.connect(
                lambda _=False, d=deg: self.canvas.rotate_selected(d)
            )
            # v39：菜单里不再出现，但动作对象保留（快捷键 / 兼容旧接口）
            m_rotate.addAction(a)
            self._actions[f"rotate{i}"] = a

        # 端点箭头：既是新建画笔/直线的默认，也作用于当前选中的画笔或直线
        m_pen = QMenu(t("端点箭头"), self)  # v39：不挂到菜单，仅留兼容对象
        self._menus["pen"] = m_pen
        for i, (text_key, st, en) in enumerate(zip(
            self._PEN_TEXTS,
            (False, True, False, True),
            (False, False, True, True),
        )):
            a = QAction(t(text_key), self)
            a.triggered.connect(
                lambda _=False, s=st, e=en: self.canvas.set_pen_arrows(s, e)
            )
            # v39：菜单里不再出现，动作对象保留（样式面板仍可勾选）
            m_pen.addAction(a)
            self._actions[f"pen{i}"] = a

        # 视图放缩：只改显示比例，导出仍是全分辨率原图
        m_view = mb.addMenu(t("视图(&V)"))
        self._menus["view"] = m_view
        _ = None
        for i, (text_key, slot, shortcut, icon_name) in enumerate(zip(
            self._VIEW_TEXTS,
            (self.canvas.zoom_in, self.canvas.zoom_out,
             self.canvas.zoom_actual, self.canvas.zoom_fit),
            ("Ctrl+=", "Ctrl+-", "Ctrl+1", "Ctrl+0"),
            ("放大", "缩小", "实际大小", "适应窗口"),
        )):
            # v41：下拉命令全部带按钮图标
            a = QAction(toolbar_icon(icon_name), t(text_key), self)
            a.setShortcut(shortcut)
            a.triggered.connect(lambda _=False, f=slot: f())
            # v39：放缩四项合并到顶部「缩放」下拉按钮，不进菜单栏
            self._actions[f"view{i}"] = a
        self.canvas.zoom_changed.connect(self._show_zoom)
        self._show_zoom(self.canvas.view_scale)

        # 菜单栏是隐藏的，QAction 的快捷键要靠挂到窗口上才生效
        for a in self._actions.values():
            if not a.shortcut().isEmpty():
                self.addAction(a)

        LANG.changed.connect(self.retranslate_ui)

    def _build_hamburger(self) -> None:
        """把「文件 / 编辑 / 视图」三组命令平铺进一个弹出菜单（设计稿第 5 屏）。"""
        m = QMenu(self)
        for key in ("file", "edit"):   # v39：视图已合并进顶部缩放下拉按钮
            src = self._menus.get(key)
            if src is None:
                continue
            m.addSection(src.title())
            for act in src.actions():
                if act.isSeparator():
                    continue
                sub = act.menu()
                if sub is not None:
                    wrap = m.addMenu(act.text())
                    for child in sub.actions():
                        if child.isSeparator():
                            wrap.addSeparator()
                        else:
                            wrap.addAction(child)
                else:
                    m.addAction(act)
        self._hamburger = m

    def retranslate_ui(self, _code: str = "") -> None:
        self.setWindowTitle(t("{app} - 截图编辑", app=app_name()))
        self._menus["file"].setTitle(t("文件(&F)"))
        self._menus["edit"].setTitle(t("编辑(&E)"))
        self._menus["transform"].setTitle(t("图像变换"))
        self._menus["rotate"].setTitle(t("旋转选中形状"))
        self._menus["pen"].setTitle(t("端点箭头"))
        self._menus["view"].setTitle(t("视图(&V)"))
        for prefix, keys in (
            ("file", self._FILE_TEXTS), ("edit", self._EDIT_TEXTS),
            ("transform", self._TRANSFORM_TEXTS), ("pen", self._PEN_TEXTS),
            ("view", self._VIEW_TEXTS), ("rotate", self._ROTATE_TEXTS),
        ):
            for i, text_key in enumerate(keys):
                a = self._actions[f"{prefix}{i}"]
                # v44：左右 / 上下镜像（transform 索引 2、3）切换语言后仍保留 PRO 标记
                pro = prefix == "transform" and i in (2, 3)
                a.setText(t(text_key) + ("  · PRO" if pro else ""))
        # v40：顶部是纯图标按钮，语言切换只更新提示，不再改文字
        # v45：顶部新增变换 / 缩放按钮，提示语统一按 _top_tip_keys 重建
        for key in getattr(self, "_top_tip_keys", {}):
            b = getattr(self, "_top_buttons", {}).get(key)
            if b is not None:
                b.setToolTip(self._top_tip(key))
        self.btn_min.setToolTip(t("最小化"))
        self.btn_max.setToolTip(
            t("还原") if self.isMaximized() else t("最大化")
        )
        self.btn_close.setToolTip(t("关闭"))
        self._show_zoom(self.canvas.view_scale)

    def _show_zoom(self, scale: float) -> None:
        text = t("缩放 {pct}%", pct=int(round(scale * 100)))
        self._zoom_note = text
        # v40：图标按钮不占文字位置，当前比例放到「实际大小」按钮的悬浮提示里
        b = getattr(self, "_top_buttons", {}).get("zoom_actual")
        if b is not None:
            b.setToolTip(f"{self._top_tip('zoom_actual')}  ·  {text}")
        self.statusBar().showMessage(text)
        self.statusBar().hide()

    def show_ocr_busy(self) -> None:
        self.canvas.show_ocr_busy()

    def show_ocr_lines(self, lines: list, backend: str = "") -> None:
        self.canvas.show_ocr_lines(lines, backend)

    def show_ocr_text(self, text: str, backend: str = "") -> None:
        self.canvas.show_ocr_text(text, backend)

    def show_ocr_message(self, msg: str) -> None:
        self.canvas.show_ocr_message(msg)

    def closeEvent(self, ev) -> None:  # noqa: N802
        self.hide()
        self.closed.emit()
        ev.ignore()

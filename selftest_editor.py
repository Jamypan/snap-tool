# -*- coding: utf-8 -*-
"""
selftest_editor.py —— 截屏助手离屏自测（不需要真实屏幕 / 显示）。

覆盖「选定截图后统一进入程序窗口编辑」及退出静默这条链路的关键环节：

  Stage A  Canvas（snap_editor.py 新建的窗口编辑器画布）
    A1  视图自适应：大图在窗口内正确缩放并居中（scale<=1, offset>0）
    A2  图像↔屏幕坐标互转误差可控（取整容差 ±2px）
    A3  绘制矩形：合成鼠标事件画出矩形，形状以物理图像坐标存储
    A4  撤销：删掉刚画的矩形
    A5  样式面板：改色后选中标注颜色随之改变
    A6  合成导出：compose() 返回的图与原图同分辨率（全分辨率，不丢细节）

  Stage B  Overlay 选择确认裁剪 + 确定按钮定位（snapeditor.py）
    B1  确认裁剪：逻辑选区 ×dpr 得到物理裁剪图
    B2  确认模式：隐藏全部标注工具，只显示「确定 / 取消」
    B3  全屏(整屏)裁剪 = 整图
    B4  确定按钮浮在鼠标位置(near)；贴边收缩不镜像到对角；确认模式下点击其他位置按钮不变

  Stage C  窗口化编辑器接收
    C1  EditorWindow 持有的底图尺寸 == 原物理图尺寸
    C2  传入的物理坐标标注在编辑器中完整保留

  Stage D  退出静默（snap.py / snapui.py）
    D1  退出态主窗口安静关闭（不最小化、不弹"程序仍在运行"）
    D2  托盘通知统一出口在退出态被抑制
    D3  _on_minimized 退出态不弹提示
    D4  quit() 放行窗口关闭 / 撤托盘图标 / 退出事件循环
    D5  退出后无迟到通知、quit() 幂等

  Stage E  编辑器窗口内取字逐行盖回原文（方案 B）
    E1  识别中收起工具条、显示提示面板
    E2  结果按行生成文本框、文本一致、整块面板隐藏
    E3  行块位置 = 居中偏移 + bbox×缩放（不是堆在面板里）
    E4  窗口缩放后行块重新盖回新位置
    E5  取字态画布鼠标不误画标注
    E6  复制全部按阅读顺序拼接
    E7  Esc 收起取字层并恢复工具条
    E8  无 bbox 的后端降级为整块文本面板
    E9  收起后导出仍是全分辨率、工具条恢复
    E10 识别中按 Esc 取消本次取字，迟到的结果不弹出

  Stage F  整图旋转 / 镜像（底图 + 标注坐标一起变）
    F1  顺时针 90°：宽高互换、左上角红点到右上角
    F2  矩形/箭头/画笔/文字/马赛克坐标按公式变换
    F3  逆时针 / 左右镜像 / 上下镜像的像素方向
    F4  镜像后矩形坐标正确
    F5  Ctrl+Z 撤销变换恢复底图与标注
    F6  变换后再画标注，撤销顺序正确
    F7  马赛克缓存失效
    F8  旋转 4 次回到原图、导出始终全分辨率
    F9  菜单入口（含快捷键）能真正触发变换与画笔箭头设置
    F10 真实按键 Ctrl+R 能触发顺时针旋转

  Stage G  画笔首尾端点箭头
    G1  默认两端无箭头
    G2  设默认后新建画笔带上箭头
    G3  带箭头的画笔合成不报错且分辨率不变
    G4  终点箭头确实画出像素（与无箭头对比）
    G5  起点箭头确实画出像素
    G6  样式面板改选中画笔的箭头开关
    G7  整图变换后箭头字段保留、路径坐标跟着变

  Stage H  单实例守卫（singleinstance.py）
    H1  新建互斥体可启动
    H2  无实例记录却报「已存在」→ 陈旧锁自动接管
    H3  记录中的进程已退出 → 自动接管
    H4  活跃实例被识别为 running
    H5  互斥体不可用不阻止启动
    H6  不把自己误判为已有实例
    H7  进程创建时间签名可用
    H8  实例记录写读与 release 只删自己
    H9  残留 last-error 183 不误报「已在运行」（子进程真实复现）
    H10 唤醒事件可创建并可触发
    H11 真实活实例被判定 running（子进程持锁）
    H12 Qt 唤醒监听可安装
    H13 可枚举旧版幽灵进程且不误列自己

  Stage I  工具栏整图变换按钮 + 画笔起点/终点箭头勾选
    I1  编辑器工具栏含 4 个变换按钮（顺旋/逆旋/左右/上下）且可见
    I2  点「顺旋」触发顺时针 90°（宽高互换）
    I3  点「上下」触发垂直镜像，像素方向正确
    I4  截屏遮罩工具栏隐藏变换按钮
    I5  无选中标注时样式面板显示起点/终点箭头勾选框，勾选即设新建画笔默认

  Stage J  直线命令 + 工具栏图标化 + 箭头方向/尖锐度
    J1  工具列表含「直线」
    J2  所有工具 / 动作图标均可绘制成功
    J3  直线两端加箭头后确实多出像素
    J4  只加起点箭头：差异集中在起点端（方向正确）
    J5  只加终点箭头：差异集中在终点端（方向正确）
    J6  直线（两端）与箭头（单端）在起点端有差异
    J7  直线命令经 Canvas 完整走通 + 样式面板勾选
    J8  马赛克图标保留九宫格，且只在不规则的部分格子填实心方块

  Stage K  截屏前隐藏窗口 + 样式按钮 + 曲线端点箭头方向
    K1  工具栏已移除「样式」按钮
    K2  曲线末段抖动不影响终点箭头方向
    K3  起点箭头方向朝曲线外侧
    K4  末段采样点重合时不退化为水平箭头
    K5  末段抖动/平滑两条曲线渲染出的箭头一致
    K6  截屏前隐藏全部自有窗口（含编辑器/浮动面板）且可恢复

  Stage L  撤销 / 顺旋 / 逆旋 图标可区分性
    L1  撤销与逆旋图标像素差异足够大
    L2  顺旋与逆旋严格水平镜像（风格成对）
    L3  旋转图标含中心图片方块、撤销为中心留空
    L4  撤销折返路径为「左下 → 右 → 上 → 左」且中间留空
    L5  顺/逆旋箭头尖锐（半张角、三角形墨量、圆弧平头截断）

  Stage M  左右 / 上下 镜像图标重设计
    M1  上下是左右严格 90° 旋转（风格成对）
    M2  中间是虚线镜像轴，左右竖轴 / 上下横轴
    M3  两侧是实心三角，一纯白（原图）一淡白（镜像）
    M4  与圆环绕方块（旋转）、折线（撤销）形状类别分离
    M5  与旧版「对角两个小箭头」明显不同

  Stage N  关于对话框（头像 / 邮箱）与软件图标
    N1  头像与 ico 资源文件存在
    N2  运行时图标来自多尺寸 app.ico（不是代码画的相机）
    N3  关于文案含邮箱与 mailto 链接
    N4  关于对话框显示头像且未被裁切
    N5  关于对话框邮箱可见且可点击
    N6  打包配置收进头像 / ico，exe 图标指向 app.ico
    N7  关于窗口为非模态单例且可重复打开
    N8  截屏前关于窗口会被隐藏并恢复（不会被拍进图里）

  Stage P  独立「滚动长截图」命令（方案 2）
    P1  主窗口有信号 / 菜单动作 / 按钮，点击都能发出 long_capture_requested
    P2  8 语言切换后按钮 / 菜单文案即时刷新，英文无中文残留
    P3  Overlay.set_long_mode 强制 rect、切「确定」提示、清窗口探测
    P4  长截图模式 _confirm 发 long_shot（逻辑坐标）且不发 to_editor
    P5  普通模式 _confirm 仍发 to_editor（不回归）
    P6  语言切换后「确定」提示仍按长截图 key 翻译
    P7  逻辑选区 → 屏幕物理矩形的原点 / DPR 换算（含负原点）
    P8  start_long_capture 走 rect + long_mode，且 busy 时不再启动
    P9  _close_overlay(restore=False) 拼接期间不恢复自有窗口
    P10 托盘有独立动作，语言刷新覆盖它；App 已连接主窗口信号
    P11 关于 8 语言简介为用户指定文案，邮箱仍在，无旧「模仿微信」字样
    P12 帮助 8 语言均为 11 节且不再描述旧的工具条入口
    P13 _begin_capture(long_mode=True) 真的给 Overlay 开了长截图模式

  Stage Q  选窗口式滚动长截图（v17 新交互）
    Q1  左键按下沿切换暂停 / 继续，按住不放不重复触发
    Q2  右键按下沿结束，stop_reason = user-right-click
    Q3  点「确定」结束且 request_stop 幂等
    Q4  点在控制条上不触发暂停 / 结束，移出后正常生效
    Q5  选窗口时仍按住的左键作为基线忽略
    Q6  wait_while_paused 未暂停 / 已结束时立即返回
    Q7  stitch_scroll 暂停期间绝不抓帧，右键结束后不再滚轮
    Q8  stitch_scroll 滚到底自动结束，抓帧隐藏钩子成对调用
    Q9  place_bar_outside 避开窗口、全屏无解、负原点多显示器可用
    Q10 bar_screen_rect 按 DPR 换算成屏幕物理矩形
    Q11 Overlay 长截图 picking：单击窗口直接发 long_shot、不进编辑态
    Q12 Overlay 长截图 Enter 直接启动、右键取消
    Q13 _pick_window(client=True) 用客户区而非完整边框
    Q14 BusyBar 有「确定 ✓」、暂停状态、8 语言即时刷新
    Q15 8 语言帮助共 11 节、含录屏章节，描述新流程且无旧「框选 → 确定」
    Q16 StitchWorker 默认带 ScrollControl，控制条信号 / 钩子已接线
    Q17 主窗口按钮副标题改为「点击窗口后自动滚动」

  Stage R  马赛克不弹样式面板
    R1  Canvas / Overlay 的 _style_panel_allowed 判定正确
    R2  Canvas 画完马赛克自动选中不弹面板，普通标注仍弹出
    R3  Overlay 选中马赛克不弹面板，普通标注仍弹出
    R4  切到马赛克工具立刻收起已开面板，手动打开也被拦住
    R5  OCR 结束恢复编辑态时，马赛克不会重新弹出面板

  Stage S  v19：长截图抗中断 / 透明色与填充 alpha / 画布视图放缩
    S1  单帧「几乎没动」不会立刻判到底，会重试后继续拼接
    S2  匹配失败先重试再继续，不一帧就放弃
    S3  连续失败超过上限才以 match-failed 结束
    S4  一次滚过头时自适应减小滚轮步长
    S5  模板偏移换算回 frame 第 0 行位置（避开固定顶栏）
    S6  每帧滚轮前重新锁定光标，滚轮次数不超过定位次数
    S7  控制条显示最近一次匹配分数
    S8  透明线条画出来确实没有边框像素
    S9  文字标注隐藏透明色块，封闭图形显示
    S10 填充透明度滑块回填与修改都正确
    S11 文字编辑框对透明色做前景色兜底
    S12 放缩以鼠标为锚点，导出仍是全分辨率
    S13 视图菜单 4 项含快捷键且 8 语言刷新、状态栏显示比例
    S14 放大 / 缩小 / 1:1 / 适应窗口倍率正确
    S15 中键拖动画布平移且不改变显示比例

  Stage T  v20：长截图画质（浮层 / 缝隙）
    T1  只隐藏与选区相交的小浮层，主窗口 / 窗口外 / 本进程排除
    T2  非 Windows 环境浮层处理静默降级
    T3  浮层每帧压住、结束恢复，统计字段齐全
    T4  抓帧异常时浮层仍被恢复
    T5  捕获区底部预留安全行、光标停在右侧滚动条
    T6  带固定浮层仍能精确对齐
    T7  假相关峰值被重叠区一致性验证纠正
    T8  重叠区行差分辨正确对齐与 3px 错位
    T9  到底时重叠不足 8 行不误伤匹配分数
    T10 README 已记录 v20 画质修复
    T11 滚到底后补抓完整画面，长图不缺尾

  Stage W  v23：文字背景透明度 + 文字背景边框
    W1  文字背景边框默认值齐全
    W2  文字背景透明度 25% 与 100% 渲染不同
    W3  填充透明度与背景透明度各自独立
    W4  启用边框后出现描边像素
    W5  边框颜色设为透明等于不描边
    W6  边框线宽 1 与 8 像素量不同
    W7  边框实线 / 虚线 / 点线各不相同
    W8  无背景色时也能单独显示边框
    W9  旋转文字时边框一起转且位置正确
    W10 面板启用边框 / 预设色 / ∅ 透明信号正确
    W11 面板状态回填颜色 / 透明度 / 线宽 / 线型
    W12 Canvas 选中标注与新建默认值都写入新键
    W13 Overlay 同样写入新键
    W14 克隆 / 撤销恢复边框全部字段
    W15 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步

  Stage X  v24：文字输入位置（输入框左上角与文字基线对齐）
    X1  左上角→基线偏移随字号增长且非零
    X2  各字号输入框文字与提交后绘制像素重合
    X3  回归锁定：旧写法会让文字上跳 ≥15px
    X4  双击编辑时输入框盖在原字上、提交后坐标不变
    X5  窗口编辑器 1:1 视图：提交后文字像素不位移
    X6  放大 / 缩小视图下按屏幕字号换算仍对齐
    X7  双击编辑（含旋转文字）输入框落点正确、坐标不漂移
    X8  高 DPI 遮罩逻辑 / 物理坐标换算不丢偏移
    X9  连续输入互不干扰、撤销恢复正确位置
    X10 README / 中文帮助 / 7 语言帮助同步

  Stage Y  v25：绿色版体积优化（只改打包配置的回归）
    Y1  spec 保留冗余文件过滤规则
    Y2  过滤规则不误伤必需依赖
    Y3  optimize=0（numpy docstring 回归锁定）
    Y4  README 同步 v25 体积数字

  Stage Z  v26：确认阶段「复制」按钮（只复制原图，不进编辑器）
    Z1  确认模式显示复制按钮，且排在确定 / ✕ 最左
    Z2  点复制发出的是原图（不含标注），尺寸 / 像素正确
    Z3  点复制不发 to_editor、遮罩确认态已复位
    Z4  App 收到信号后写剪贴板并关闭遮罩
    Z5  全屏直截 / 长截图完成路径也自动复制原图
    Z6  README / 中文帮助 / 7 语言帮助同步

  Stage V  v22：矩形 / 椭圆 / 文字旋转
    V1  角度归一化与旋转变换往返
    V2  文字包围盒 / 旋转外接框 / 旋转中心
    V3  旋转后四角点、命中与外接框
    V4  旋转柄位置与命中（不可旋转标注排除）
    V5  拖动转角、跨 ±180 不跳变、Shift 吸附 15°
    V6  draw_shape 真的按角度绘制不同像素
    V6b 旋转文字像素中心贴合包围盒中心（字形路径绘制）
    V7  Canvas 拖旋转柄改角度、状态复位
    V8  Canvas Shift 吸附
    V9  菜单 90° 步进 + 样式面板角度回填
    V10 Canvas 文字可旋转、角度控件可见
    V11 Overlay 拖旋转柄，选区不变
    V12 旋转后四角缩放用局部坐标，不漂移
    V13 整图旋转时文字 ±90°、矩形角度不变、镜像取负、撤销恢复
    V14 画布放缩后旋转柄命中范围按显示比例反算
    V15 马赛克不出现旋转柄 / 不受角度影响
    V16 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步

  Stage U  v21：矩形 / 椭圆四角拖柄缩放
    U1  四角点坐标与顺序（nw/ne/se/sw）
    U2  四角命中、中心 / 半径外 / 空矩形不误命中
    U3  拖任一角时对角精确固定，翻转不偏 1px
    U4  最小尺寸、拖过对角翻转、非法角原样返回
    U5  四角斜向缩放光标
    U6  Canvas 画完自动选中并显示 4 个角柄
    U7  Canvas 拖 se 角放大、状态复位、导出全分辨率
    U8  Canvas 椭圆拖 nw 角同样可缩放
    U9  Canvas 翻转后仍保持最小可编辑形状
    U10 画布放大 2 倍后命中仍准确
    U11 马赛克 / 箭头无四角柄，箭头端点拉伸未回归
    U12 Overlay 拖角只改图形，不改选区
    U13 Overlay 角点限制在选区内、马赛克无四角柄
    U14 两个编辑器绘制控制柄不抛异常
    U15 README / 中文帮助 / 7 语言帮助同步

用法：  python selftest_editor.py
退出码：0 = 全部通过；1 = 有失败项。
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

from snapeditor import Overlay, Shape, TOOLS, toolbar_icon
from snap_editor import Canvas, EditorWindow


PASS, FAIL = "PASS", "FAIL"
results: list[tuple[str, str, str]] = []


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


# ---------------------------------------------------------------------------
# Stage A — Canvas
# ---------------------------------------------------------------------------
def test_canvas() -> None:
    print("\n--- Stage A: Canvas 窗口化编辑器画布 ---")
    base = make_image(1600, 900)
    cv = Canvas(base, [], None)
    cv.resize(1000, 680)
    cv._fit()

    # A1 视图自适应
    ok_a1 = cv.view_scale <= 1.0 and cv.view_scale > 0.3 and cv.off_x > 0 and cv.off_y > 0
    record(
        "A1 视图自适应缩放居中",
        ok_a1,
        f"scale={cv.view_scale:.3f} off=({cv.off_x:.1f},{cv.off_y:.1f})",
    )

    # A2 坐标互转容差（取若干采样点）
    errs = []
    for sx in (0, 400, 800, 1599):
        for sy in (0, 450, 899):
            img_p = QPoint(sx, sy)
            back = cv._to_image(cv._to_screen(img_p))
            errs.append((back.x() - sx, back.y() - sy))
    max_dx = max(abs(e[0]) for e in errs)
    max_dy = max(abs(e[1]) for e in errs)
    ok_a2 = max_dx <= 2 and max_dy <= 2
    record("A2 坐标互转容差 ≤2px", ok_a2, f"max_dx={max_dx} max_dy={max_dy}")

    # A3 绘制矩形（图像坐标 200,150 → 400,300）
    cv._set_tool("rect")
    cv.toolbar._on_tool("rect")
    e1 = mouse_event(QEvent.Type.MouseButtonPress, cv, QPoint(200, 150))
    cv.mousePressEvent(e1)
    e2 = mouse_event(QEvent.Type.MouseMove, cv, QPoint(400, 300))
    cv.mouseMoveEvent(e2)
    e3 = mouse_event(QEvent.Type.MouseButtonRelease, cv, QPoint(400, 300))
    cv.mouseReleaseEvent(e3)

    ok_drawn = len(cv.shapes) == 1 and cv.shapes[0].kind == "rect"
    r = cv.shapes[0].rect if ok_drawn else QRect()
    ok_rect = (
        ok_drawn
        and abs(r.x() - 200) <= 2
        and abs(r.y() - 150) <= 2
        and abs(r.width() - 200) <= 2
        and abs(r.height() - 150) <= 2
    )
    record(
        "A3 绘制矩形(物理图像坐标)",
        ok_rect,
        f"rect=({r.x()},{r.y()},{r.width()},{r.height()}) 期望≈(200,150,200,150)",
    )

    # A4 撤销
    cv.undo()
    ok_a4 = len(cv.shapes) == 0
    record("A4 撤销删除矩形", ok_a4, f"剩余 shapes={len(cv.shapes)}")

    # A5 样式面板改色
    cv._set_tool("rect")
    e1 = mouse_event(QEvent.Type.MouseButtonPress, cv, QPoint(200, 150))
    cv.mousePressEvent(e1)
    e2 = mouse_event(QEvent.Type.MouseMove, cv, QPoint(400, 300))
    cv.mouseMoveEvent(e2)
    e3 = mouse_event(QEvent.Type.MouseButtonRelease, cv, QPoint(400, 300))
    cv.mouseReleaseEvent(e3)
    ok_has = len(cv.shapes) == 1
    # 选中并改色
    sel = cv.shapes[0]
    cv._selected = sel
    cv._apply_style({"color": QColor(255, 0, 0)})
    ok_a5 = ok_has and sel.color.red() == 255 and sel.color.green() == 0 and sel.color.blue() == 0
    record("A5 样式面板改色生效", ok_a5, f"color={sel.color.red()},{sel.color.green()},{sel.color.blue()}")

    # A6 合成导出同分辨率
    out = cv.compose()
    ok_a6 = out.width() == base.width() and out.height() == base.height()
    record("A6 compose 全分辨率导出", ok_a6, f"out={out.width()}x{out.height()} base={base.width()}x{base.height()}")


# ---------------------------------------------------------------------------
# Stage B — Overlay 选择→确认→裁剪
# ---------------------------------------------------------------------------
def test_overlay() -> None:
    print("\n--- Stage B: Overlay 选择确认裁剪 ---")
    base = make_image(400, 200)  # 物理原图，dpr=2 → 逻辑 200x100
    ov = Overlay(base, dpr=2.0)
    ov.resize(200, 100)

    # B1 确认裁剪：逻辑选区 (50,40,60,30) → 物理 (100,80,120,60)
    ov.shapes = []
    ov.sel = QRect(50, 40, 60, 30)
    ov._mode = "editing"
    captured: dict = {}
    ov.to_editor.connect(lambda b, sh: captured.setdefault("d", (b, sh)))
    ov._confirm()
    b_img, b_shapes = captured.get("d", (None, None))
    expect = base.copy(QRect(100, 80, 120, 60))
    ok_b1 = (
        b_img is not None
        and b_img.size() == expect.size()
        and b_shapes == []
        and b_img.pixel(0, 0) == base.pixel(100, 80)
        and b_img.pixel(119, 59) == base.pixel(219, 139)
    )
    record(
        "B1 确认裁剪到选区(物理)",
        ok_b1,
        f"size={b_img.size() if b_img else None} 期望={expect.size()}",
    )

    # B2 确认模式：隐藏全部标注工具，只留「复制 / 取字 / 钉在桌面 / ✕ / 确定」
    ov2 = Overlay(base, dpr=2.0)
    ov2.resize(200, 100)
    ov2.toolbar.set_confirm_mode(True)
    ov2.show()               # 让父链可见，isVisible() 才能反映按钮自身状态
    ov2.toolbar.show()
    tools_hidden = all(not b.isVisible() for b in ov2.toolbar._buttons.values())
    ok_b2 = (
        tools_hidden
        and ov2.toolbar._actions["确定"].isVisible()
        and ov2.toolbar._actions["✕"].isVisible()
        and ov2.toolbar._actions["复制"].isVisible()
        and not ov2.toolbar._actions["取字"].isVisible()   # v43：确认条去掉取字
        and ov2.toolbar._actions["钉在桌面"].isVisible()
        and not ov2.toolbar._actions["撤销"].isVisible()
        and not ov2.toolbar._actions["保存"].isVisible()
    )
    record(
        "B2 确认模式只留操作条(确定/复制/钉图/取消)",
        ok_b2,
        f"tools_hidden={tools_hidden} 确定={ov2.toolbar._actions['确定'].isVisible()} "
        f"复制={ov2.toolbar._actions['复制'].isVisible()}",
    )

    # B3 全屏直开等价：sel=整屏 → 裁剪=整图
    ov3 = Overlay(base, dpr=2.0)
    ov3.resize(200, 100)
    ov3.shapes = []
    ov3.sel = QRect(0, 0, 200, 100)
    ov3._mode = "editing"
    cap3: dict = {}
    ov3.to_editor.connect(lambda b, sh: cap3.setdefault("d", (b, sh)))
    ov3._confirm()
    b3, _ = cap3.get("d", (None, None))
    ok_b3 = b3 is not None and b3.size() == base.size() and b3.pixel(0, 0) == base.pixel(0, 0)
    record("B3 全屏(整屏)裁剪=整图", ok_b3, f"size={b3.size() if b3 else None} base={base.size()}")

    # B4 确认条浮在鼠标位置（v42）：near 给定时用鼠标锚点，贴边收缩不越界
    ov4 = Overlay(base, dpr=2.0)
    ov4.resize(800, 600)
    ov4.toolbar.set_confirm_mode(True)
    ov4._confirm_mode = True
    ov4.sel = QRect(50, 40, 60, 30)

    # B4a 给出鼠标位置 → v43「确定」按钮中心对准鼠标 x、整条浮在鼠标下方；
    # 鼠标太靠左时贴边收缩（x 被夹到 0），y 仍为 near+14
    ov4._place_toolbar(near=QPoint(20, 20))
    g = ov4.toolbar.geometry()
    conf_a = ov4.toolbar._actions["确定"]
    left_a = ov4.toolbar.layout().getContentsMargins()[0]
    conf_cx_a = g.x() + left_a + conf_a.sizeHint().width() / 2
    ok_b4a = (
        g.x() == 0
        and g.y() == 34
        and conf_cx_a >= 20                      # 贴边收缩后确定在鼠标右侧、可见
        and g.x() >= 0 and g.y() >= 0
        and (g.x() + g.width()) <= 800
        and (g.y() + g.height()) <= 600
    )
    record(
        "B4a 确认条浮在鼠标下方(v43确定对准)",
        ok_b4a,
        f"geom=({g.x()},{g.y()},{g.width()},{g.height()}) 确定中心x={conf_cx_a:.0f} 期望条顶y=34",
    )

    # B4b 选区贴近底边 → 翻到选区上方，且不越界
    ov4.sel = QRect(50, 500, 200, 80)
    ov4._place_toolbar()
    g2 = ov4.toolbar.geometry()
    ok_b4b = (
        (g2.y() + g2.height()) <= 500
        and g2.y() >= 0
        and (g2.x() + g2.width()) <= 800
    )
    record(
        "B4b 贴底边时确认条翻到选区上方",
        ok_b4b,
        f"geom=({g2.x()},{g2.y()},{g2.width()},{g2.height()}) 选区top=500",
    )

    # B4c 选择完成时 _apply_selection 记录鼠标位置，确认条「确定」中心对准鼠标
    ov4.sel = QRect(300, 200, 200, 150)
    ov4._apply_selection(QRect(300, 200, 200, 150), near=QPoint(340, 240))
    g3 = ov4.toolbar.geometry()
    conf_c = ov4.toolbar._actions["确定"]
    left_c = ov4.toolbar.layout().getContentsMargins()[0]
    conf_cx_c = g3.x() + left_c + conf_c.sizeHint().width() / 2
    ok_b4c = (
        ov4._confirm_mode is True
        and ov4._confirm_pos == QPoint(340, 240)
        and conf_cx_c == 340                     # 确定中心正好对准鼠标 x
        and g3.y() == 254                        # 整条在鼠标下方 14px
        and (g3.x() + g3.width()) <= 800
        and (g3.y() + g3.height()) <= 600
    )
    record(
        "B4c _apply_selection 记录鼠标并把确定对准鼠标",
        ok_b4c,
        f"geom=({g3.x()},{g3.y()},{g3.width()},{g3.height()}) 确定中心x={conf_cx_c:.0f} anchor={ov4._confirm_pos}",
    )

    # B4d 确认模式下再次调用 _place_toolbar()（模拟点击其他位置/移动选区）按钮位置不变
    g_before = ov4.toolbar.geometry()
    ov4._place_toolbar()                       # 无 near，确认模式应跳过重定位
    g_after = ov4.toolbar.geometry()
    ok_b4d = (g_before == g_after)
    record(
        "B4d 确认后点击其他位置按钮不变",
        ok_b4d,
        f"before=({g_before.x()},{g_before.y()}) after=({g_after.x()},{g_after.y()})",
    )


# ---------------------------------------------------------------------------
# Stage C — EditorWindow 接收裁剪图并继续编辑
# ---------------------------------------------------------------------------
def test_editor_window() -> None:
    print("\n--- Stage C: EditorWindow 接收裁剪图并继续编辑 ---")
    base = make_image(1600, 900)
    # 模拟「框选确认」交出的裁剪图（这里以整图等价演示：接收 + 再编辑）
    ed = EditorWindow(base, [], None)  # save_dir=None 仅自测
    ed.resize(1000, 680)
    ed.canvas._fit()

    # C1 底图尺寸一致
    ok_c1 = ed.canvas.base.size() == base.size()
    record("C1 编辑器底图尺寸一致", ok_c1, f"canvas={ed.canvas.base.size()} base={base.size()}")

    # C2 在编辑器里继续标注（画一个矩形，物理图像坐标）
    ed.canvas._set_tool("rect")
    ed.canvas.toolbar._on_tool("rect")
    e1 = mouse_event(QEvent.Type.MouseButtonPress, ed.canvas, QPoint(200, 150))
    ed.canvas.mousePressEvent(e1)
    e2 = mouse_event(QEvent.Type.MouseMove, ed.canvas, QPoint(400, 300))
    ed.canvas.mouseMoveEvent(e2)
    e3 = mouse_event(QEvent.Type.MouseButtonRelease, ed.canvas, QPoint(400, 300))
    ed.canvas.mouseReleaseEvent(e3)
    ok_c2 = len(ed.canvas.shapes) == 1 and ed.canvas.shapes[0].kind == "rect"
    record("C2 编辑器内可继续标注", ok_c2, f"shapes={len(ed.canvas.shapes)}")

    # C3 编辑器内 compose 仍为全分辨率（=底图尺寸）
    out = ed.canvas.compose()
    ok_c3 = out.size() == base.size()
    record("C3 编辑器内 compose 全分辨率", ok_c3, f"out={out.width()}x{out.height()}")
    ed.close()


# ---------------------------------------------------------------------------
# Stage D — 退出静默：程序退出时不显示任何托盘提示
# ---------------------------------------------------------------------------
def test_quit_silent() -> None:
    print("\n--- Stage D: 退出静默（不显示任何提示） ---")
    from pathlib import Path
    from unittest.mock import MagicMock

    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QSystemTrayIcon

    from hotkeys import Hotkey
    from snap import App
    from snapui import CommandPanel, MainWindow, make_icon

    # D1 退出态：主窗口安静关闭（accept），不最小化到托盘、不发提示信号
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path("."))
    emitted: list = []
    mw.minimize_requested.connect(lambda: emitted.append(1))
    mw._allow_close = True
    ev = QCloseEvent()
    mw.closeEvent(ev)
    ok_d1 = ev.isAccepted() and not emitted
    record(
        "D1 退出时主窗口安静关闭(不最小化/不弹提示)",
        ok_d1,
        f"accepted={ev.isAccepted()} minimize_signal={len(emitted)}",
    )
    mw.close()

    # D1b 非退出态关闭窗口仍最小化到托盘（保证原有行为不回归）
    mw2 = MainWindow(make_icon(), Hotkey(), "rect", Path("."))
    emitted2: list = []
    mw2.minimize_requested.connect(lambda: emitted2.append(1))
    ev2 = QCloseEvent()
    mw2.closeEvent(ev2)
    ok_d1b = (not ev2.isAccepted()) and len(emitted2) == 1
    record(
        "D1b 常态关闭仍最小化到托盘(不回归)",
        ok_d1b,
        f"accepted={ev2.isAccepted()} minimize_signal={len(emitted2)}",
    )
    mw2.close()

    # D2 _tray_message：退出态一律不显示；正常态照常显示
    a = App.__new__(App)                 # 绕过 __init__（依赖真实托盘/热键）
    a.tray = MagicMock()
    a._quitting = True
    a._tray_message("标题", "程序仍在运行")
    ok_d2 = not a.tray.showMessage.called
    record("D2 退出态托盘通知被抑制", ok_d2, f"calls={a.tray.showMessage.call_count}")
    a._quitting = False
    a._tray_message("标题", "正常提示", QSystemTrayIcon.Information, 1000)
    ok_d2b = a.tray.showMessage.call_count == 1
    record("D2b 正常态托盘通知仍可用", ok_d2b, f"calls={a.tray.showMessage.call_count}")

    # D3 _on_minimized：退出态不弹"程序仍在运行"，也不置位 hint 标志
    a.tray.reset_mock()
    a._quitting = True
    a._minimize_hint_shown = False
    a._on_minimized()
    ok_d3 = not a.tray.showMessage.called and a._minimize_hint_shown is False
    record(
        "D3 退出态不弹「程序仍在运行」",
        ok_d3,
        f"calls={a.tray.showMessage.call_count} hint={a._minimize_hint_shown}",
    )

    # D4 quit()：置退出标志、放行窗口关闭、撤托盘图标、退出事件循环
    q = App.__new__(App)
    q._quitting = False
    q._minimize_hint_shown = False
    q._hotkey_registered = False
    q.tray = MagicMock()
    q.app = MagicMock()
    q.main_window = MagicMock()
    q.quit()
    ok_d4 = (
        q._quitting is True
        and q.main_window._allow_close is True
        and q.tray.setVisible.called
        and q.app.quit.called
    )
    record(
        "D4 quit() 静默收尾(放行关闭/撤托盘/退事件循环)",
        ok_d4,
        f"quitting={q._quitting} allow_close={q.main_window._allow_close} "
        f"tray_hidden={q.tray.setVisible.called} app_quit={q.app.quit.called}",
    )

    # D5 quit() 之后任何通知都不再显示；重复 quit() 不重复执行
    q.tray.showMessage.reset_mock()
    q._tray_message("标题", "迟到的通知")
    q._on_minimized()
    q.app.quit.reset_mock()
    q.quit()
    ok_d5 = not q.tray.showMessage.called and not q.app.quit.called
    record(
        "D5 退出后无迟到通知且 quit() 幂等",
        ok_d5,
        f"msg_calls={q.tray.showMessage.call_count} quit_calls={q.app.quit.call_count}",
    )


# ---------------------------------------------------------------------------
# Stage E — 窗口化编辑器里「取字逐行盖回原文位置」
# ---------------------------------------------------------------------------
def test_line_ocr() -> None:
    print("\n--- Stage E: 编辑器窗口内取字逐行盖回原文 ---")
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtWidgets import QApplication

    base = make_image(1600, 900)
    ed = EditorWindow(base, [], None)
    ed.resize(1000, 680)
    ed.show()                 # 父链可见，isVisible() 才反映子控件真实状态
    cv = ed.canvas
    cv._fit()

    lines = [
        {"text": "第一行文字", "box": [100, 80, 420, 120], "score": 0.98},
        {"text": "第二行文字", "box": [100, 200, 420, 240], "score": 0.95},
        {"text": "末行", "box": [600, 700, 900, 745], "score": 0.90},
    ]

    # E1 识别中：工具条/样式面板收起，浮出提示
    cv.show_ocr_busy()
    ok_e1 = cv.ocr_panel.isVisible() and not cv.toolbar.isVisible() and cv._ocr_active()
    record(
        "E1 识别中收起工具条并显示提示",
        ok_e1,
        f"panel={cv.ocr_panel.isVisible()} toolbar={cv.toolbar.isVisible()}",
    )

    # E2 结果逐行盖回：每行一个只读文本框，整块面板不再显示
    cv.show_ocr_lines(lines, "rapidocr")
    blocks = list(cv.ocr_layer._blocks)
    texts = [b.toPlainText() for b in blocks]
    ok_e2 = (
        len(blocks) == 3
        and texts == ["第一行文字", "第二行文字", "末行"]
        and cv.ocr_layer.isVisible()
        and not cv.ocr_panel.isVisible()
        and not cv.toolbar.isVisible()
    )
    record(
        "E2 逐行生成文本框(非整块面板)",
        ok_e2,
        f"blocks={len(blocks)} texts={texts} layer={cv.ocr_layer.isVisible()}",
    )

    # E3 位置换算：off + bbox*scale，再减去 2px 内边距
    g0 = blocks[0].geometry() if blocks else QRect()
    exp_x = cv.off_x + 100 * cv.view_scale - 2
    exp_y = cv.off_y + 80 * cv.view_scale - 2
    ok_e3 = abs(g0.x() - exp_x) <= 3 and abs(g0.y() - exp_y) <= 3
    record(
        "E3 行块盖回原文位置",
        ok_e3,
        f"geom=({g0.x()},{g0.y()}) 期望≈({exp_x:.1f},{exp_y:.1f}) scale={cv.view_scale:.3f}",
    )

    # E4 窗口缩放后重新排布，仍贴在原文上
    cv.resize(820, 620)
    cv._fit()
    cv._place_ocr_layer()
    blocks2 = list(cv.ocr_layer._blocks)
    g1 = blocks2[0].geometry() if blocks2 else QRect()
    exp1_x = cv.off_x + 100 * cv.view_scale - 2
    exp1_y = cv.off_y + 80 * cv.view_scale - 2
    ok_e4 = (
        len(blocks2) == 3
        and abs(g1.x() - exp1_x) <= 3
        and abs(g1.y() - exp1_y) <= 3
    )
    record(
        "E4 缩放后行块重新盖回",
        ok_e4,
        f"geom=({g1.x()},{g1.y()}) 期望≈({exp1_x:.1f},{exp1_y:.1f}) scale={cv.view_scale:.3f}",
    )

    # E5 取字态：画布鼠标事件被取字层接管，不会误画标注
    before = len(cv.shapes)
    cv.mousePressEvent(mouse_event(QEvent.Type.MouseButtonPress, cv, QPoint(300, 300)))
    cv.mouseReleaseEvent(mouse_event(QEvent.Type.MouseButtonRelease, cv, QPoint(500, 400)))
    ok_e5 = len(cv.shapes) == before
    record("E5 取字态不误画标注", ok_e5, f"shapes {before} → {len(cv.shapes)}")

    # E6 复制全部：按从上到下、同排从左到右的阅读顺序
    cv.ocr_layer.copy_all()
    clip = QApplication.clipboard().text()
    ok_e6 = clip == "第一行文字\n第二行文字\n末行"
    record("E6 复制全部按阅读顺序", ok_e6, f"clip={clip!r}")

    # E7 Esc 收起取字层，恢复工具条与正常编辑态
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    ok_e7 = not cv._ocr_active() and cv.toolbar.isVisible() and cv._ocr_lines == []
    record(
        "E7 Esc 返回编辑态",
        ok_e7,
        f"active={cv._ocr_active()} toolbar={cv.toolbar.isVisible()} lines={len(cv._ocr_lines)}",
    )

    # E8 后端没有 bbox 时降级成整块文本面板，保证仍可选可复制
    cv.show_ocr_lines([{"text": "甲"}, {"text": "乙"}], "windows-ocr")
    ok_e8 = (
        cv.ocr_panel.isVisible()
        and not cv.ocr_layer.isVisible()
        and cv.ocr_panel.edit.toPlainText() == "甲\n乙"
    )
    record(
        "E8 无坐标后端降级整块面板",
        ok_e8,
        f"panel={cv.ocr_panel.isVisible()} text={cv.ocr_panel.edit.toPlainText()!r}",
    )

    # E9 收起后导出仍为全分辨率，工具条恢复
    cv._hide_ocr_panel()
    out = cv.compose()
    ok_e9 = out.size() == base.size() and cv.toolbar.isVisible()
    record(
        "E9 收起后导出全分辨率",
        ok_e9,
        f"out={out.width()}x{out.height()} toolbar={cv.toolbar.isVisible()}",
    )

    # E10 识别中按 Esc 放弃：迟到的识别结果不再弹出，下次取字可重新开始
    cv.show_ocr_busy()
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    cv.show_ocr_lines(lines, "rapidocr")       # 模拟子线程迟到的回调
    ok_e10a = not cv._ocr_active() and not cv.ocr_layer.isVisible()
    cv.show_ocr_busy()
    cv.show_ocr_lines(lines[:1], "rapidocr")
    ok_e10b = cv.ocr_layer.isVisible() and len(cv.ocr_layer._blocks) == 1
    record(
        "E10 识别中 Esc 取消且可重新取字",
        ok_e10a and ok_e10b,
        f"迟到结果被忽略={ok_e10a} 重新取字={ok_e10b}",
    )
    cv._hide_ocr_panel()
    ed.close()


# ---------------------------------------------------------------------------
# Stage F — 整图旋转 / 镜像
# ---------------------------------------------------------------------------
def test_image_transform() -> None:
    print("\n--- Stage F: 整图旋转 / 镜像 ---")
    from PySide6.QtCore import QRectF, QSize
    from snapeditor import shape_text_box

    W, H = 160, 90
    # 文字标注现在按「包围盒中心」映射（v22），旧断言里的基线起点不再适用
    text_center0 = QRectF(
        shape_text_box(Shape(kind="text", text="测试", pos=QPoint(20, 40)))
    ).center()

    def fresh() -> Canvas:
        b = make_image(W, H)
        b.setPixelColor(0, 0, QColor(255, 0, 0))   # 左上角红点，用来判方向
        c = Canvas(b, [], None)
        c.resize(1000, 680)
        c._fit()
        c.shapes = [
            Shape(kind="rect", rect=QRect(10, 20, 40, 30)),
            Shape(kind="arrow", start=QPoint(5, 5), end=QPoint(50, 5)),
            Shape(kind="pen", points=[QPoint(1, 1), QPoint(30, 10), QPoint(60, 20)]),
            Shape(kind="text", text="测试", pos=QPoint(20, 40)),
            Shape(kind="mosaic", rect=QRect(70, 30, 20, 20)),
        ]
        return c

    def red_at(c: Canvas) -> tuple[int, int]:
        q = c.base
        for y in range(q.height()):
            for x in range(q.width()):
                if q.pixelColor(x, y).red() > 200:
                    return (x, y)
        return (-1, -1)

    # F1 顺时针 90°：宽高互换，左上角红点到右上角
    cv = fresh()
    cv.transform_image("cw")
    ok_f1 = cv.base.size() == QSize(H, W) and red_at(cv) == (H - 1, 0)
    record(
        "F1 顺时针90°尺寸与像素方向",
        ok_f1,
        f"size=({cv.base.width()},{cv.base.height()}) red={red_at(cv)}",
    )

    # F2 各类标注坐标跟着变换（像素中心公式 / 矩形边界公式）
    r, ar, pn, tx, mo = cv.shapes
    ok_f2 = (
        r.rect == QRect(40, 10, 30, 40)
        and ar.start == QPoint(84, 5) and ar.end == QPoint(84, 50)
        and pn.points[0] == QPoint(88, 1)
        and mo.rect == QRect(40, 70, 20, 20)
        # 文字：中心按 cw 公式映射，字形跟着转 90°（不再保持水平）
        and abs(tx.angle - 90.0) < 0.01
        and abs(QRectF(shape_text_box(tx)).center().x()
                - (H - 1 - text_center0.y())) <= 1.0
        and abs(QRectF(shape_text_box(tx)).center().y() - text_center0.x()) <= 1.0
    )
    record(
        "F2 标注坐标随整图变换（文字中心映射 + 字形旋转 90°）",
        ok_f2,
        f"rect={r.rect} arrow=({ar.start},{ar.end}) pen={pn.points[0]} "
        f"text=({tx.pos.x()},{tx.pos.y()}) angle={tx.angle}",
    )

    # F3 逆时针 / 左右镜像 / 上下镜像的像素方向
    c2, c3, c4 = fresh(), fresh(), fresh()
    c2.transform_image("ccw")
    c3.transform_image("flip_h")
    c4.transform_image("flip_v")
    ok_f3 = (
        c2.base.size() == QSize(H, W) and red_at(c2) == (0, W - 1)
        and c3.base.size() == QSize(W, H) and red_at(c3) == (W - 1, 0)
        and c4.base.size() == QSize(W, H) and red_at(c4) == (0, H - 1)
    )
    record(
        "F3 逆时针/左右/上下镜像方向",
        ok_f3,
        f"ccw={red_at(c2)} flip_h={red_at(c3)} flip_v={red_at(c4)}",
    )

    # F4 镜像后的矩形 / 端点 / 文字坐标
    ok_f4 = (
        c3.shapes[0].rect == QRect(110, 20, 40, 30)
        and c3.shapes[1].start == QPoint(154, 5)
        and c4.shapes[0].rect == QRect(10, 40, 40, 30)
        # 文字中心按镜像公式映射；镜像不产生反字，角度只取负
        and abs(c3.shapes[3].angle) < 0.01
        and abs(c4.shapes[3].angle) < 0.01
        and abs(QRectF(shape_text_box(c3.shapes[3])).center().x()
                - (W - 1 - text_center0.x())) <= 1.0
        and abs(QRectF(shape_text_box(c4.shapes[3])).center().y()
                - (H - 1 - text_center0.y())) <= 1.0
    )
    record(
        "F4 镜像后标注坐标（文字中心映射，字形保持可读）",
        ok_f4,
        f"flip_h rect={c3.shapes[0].rect} flip_v rect={c4.shapes[0].rect}",
    )

    # F5 撤销变换：底图与全部标注恢复
    cv.undo()
    ok_f5 = (
        cv.base.size() == QSize(W, H)
        and red_at(cv) == (0, 0)
        and len(cv.shapes) == 5
        and cv.shapes[0].rect == QRect(10, 20, 40, 30)
        and cv.shapes[1].start == QPoint(5, 5)
    )
    record(
        "F5 Ctrl+Z 撤销整图变换",
        ok_f5,
        f"size=({cv.base.width()},{cv.base.height()}) red={red_at(cv)}",
    )

    # F6 变换后又画标注：先撤销标注、再撤销变换
    c5 = fresh()
    c5.transform_image("cw")
    c5.shapes.append(Shape(kind="rect", rect=QRect(1, 1, 5, 5)))
    c5._op_stack.append("shape")
    c5.undo()
    first = len(c5.shapes) == 5 and c5.base.width() == H
    c5.undo()
    second = c5.base.width() == W
    record(
        "F6 撤销顺序(先标注后变换)",
        first and second,
        f"先撤标注={first} 再撤变换={second}",
    )

    # F7 马赛克缓存取自旧图，变换后必须失效
    c6 = fresh()
    c6.shapes[4]._mosaic_cache = ((1, 2, 3, 4), QImage())
    c6.transform_image("cw")
    ok_f7 = not hasattr(c6.shapes[4], "_mosaic_cache")
    record("F7 变换后马赛克缓存失效", ok_f7, f"has_cache={not ok_f7}")

    # F8 旋转 4 次回到原图，导出始终全分辨率
    c7 = fresh()
    for _ in range(4):
        c7.transform_image("cw")
    out = c7.compose()
    ok_f8 = (
        c7.base.size() == QSize(W, H)
        and red_at(c7) == (0, 0)
        and out.size() == QSize(W, H)
    )
    record(
        "F8 旋转4次复原且导出全分辨率",
        ok_f8,
        f"size=({c7.base.width()},{c7.base.height()}) red={red_at(c7)} out={out.size()}",
    )

    # F9 菜单是唯一入口，确认 QAction 的绑定与快捷键真的生效
    ed = EditorWindow(make_image(W, H), [], None)
    ed.resize(1000, 680)

    def find_submenu(title: str):
        for top in ed.menuBar().actions():
            m = top.menu()
            if m is None:
                continue
            for a in m.actions():
                if a.text() == title and a.menu() is not None:
                    return a.menu()
        return None

    # v39：变换在顶部下拉按钮里；端点箭头已从菜单移除，只在样式面板里可勾
    m_t = ed._menus["transform"]
    m_p = ed._menus["pen"]
    ok_menu = (len(m_t.actions()) == 4 and len(m_p.actions()) == 4)
    if m_t:
        m_t.actions()[0].trigger()          # 顺时针 90°
    if m_p:
        m_p.actions()[3].trigger()          # 两端都加
    ok_f9 = (
        ok_menu
        and ed.canvas.base.size() == QSize(H, W)
        and ed.canvas._pen_arrow_start and ed.canvas._pen_arrow_end
        and "Ctrl+R" in m_t.actions()[0].shortcut().toString()
    )
    record(
        "F9 菜单入口与快捷键生效",
        ok_f9,
        f"menus={ok_menu} size=({ed.canvas.base.width()},{ed.canvas.base.height()}) "
        f"arrows=({ed.canvas._pen_arrow_start},{ed.canvas._pen_arrow_end})",
    )
    ed.close()

    # F10 真实按键：快捷键不只是菜单上的文字
    from PySide6.QtTest import QTest
    from PySide6.QtWidgets import QApplication

    ed2 = EditorWindow(make_image(W, H), [], None)
    ed2.resize(1000, 680)
    ed2.show()
    ed2.activateWindow()
    QApplication.instance().processEvents()
    QTest.keyClick(ed2, Qt.Key_R, Qt.ControlModifier)
    QApplication.instance().processEvents()
    ok_f10 = ed2.canvas.base.size() == QSize(H, W)
    record(
        "F10 真实按键 Ctrl+R 触发旋转",
        ok_f10,
        f"按键后 size=({ed2.canvas.base.width()},{ed2.canvas.base.height()})",
    )
    ed2.close()


# ---------------------------------------------------------------------------
# Stage G — 画笔首尾端点箭头
# ---------------------------------------------------------------------------
def test_pen_arrows() -> None:
    print("\n--- Stage G: 画笔首尾端点箭头 ---")
    from PySide6.QtCore import QSize

    base = make_image(400, 300)
    cv = Canvas(base, [], None)
    cv.resize(800, 600)
    cv._fit()

    ok_g1 = not cv._pen_arrow_start and not cv._pen_arrow_end
    record("G1 默认画笔两端无箭头", ok_g1, f"start={cv._pen_arrow_start} end={cv._pen_arrow_end}")

    # G2 设好默认后画一条画笔线
    cv.set_pen_arrows(True, True)
    cv._set_tool("pen")
    cv.mousePressEvent(mouse_event(QEvent.Type.MouseButtonPress, cv, QPoint(50, 50)))
    for p in (QPoint(80, 60), QPoint(120, 80)):
        cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, p))
    cv.mouseReleaseEvent(mouse_event(QEvent.Type.MouseButtonRelease, cv, QPoint(120, 80)))
    s = cv.shapes[0] if cv.shapes else None
    ok_g2 = (
        s is not None and s.kind == "pen"
        and s.pen_arrow_start and s.pen_arrow_end
    )
    record(
        "G2 新建画笔带首尾箭头",
        ok_g2,
        f"shapes={len(cv.shapes)} start={getattr(s, 'pen_arrow_start', None)} end={getattr(s, 'pen_arrow_end', None)}",
    )

    # G3 带箭头合成不报错，分辨率不变
    out = cv.compose()
    ok_g3 = out.size() == base.size()
    record("G3 带箭头合成全分辨率", ok_g3, f"out={out.width()}x{out.height()}")

    # G4/G5 像素级验证：箭头确实画在了端点附近
    pts = [QPoint(50, 50), QPoint(80, 60), QPoint(120, 80)]

    def with_pen(**kw) -> QImage:
        c = Canvas(base, [Shape(kind="pen", points=list(pts),
                                color=QColor(255, 0, 0), width=3, **kw)], None)
        return c.compose()

    def diff_count(a: QImage, b: QImage, r: QRect) -> int:
        n = 0
        for y in range(r.top(), r.bottom()):
            for x in range(r.left(), r.right()):
                if a.pixelColor(x, y) != b.pixelColor(x, y):
                    n += 1
        return n

    plain = with_pen()
    d_end = diff_count(plain, with_pen(pen_arrow_end=True), QRect(95, 55, 50, 50))
    d_start = diff_count(plain, with_pen(pen_arrow_start=True), QRect(25, 25, 50, 50))
    record("G4 终点箭头画出像素", d_end > 30, f"差异像素={d_end}")
    record("G5 起点箭头画出像素", d_start > 30, f"差异像素={d_start}")

    # G6 样式面板可改选中画笔，勾选状态回填正确
    cv._selected = s
    cv._apply_style({"pen_arrow_start": False, "pen_arrow_end": True})
    cv._refresh_style_panel()
    ok_g6 = (
        not s.pen_arrow_start and s.pen_arrow_end
        and not cv.style_panel._pen_arrow_start.isChecked()
        and cv.style_panel._pen_arrow_end.isChecked()
    )
    record(
        "G6 样式面板改选中画笔箭头",
        ok_g6,
        f"shape=({s.pen_arrow_start},{s.pen_arrow_end}) panel=({cv.style_panel._pen_arrow_start.isChecked()},{cv.style_panel._pen_arrow_end.isChecked()})",
    )

    # G7 整图变换后箭头标记保留，路径坐标跟着变
    before = QPoint(s.points[0])
    cv.transform_image("cw")
    ok_g7 = (
        s.pen_arrow_end and not s.pen_arrow_start
        and s.points[0] != before
        and cv.base.size() == QSize(300, 400)
    )
    record(
        "G7 变换后箭头保留且坐标跟着变",
        ok_g7,
        f"arrow=({s.pen_arrow_start},{s.pen_arrow_end}) p0 {before}→{s.points[0]}",
    )


# ---------------------------------------------------------------------------
def test_single_instance() -> None:
    """Stage H：单实例守卫的判定逻辑、陈旧锁自愈与唤醒事件。"""
    import json
    import subprocess
    import tempfile
    import time
    import uuid
    from pathlib import Path

    import singleinstance as si

    here = str(Path(__file__).resolve().parent)
    me = os.getpid()
    own_sig = si.pid_signature(me)

    s1, r1 = si.classify(0, True, {}, me)
    record("H1 新建互斥体可启动", s1 == "ok" and r1 == "new-instance", f"{s1}/{r1}")

    # 旧版本不写实例记录；锁还在但没有记录时必须自动接管，不再弹「已在运行」
    s2, r2 = si.classify(183, True, {}, me)
    record(
        "H2 无记录却报已存在→陈旧锁接管",
        s2 == "stale" and r2 == "no-record", f"{s2}/{r2}",
    )
    s3, r3 = si.classify(183, True, {"pid": 99999999, "sig": "bogus"}, me)
    record("H3 记录进程已死→自动接管", s3 == "stale" and r3 == "dead-or-reused-pid", f"{s3}/{r3}")
    s4, r4 = si.classify(183, True, {"pid": me, "sig": own_sig}, 1)
    record("H4 活跃实例被识别为 running", s4 == "running" and r4 == "alive", f"{s4}/{r4}")
    s5, _ = si.classify(183, False, {}, me)
    record("H5 互斥体不可用不阻止启动", s5 == "ok", s5)
    s6, _ = si.classify(183, True, {"pid": me, "sig": own_sig}, me)
    record("H6 不把自己误判为已有实例", s6 == "stale", s6)
    record(
        "H7 进程创建时间签名可用",
        bool(own_sig) and si.pid_signature(99999999) is None, f"sig={own_sig}",
    )

    # H8 记录文件：写入内容正确；release 只删自己写的，不误删别的实例的
    with tempfile.TemporaryDirectory() as td:
        orig = si.INSTANCE_FILE
        si.INSTANCE_FILE = Path(td) / "instance.json"
        try:
            si.write_record()
            got = si.read_record()
            ok_w = got.get("pid") == me and got.get("sig") == own_sig
            si.INSTANCE_FILE.write_text(
                json.dumps({"pid": 123, "sig": "other"}), encoding="utf-8"
            )
            si.release()
            ok_keep = si.INSTANCE_FILE.exists()
            si.write_record()
            si.release()
            ok_del = not si.INSTANCE_FILE.exists()
            record(
                "H8 实例记录写读与只删自己", ok_w and ok_keep and ok_del,
                f"write={ok_w} keep={ok_keep} del={ok_del}",
            )
        finally:
            si.INSTANCE_FILE = orig

    tag = uuid.uuid4().hex[:8]
    unique_mutex = f"SnapTool_Selftest_{tag}"
    tmp_rec = Path(tempfile.gettempdir()) / f"snaptool-selftest-{tag}.json"

    # H9 关键回归：CreateMutexW 前残留的 last-error 183 曾让程序误报「已在运行」。
    # 用唯一互斥体名 + 子进程，确保与现场任何真实实例互不干扰。
    code = (
        "import ctypes, tempfile, singleinstance as si\n"
        "from pathlib import Path\n"
        f"si.MUTEX_NAME = {unique_mutex!r}\n"
        f"si.INSTANCE_FILE = Path({str(tmp_rec)!r})\n"
        "si._k32.SetLastError(183)\n"
        "st = si.probe()\n"
        "print(st.state + '/' + st.reason)\n"
    )
    try:
        cp = subprocess.run(
            [sys.executable, "-c", code], cwd=here,
            capture_output=True, text=True, timeout=25,
        )
        lines = [x for x in (cp.stdout or "").splitlines() if "/" in x]
        verdict = lines[-1] if lines else ""
        record(
            "H9 残留 last-error 不误报已运行", verdict == "ok/new-instance",
            f"子进程={verdict} stderr={(cp.stderr or '')[-100:]}",
        )
    except Exception as exc:  # noqa: BLE001
        record("H9 残留 last-error 不误报已运行", False, repr(exc))
    finally:
        try:
            tmp_rec.unlink(missing_ok=True)
        except Exception:  # noqa: BLE001
            pass

    # H10 / H12 唤醒：重复启动时请已有实例显示主窗口
    orig_event = si.ACTIVATE_EVENT_NAME
    si.ACTIVATE_EVENT_NAME = f"SnapTool_Selftest_Event_{tag}"
    notifier = None
    try:
        before = si.signal_existing()
        h = si.create_activation_event()
        after = si.signal_existing()
        record(
            "H10 唤醒事件可创建并可触发",
            (not before) and bool(h) and after,
            f"before={before} handle={bool(h)} after={after}",
        )
        notifier = si.install_activation_notifier(lambda: None)
        record(
            "H12 Qt 唤醒监听可安装",
            notifier is not None and notifier.isActive(),
            f"timer_active={notifier is not None and notifier.isActive()}",
        )
    finally:
        si.ACTIVATE_EVENT_NAME = orig_event
        del notifier

    others = si.find_other_instances()
    record(
        "H13 可枚举旧版幽灵进程且不误列自己",
        isinstance(others, list) and me not in others,
        f"others={others}",
    )

    # H11 真实场景：另一个进程持有互斥体并写了活跃记录，本进程应判 running
    with tempfile.TemporaryDirectory() as td:
        rec_file = Path(td) / "instance.json"
        ready = Path(td) / "ready"
        alive_mutex = f"{unique_mutex}_alive"
        sub = (
            "import ctypes, json, time, singleinstance as si\n"
            "from pathlib import Path\n"
            f"si.MUTEX_NAME = {alive_mutex!r}\n"
            f"si.INSTANCE_FILE = Path({str(rec_file)!r})\n"
            "si._k32.SetLastError(0)\n"
            "h = si._k32.CreateMutexW(None, False, si.MUTEX_NAME)\n"
            "si.write_record()\n"
            f"Path({str(ready)!r}).write_text('ok', encoding='utf-8')\n"
            "time.sleep(8)\n"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", sub], cwd=here,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        try:
            for _ in range(60):
                if ready.exists():
                    break
                time.sleep(0.05)
            orig_m, orig_f = si.MUTEX_NAME, si.INSTANCE_FILE
            si.MUTEX_NAME, si.INSTANCE_FILE = alive_mutex, rec_file
            try:
                st = si.probe()
                record(
                    "H11 真实活实例判定 running",
                    st.state == "running" and st.record.get("pid") not in (None, me),
                    f"{st.state}/{st.reason} rec={st.record}",
                )
            finally:
                si.MUTEX_NAME, si.INSTANCE_FILE = orig_m, orig_f
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:  # noqa: BLE001
                proc.kill()


# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Stage I — 工具栏整图变换按钮 + 画笔起点/终点箭头勾选
# ---------------------------------------------------------------------------
def test_toolbar_transform() -> None:
    print("\n--- Stage I: 工具栏整图变换按钮 + 画笔箭头勾选 ---")
    from snapeditor import Toolbar, TRANSFORM_ACTIONS, Overlay

    # I1 编辑器工具栏含 4 个变换按钮且未隐藏
    tb = Toolbar(None)
    have = all(a in tb._actions for a in TRANSFORM_ACTIONS)
    shown = all(not tb._actions[a].isHidden() for a in TRANSFORM_ACTIONS)
    record(
        "I1 编辑器工具栏含 4 个变换按钮且可见",
        have and shown,
        f"have={have} shown={shown}",
    )

    # I2 点「顺旋」触发顺时针 90°（宽高互换）
    ed = EditorWindow(make_image(160, 90), [], None)
    ed.resize(1000, 680)
    ed.show()
    app.processEvents()
    c0 = ed.canvas
    w0, h0 = c0.base.width(), c0.base.height()
    c0.toolbar._actions["顺旋"].click()
    app.processEvents()
    ok_i2 = (c0.base.width(), c0.base.height()) == (h0, w0)
    record("I2 点「顺旋」顺时针旋转 90°", ok_i2,
           f"before=({w0},{h0}) after=({c0.base.width()},{c0.base.height()})")

    # I3 点「上下」触发垂直镜像（像素方向：左上红点→左下）
    ed2 = EditorWindow(make_image(4, 2, (120, 160, 220)), [], None)
    ed2.resize(1000, 680)
    ed2.show()
    app.processEvents()
    c1 = ed2.canvas
    img = QImage(4, 2, QImage.Format_RGB32)
    img.fill(QColor(120, 160, 220))
    img.setPixelColor(0, 0, QColor(255, 0, 0))
    c1.base = img.copy()
    c1._fit()
    c1.toolbar._actions["上下"].click()
    app.processEvents()
    red = [(x, y) for y in range(c1.base.height())
           for x in range(c1.base.width())
           if c1.base.pixelColor(x, y).red() > 200]
    ok_i3 = red == [(0, 1)]
    record("I3 点「上下」垂直镜像方向正确", ok_i3, f"red_at={red}")

    # I4 截屏遮罩工具栏隐藏变换按钮
    ov = Overlay(make_image(200, 120))
    ov.hide()
    hidden = all(ov.toolbar._actions[a].isHidden() for a in TRANSFORM_ACTIONS)
    record("I4 截屏遮罩工具栏隐藏变换按钮", hidden, f"hidden={hidden}")
    ov.close()

    # I5 无选中标注时样式面板显示起点/终点箭头勾选框，勾选即设默认
    # 工具栏已移除「样式」按钮，改由菜单 / 选中标注自动弹出的同一入口打开
    c0._toggle_style_panel()  # 打开样式面板（无选中）
    app.processEvents()
    sp = c0.style_panel
    vis = sp._pen_arrow_start.isVisible() and sp._pen_arrow_end.isVisible()
    record("I5 无选中时样式面板显示箭头勾选框", vis, f"visible={vis}")
    sp._pen_arrow_start.setChecked(True)
    sp._pen_arrow_end.setChecked(True)
    app.processEvents()
    ok_arrows = c0._pen_arrow_start and c0._pen_arrow_end
    record("I5b 勾选起点/终点箭头设为新建画笔默认", ok_arrows,
           f"start={c0._pen_arrow_start} end={c0._pen_arrow_end}")
    ed.close()
    ed2.close()


# ---------------------------------------------------------------------------
# Stage J — 直线命令 + 箭头图标化 + 箭头方向/尖锐度
# ---------------------------------------------------------------------------
def test_line_and_icons() -> None:
    """新增直线命令（两端加箭头）、工具栏图标、箭头方向/尖锐度。"""
    from PySide6.QtCore import QSize

    base = make_image(400, 300)

    # J1 工具列表含「直线」
    tool_keys = [k for k, _ in TOOLS]
    ok_j1 = "line" in tool_keys
    record("J1 工具列表含直线", ok_j1, f"tools={tool_keys}")

    # J2 所有工具 / 动作图标都能绘制成功（不抛异常、非空白）
    icon_names = tool_keys + [
        "撤销", "样式", "顺旋", "逆旋", "左右", "上下",
        "长截图", "取字", "保存", "复制", "确定", "✕",
    ]
    bad = []
    for nm in icon_names:
        try:
            ic = toolbar_icon(nm)
            pm = ic.pixmap(QSize(22, 22))
            if ic.isNull() or pm.isNull():
                bad.append(nm)
        except Exception as e:  # noqa: BLE001
            bad.append(f"{nm}:{e}")
    record("J2 工具栏图标全部可绘制", not bad, f"异常={bad}")

    # J8 马赛克图标：九宫格保留，只在部分格子不规则填入实心方块
    from PySide6.QtGui import QPixmap, QPainter
    from snapeditor import _draw_icon, _ICON_SIZE

    pm_m = QPixmap(_ICON_SIZE, _ICON_SIZE)
    pm_m.fill(QColor(0, 0, 0, 0))
    pi = QPainter(pm_m)
    pi.setRenderHint(QPainter.Antialiasing, True)
    _draw_icon("mosaic", pi)
    pi.end()
    im_m = pm_m.toImage()
    cell = (_ICON_SIZE - 8) / 3

    def mid(r, c):
        return int(4 + c * cell + cell / 2), int(4 + r * cell + cell / 2)

    filled_cells = ((0, 0), (0, 1), (1, 2), (2, 0), (2, 2))
    empty_cells = ((1, 0), (1, 1), (2, 1))
    ok_fill = all(100 < im_m.pixelColor(*mid(r, c)).alpha() < 230
                  for r, c in filled_cells)
    ok_blank = all(im_m.pixelColor(*mid(r, c)).alpha() < 20 for r, c in empty_cells)
    ok_grid = im_m.pixelColor(int(4 + cell), 7).alpha() > 230
    record("J8 马赛克图标保留九宫格并不规则填块",
           ok_fill and ok_blank and ok_grid,
           f"淡白块={ok_fill} 留白={ok_blank} 纯白网格={ok_grid}")

    def with_shape(s: Shape) -> QImage:
        c = Canvas(base, [s], None)
        return c.compose()

    def diff_count(a: QImage, b: QImage, r: QRect) -> int:
        n = 0
        for y in range(r.top(), r.bottom()):
            for x in range(r.left(), r.right()):
                if a.pixelColor(x, y) != b.pixelColor(x, y):
                    n += 1
        return n

    line_plain = Shape(kind="line", start=QPoint(20, 40), end=QPoint(180, 40),
                       color=QColor(255, 0, 0), width=3)
    line_both = Shape(kind="line", start=QPoint(20, 40), end=QPoint(180, 40),
                      color=QColor(255, 0, 0), width=3,
                      pen_arrow_start=True, pen_arrow_end=True)
    line_end = Shape(kind="line", start=QPoint(20, 40), end=QPoint(180, 40),
                     color=QColor(255, 0, 0), width=3, pen_arrow_end=True)
    arrow_one = Shape(kind="arrow", start=QPoint(20, 40), end=QPoint(180, 40),
                      color=QColor(255, 0, 0), width=3)

    p_plain = with_shape(line_plain)
    p_both = with_shape(line_both)
    p_end = with_shape(line_end)
    p_arrow = with_shape(arrow_one)

    # J3 直线两端加箭头后确实多出像素
    d_both = diff_count(p_plain, p_both, QRect(0, 0, 200, 80))
    record("J3 直线两端箭头画出像素", d_both > 60, f"差异={d_both}")

    # J4 只加起点箭头：差异集中在起点端（x<70），终点端（x>130）几乎无差异
    d_start_near = diff_count(p_plain, with_shape(
        Shape(kind="line", start=QPoint(20, 40), end=QPoint(180, 40),
              color=QColor(255, 0, 0), width=3, pen_arrow_start=True)),
        QRect(0, 0, 70, 80))
    d_start_far = diff_count(p_plain, with_shape(
        Shape(kind="line", start=QPoint(20, 40), end=QPoint(180, 40),
              color=QColor(255, 0, 0), width=3, pen_arrow_start=True)),
        QRect(130, 0, 70, 80))
    record("J4 起点箭头画在起点端", d_start_near > 20 and d_start_far < d_start_near,
           f"近={d_start_near} 远={d_start_far}")

    # J5 只加终点箭头：差异集中在终点端（x>130），验证方向指向终点
    d_end_near = diff_count(p_plain, p_end, QRect(130, 0, 70, 80))
    d_end_far = diff_count(p_plain, p_end, QRect(0, 0, 70, 80))
    record("J5 终点箭头画在终点端（方向正确）", d_end_near > 20 and d_end_far < d_end_near,
           f"近={d_end_near} 远={d_end_far}")

    # J6 直线（两端）与单端箭头（arrow 工具）在起点端有差异
    d_vs_arrow = diff_count(p_arrow, p_both, QRect(0, 0, 70, 80))
    record("J6 直线两端≠箭头单端（起点端不同）", d_vs_arrow > 20, f"差异={d_vs_arrow}")

    # J7 直线命令可经 Canvas 完整走通（含默认箭头 / 样式面板勾选）
    cv = Canvas(base, [], None)
    cv.resize(800, 600)
    cv._fit()
    cv.set_pen_arrows(False, True)  # 默认只加终点箭头
    cv._set_tool("line")
    cv.mousePressEvent(mouse_event(QEvent.Type.MouseButtonPress, cv, QPoint(50, 50)))
    cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, QPoint(150, 50)))
    cv.mouseReleaseEvent(mouse_event(QEvent.Type.MouseButtonRelease, cv, QPoint(150, 50)))
    s = cv.shapes[0] if cv.shapes else None
    ok_line_create = (
        s is not None and s.kind == "line" and s.pen_arrow_end and not s.pen_arrow_start
    )
    record("J7a 直线命令画出、默认箭头生效",
           ok_line_create, f"kind={getattr(s, 'kind', None)} end={getattr(s, 'pen_arrow_end', None)}")

    if s is not None:
        cv._selected = s
        cv.show()
        cv._refresh_style_panel()
        cv.style_panel.show()
        vis = cv.style_panel._pen_arrow_start.isVisible() and cv.style_panel._pen_arrow_end.isVisible()
        chk = (cv.style_panel._pen_arrow_end.isChecked()
               and not cv.style_panel._pen_arrow_start.isChecked())
        record("J7b 选中直线显示端点箭头勾选框且回填正确", vis and chk,
               f"可见={vis} 勾选(end)={cv.style_panel._pen_arrow_end.isChecked()}")


# ---------------------------------------------------------------------------
# Stage K — 截屏前隐藏窗口 / 移除样式按钮 / 曲线端点箭头方向
# ---------------------------------------------------------------------------
def test_capture_hygiene_and_curve_arrows() -> None:
    print("\n--- Stage K: 截屏前隐藏窗口 + 样式按钮 + 曲线箭头方向 ---")
    from PySide6.QtWidgets import QApplication, QWidget
    from snapeditor import Toolbar, _path_arclengths, _pen_tangent

    app = QApplication.instance()

    # K1 工具栏不再有「样式」按钮，但样式面板仍可用（选中标注会自动弹出）
    tb = Toolbar()
    ok_k1 = "样式" not in tb._actions
    record("K1 工具栏已移除样式按钮", ok_k1, f"actions={list(tb._actions)}")
    tb.close()

    # K2/K3 曲线整体水平向右，但最后两个采样点斜向上（旧逻辑会取到 45°）
    pts = [QPoint(20, 100), QPoint(60, 100), QPoint(100, 100),
           QPoint(140, 100), QPoint(170, 100), QPoint(171, 100),
           QPoint(172, 99)]
    cum = _path_arclengths(pts)
    ue = _pen_tangent(pts, cum, False, 12.0)
    us = _pen_tangent(pts, cum, True, 12.0)
    ok_k2 = ue[0] > 0.9 and abs(ue[1]) < 0.25
    record("K2 末段抖动不影响终点箭头方向", ok_k2,
           f"终点切线=({ue[0]:.3f},{ue[1]:.3f}) 旧逻辑≈(0.707,-0.707)")
    ok_k3 = us[0] < -0.9 and abs(us[1]) < 0.25
    record("K3 起点箭头方向朝曲线外侧", ok_k3,
           f"起点切线=({us[0]:.3f},{us[1]:.3f})")

    # K4 末段两个采样点完全重合：旧逻辑会退回写死的水平 (1,0) 方向
    pts2 = [QPoint(100, 180), QPoint(100, 150), QPoint(100, 120),
            QPoint(100, 90), QPoint(100, 90)]
    ue2 = _pen_tangent(pts2, _path_arclengths(pts2), False, 12.0)
    ok_k4 = abs(ue2[0]) < 0.15 and ue2[1] < -0.9
    record("K4 末段重合点不退化为水平箭头", ok_k4,
           f"切线=({ue2[0]:.3f},{ue2[1]:.3f})")

    # K5 像素级：同一条走向的曲线，末端有没有抖动点，箭头渲染应几乎一致
    smooth = pts[:5] + [QPoint(172, 100)]   # 抹掉末段抖动，端点改为水平收尾
    base = make_image(260, 200)

    def render(pp) -> QImage:
        return Canvas(base, [Shape(kind="pen", points=list(pp),
                                  color=QColor(255, 0, 0), width=3,
                                  pen_arrow_end=True)], None).compose()

    pa, pb = render(pts), render(smooth)
    region = QRect(148, 82, 34, 38)   # 只比较终点箭头附近
    d_arrow = 0
    for y in range(region.top(), region.bottom()):
        for x in range(region.left(), region.right()):
            if pa.pixelColor(x, y) != pb.pixelColor(x, y):
                d_arrow += 1
    # 实测：新逻辑 70 像素，旧逻辑（只用最后两点定方向）237 像素，
    # 取 120 作为分界，两侧都留足抗锯齿/Qt 版本带来的波动余量
    ok_k5 = d_arrow < 120
    record("K5 箭头方向不受末段抖动带偏（渲染一致）", ok_k5,
           f"抖动/平滑两图箭头区差异像素={d_arrow}")

    # K6 截屏前隐藏本进程全部窗口（含编辑器、浮动面板），并能完整恢复
    import snap as snapmod

    holder = snapmod.App.__new__(snapmod.App)
    holder.app = app
    mw, edw, floatw = QWidget(), QWidget(), QWidget()
    for w in (mw, edw, floatw):
        w.show()
    holder.main_window = mw
    holder.preview = None
    holder.editor = edw
    holder._help_window = None
    holder._about_box = None
    holder.busy = None
    holder._hidden_windows = []
    app.processEvents()

    holder._hide_own_windows()
    hidden = (not mw.isVisible() and not edw.isVisible() and not floatw.isVisible())
    # 模拟等待窗口淡出期间又冒出来的自有窗口（start_capture 的多轮补隐藏）
    late = QWidget()
    late.show()
    holder._hide_visible_own_windows()
    late_hidden = not late.isVisible()
    holder._restore_own_windows()
    restored = all(w.isVisible() for w in (mw, edw, floatw, late))
    record("K6 截屏前隐藏全部自有窗口且可恢复",
           hidden and late_hidden and restored,
           f"隐藏={hidden} 补隐藏={late_hidden} 恢复={restored}")
    for w in (mw, edw, floatw, late):
        w.close()


# ---------------------------------------------------------------------------
# Stage L — 撤销 / 顺旋 / 逆旋 图标可区分性
# ---------------------------------------------------------------------------
def test_undo_rotate_icons() -> None:
    """撤销与逆时针旋转要一眼分开；顺/逆旋必须严格成对（水平镜像）。"""
    from PySide6.QtGui import QPixmap, QPainter
    from snapeditor import _draw_icon, _ICON_SIZE

    S = _ICON_SIZE

    def icon(name):
        pm = QPixmap(S, S)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _draw_icon(name, p)
        p.end()
        return pm.toImage()

    undo, cw, ccw = icon("撤销"), icon("顺旋"), icon("逆旋")

    def ink(im, x, y):
        return im.pixelColor(x, y).alpha() > 100

    # L1 撤销与逆旋像素差异足够大（旧版同为圆弧箭头，实测仅 154）
    diff = sum(1 for y in range(S) for x in range(S)
               if undo.pixelColor(x, y).rgba() != ccw.pixelColor(x, y).rgba())
    # 形状类别分离：圆环顶部中线有墨、撤销的折线在那里是空的
    shape_ok = (not ink(undo, 13, 5)) and ink(cw, 13, 5) and ink(ccw, 13, 5)
    record("L1 撤销与逆旋图标明显不同", diff > 185 and shape_ok,
           f"差异像素={diff}(旧版154) 形状分离={shape_ok}")

    # L2 顺旋 / 逆旋严格水平镜像
    mismatch = sum(1 for y in range(S) for x in range(S)
                   if ink(cw, x, y) != ink(ccw, S - 1 - x, y))
    record("L2 顺旋与逆旋严格水平镜像", mismatch < 30, f"不匹配像素={mismatch}")

    # L3 旋转图标有中心「图片方块」，撤销是纯线稿、中心留空
    solid = (100 < cw.pixelColor(13, 10).alpha() < 230
             and 100 < ccw.pixelColor(13, 10).alpha() < 230)
    record("L3 旋转含中心方块、撤销为中心留空",
           solid and not ink(undo, 13, 10),
           f"旋转方块={solid} 撤销中心墨={ink(undo, 13, 10)}")

    # L4 撤销折返路径：左下起笔 → 右 → 上 → 左，中间与左侧留空
    corners = all(ink(undo, x, y) for x, y in ((5, 20), (20, 20), (20, 8), (14, 8)))
    hollow = (not ink(undo, 13, 13)) and (not ink(undo, 5, 13))
    record("L4 撤销折返路径方向正确", corners and hollow,
           f"四角有墨={corners} 中间留空={hollow}")

    # L5 旋转箭头尖锐度：三角形半张角必须更小、墨量更少，且实现确实换了
    # （旧版圆弧是圆头，末端半圆会盖住箭头尖；新版在根部平头截断）
    import math
    from PySide6.QtGui import QBrush
    from snapeditor import (_icon_pen, _arrow_at,
                            _ROT_ARROW_SIZE, _ROT_ARROW_WING)

    def arrow_area(size, wing, k=4):
        """4 倍放大单独渲染箭头，量化三角形墨量（几何面积 = size² × wing）。"""
        pm = QPixmap(S * k, S * k)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.scale(k, k)
        p.setPen(_icon_pen(2))
        p.setBrush(Qt.NoBrush)
        a = math.radians(330)
        _arrow_at(p, 13 + 8 * math.cos(a), 13 + 8 * math.sin(a),
                  -math.sin(a), math.cos(a), size=size, wing_ratio=wing)
        p.end()
        im = pm.toImage()
        return sum(1 for y in range(S * k) for x in range(S * k)
                   if im.pixelColor(x, y).alpha() > 100)

    old_area = arrow_area(6.0, 0.62)                     # 旧版半张角 31.8°
    new_area = arrow_area(_ROT_ARROW_SIZE, _ROT_ARROW_WING)
    geom_ok = (_ROT_ARROW_WING <= 0.38 and _ROT_ARROW_SIZE >= 7.0)

    def draw_old_cw(p):
        p.setBrush(Qt.NoBrush)
        p.setPen(_icon_pen(2))
        a = math.radians(330)
        p.drawArc(5, 5, 16, 16, int(40 * 16), int(290 * 16))
        _arrow_at(p, 13 + 8 * math.cos(a), 13 + 8 * math.sin(a),
                  -math.sin(a), math.cos(a), size=6.0, wing_ratio=0.62)
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(QColor(245, 247, 250, 170)))
        p.drawRect(9, 9, 8, 8)

    pm_o = QPixmap(S, S)
    pm_o.fill(QColor(0, 0, 0, 0))
    po = QPainter(pm_o)
    po.setRenderHint(QPainter.Antialiasing, True)
    draw_old_cw(po)
    po.end()
    old_cw = pm_o.toImage()
    changed = sum(1 for y in range(S) for x in range(S)
                  if old_cw.pixelColor(x, y).rgba() != cw.pixelColor(x, y).rgba())

    record("L5 顺/逆旋箭头更尖（半张角/墨量/平头截断）",
           geom_ok and new_area < old_area * 0.88 and changed > 30,
           f"半张角={math.degrees(math.atan(_ROT_ARROW_WING)):.1f}° "
           f"墨量 {old_area}→{new_area} 与旧版差异={changed}")


# Stage M — 左右 / 上下 镜像图标重设计
# ---------------------------------------------------------------------------
def test_mirror_icons() -> None:
    """镜像图标＝虚线轴 + 两侧互为镜像的实心三角；上下是左右的 90° 旋转。"""
    from PySide6.QtGui import QPixmap, QPainter
    from snapeditor import _draw_icon, _icon_pen, _arrow_at, _ICON_SIZE

    S = _ICON_SIZE

    def render(fn):
        pm = QPixmap(S, S)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        fn(p)
        p.end()
        return pm.toImage()

    def icon(name):
        return render(lambda p: _draw_icon(name, p))

    def old(name):
        def draw(p):
            p.setBrush(Qt.NoBrush)
            p.setPen(_icon_pen(1.5))
            if name == "左右":
                p.drawLine(S / 2, 4, S / 2, S - 4)
                _arrow_at(p, 9, 9, -1, 0)
                _arrow_at(p, S - 9, S - 9, 1, 0)
            else:
                p.drawLine(4, S / 2, S - 4, S / 2)
                _arrow_at(p, 9, 9, 0, -1)
                _arrow_at(p, S - 9, S - 9, 0, 1)
        return render(draw)

    def ink(im, x, y):
        return im.pixelColor(x, y).alpha() > 100

    def diff(a, b):
        return sum(1 for y in range(S) for x in range(S)
                   if a.pixelColor(x, y).rgba() != b.pixelColor(x, y).rgba())

    h, v = icon("左右"), icon("上下")

    # M1 上下是左右绕画布中心旋转 90°，严格成对
    mismatch = sum(1 for y in range(S) for x in range(S)
                   if ink(h, x, y) != ink(v, S - 1 - y, x))
    record("M1 上下与左右严格 90° 旋转成对", mismatch == 0,
           f"不匹配像素={mismatch}")

    # M2 中间是虚线镜像轴：三段有墨、两处断开；左右竖轴、上下横轴
    dash_h = (ink(h, 13, 5) and not ink(h, 13, 9) and ink(h, 13, 13)
              and not ink(h, 13, 16) and ink(h, 13, 20))
    dash_v = (ink(v, 5, 13) and not ink(v, 9, 13) and ink(v, 13, 13)
              and not ink(v, 16, 13) and ink(v, 20, 13))
    record("M2 镜像轴为虚线且方向正确", dash_h and dash_v,
           f"左右竖轴={dash_h} 上下横轴={dash_v}")

    # M3 两侧是实心三角块，一纯白（原图）一淡白（镜像），不再是细线箭头
    solid_h = (h.pixelColor(7, 13).alpha() > 240
               and 140 < h.pixelColor(19, 13).alpha() < 220)
    solid_v = (v.pixelColor(13, 7).alpha() > 240
               and 140 < v.pixelColor(13, 19).alpha() < 220)
    record("M3 两侧为实心三角且原件/镜像分层", solid_h and solid_v,
           f"左右={solid_h} 上下={solid_v}")

    # M4 与圆环绕方块（旋转）、折线（撤销）形状类别分离
    sep = min(diff(h, icon(n)) for n in ("顺旋", "逆旋", "撤销"))
    record("M4 镜像图标与旋转/撤销明显不同", sep > 150,
           f"最小差异像素={sep}")

    # M5 与旧版（对角两个小箭头）相比确实换了设计
    dh, dv = diff(h, old("左右")), diff(v, old("上下"))
    record("M5 与旧版对角箭头图标明显不同", dh > 100 and dv > 100,
           f"左右差异={dh} 上下差异={dv}")


def test_about_and_app_icon():
    """Stage N  关于对话框（头像 / 联系邮箱）与软件图标资源。"""
    from pathlib import Path

    from PySide6.QtGui import QPixmap
    from PySide6.QtWidgets import QLabel, QWidget

    from snapui import (
        ABOUT_HTML,
        ABOUT_AVATAR_HEIGHT,
        APP_ICON_FILE,
        AVATAR_FILE,
        CONTACT_EMAIL,
        AboutDialog,
        make_icon,
        resource_path,
    )

    # N1 资源文件在源码目录就位；打包后由 SnapTool.spec 的 datas 保证
    p_ico, p_avatar = resource_path(APP_ICON_FILE), resource_path(AVATAR_FILE)
    record("N1 头像与 ico 资源文件存在",
           p_ico.is_file() and p_avatar.is_file(),
           f"ico={p_ico.is_file()} avatar={p_avatar.is_file()}")

    # N2 运行时图标来自新的多尺寸 ico，而不是旧版「代码画的相机」
    icon = make_icon()
    sizes = sorted({s.width() for s in icon.availableSizes()})
    ok_n2 = (not icon.isNull()) and 256 in sizes and not icon.pixmap(48, 48).isNull()
    record("N2 运行时图标来自 app.ico（多尺寸）", ok_n2, f"尺寸={sizes}")

    # N3 关于文案含邮箱与可点击的 mailto
    ok_n3 = CONTACT_EMAIL in ABOUT_HTML and f"mailto:{CONTACT_EMAIL}" in ABOUT_HTML
    record("N3 关于文案含邮箱与 mailto 链接", ok_n3, CONTACT_EMAIL)

    # N4 / N5 对话框真的把头像画出来、邮箱可点击
    dlg = AboutDialog(None, icon)
    avatar = dlg.findChild(QLabel, "aboutAvatar")
    text = dlg.findChild(QLabel, "aboutText")
    pm = avatar.pixmap() if avatar is not None else QPixmap()
    ok_n4 = (avatar is not None and not avatar.isHidden() and not pm.isNull()
             and pm.height() == ABOUT_AVATAR_HEIGHT and pm.width() > 100)
    record("N4 关于对话框显示头像且未被裁切", ok_n4,
           f"头像={pm.width()}x{pm.height()} 目标高={ABOUT_AVATAR_HEIGHT}")
    ok_n5 = (text is not None and CONTACT_EMAIL in text.text()
             and text.openExternalLinks())
    record("N5 关于对话框邮箱可见且可点击", ok_n5,
           f"可点击={text.openExternalLinks() if text else False}")

    # N6 打包配置把两个资源都收进发行版，exe 图标指向 app.ico
    spec = (Path(__file__).resolve().parent / "SnapTool.spec").read_text(
        encoding="utf-8"
    )
    ok_n6 = all(k in spec for k in (
        "('app.ico', '.')", "avatar-pan.webp", "icon=['app.ico']",
    ))
    record("N6 打包配置收进头像/ico 且 exe 图标指向 app.ico", ok_n6, "")

    # N7 show_about 用非模态单例，重复打开复用同一窗口
    import snap as snapmod

    holder = snapmod.App.__new__(snapmod.App)
    holder.main_window = QWidget()
    holder._about_box = None
    snapmod.App.show_about(holder)
    box = holder._about_box
    ok_show = isinstance(box, AboutDialog) and box.isVisible()
    snapmod.App.show_about(holder)
    ok_n7 = ok_show and holder._about_box is box
    record("N7 关于窗口为非模态单例且可重复打开", ok_n7,
           f"可见={ok_show} 复用={holder._about_box is box}")

    # N8 截屏前隐藏逻辑能捕获关于窗口，否则它会被拍进截图里
    holder.preview = holder.editor = None
    holder._help_window = None
    holder.busy = None
    holder._hidden_windows = []
    holder._hide_own_windows()
    hidden = not box.isVisible()
    holder._restore_own_windows()
    ok_n8 = hidden and box.isVisible()
    record("N8 截屏前关于窗口会被隐藏并恢复", ok_n8,
           f"隐藏={hidden} 恢复={box.isVisible()}")
    box.hide()


def test_i18n():
    """Stage O  8 种界面语言 + 启动时跟随系统语言 + 即时刷新 + 持久化。"""
    import ast
    import json
    import re
    import tempfile
    from pathlib import Path

    import i18n
    from i18n import LANGS, LANGUAGE_NAMES, ROWS, placeholders
    from i18n_docs import about_html, cli_help, help_html

    # O1 语言表：恰好 8 种，且每种都有本地名 / 英文名
    ok_o1 = (len(LANGS) == 8 and set(LANGS) == set(LANGUAGE_NAMES)
             and all(len(v) == 2 and all(v) for v in LANGUAGE_NAMES.values()))
    record("O1 提供 8 种语言且名称齐全", ok_o1, f"{len(LANGS)} 种: {'/'.join(LANGS)}")

    # O2 每条文案都有 8 个非空译文
    bad_rows = [(k, len(v)) for k, v in ROWS.items()
                if len(v) != len(LANGS) or any(not x for x in v)]
    record("O2 每条 UI 文案都有 8 种译文", not bad_rows,
           f"共 {len(ROWS)} 条，异常 {len(bad_rows)} 条")

    # O3 带占位符的句子，8 种语言占位符必须同名（否则 .format 会漏值）
    bad_ph = [k for k, v in ROWS.items()
              if len({frozenset(placeholders(x)) for x in v}) != 1]
    record("O3 占位符在 8 种语言间一致", not bad_ph, f"不一致 {len(bad_ph)} 条")

    # O4 源码里所有 t("中文") 字面量都能查到译文（静态扫描，防止漏翻）
    used: set[str] = set()
    for fn in Path(__file__).resolve().parent.glob("*.py"):
        if fn.name.startswith(("i18n", "selftest")):
            continue
        for n in ast.walk(ast.parse(fn.read_text(encoding="utf-8"))):
            if (isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                    and n.func.id in ("t", "_t") and n.args
                    and isinstance(n.args[0], ast.Constant)
                    and isinstance(n.args[0].value, str)):
                used.add(n.args[0].value)
    missing = sorted(used - set(ROWS))
    record("O4 源码中每个 tr 键都有译文", not missing,
           f"字面量键 {len(used)} 个，缺失 {len(missing)} 个")

    # O5 系统语言映射（含繁体地区 / 未支持语言回退英文）
    cases = {
        "zh_CN": "zh_CN", "zh-CN": "zh_CN", "zh_TW": "zh_TW",
        "zh-Hant-TW": "zh_TW", "zh_HK": "zh_TW", "en_US": "en",
        "ja_JP": "ja", "ko_KR": "ko", "fr_FR": "fr", "de_DE": "de",
        "es_ES": "es", "ru_RU": "en",
    }
    wrong = {k: i18n.normalize(k) for k, v in cases.items() if i18n.normalize(k) != v}
    record("O5 系统语言正确映射到 8 种语言", not wrong,
           f"用例 {len(cases)} 个，错误 {wrong}")

    # O6 Windows 显示语言优先于 Qt 区域格式（中文系统 + 英文区域格式）
    ui = i18n.windows_ui_language()
    ok_o6 = (not ui) or (i18n.system_language() == i18n.normalize(ui))
    ok_o6 = ok_o6 and i18n.system_language("ja_JP") == "ja"
    record("O6 跟随系统显示语言（非区域格式）", ok_o6,
           f"UI={ui!r} QLocale={__import__('PySide6.QtCore', fromlist=['QLocale']).QLocale.system().name()} -> {i18n.system_language()}")

    # ---- 下面用临时配置目录，避免污染真实 %APPDATA%\SnapTool ----
    old_home = os.environ.get("SNAPTOOL_HOME")
    old_force = os.environ.get("SNAPTOOL_LANG")
    old_locale = os.environ.get("SNAPTOOL_SYSTEM_LOCALE")
    tmp = tempfile.mkdtemp(prefix="snaptool-i18n-selftest-")
    os.environ["SNAPTOOL_HOME"] = tmp
    os.environ.pop("SNAPTOOL_LANG", None)
    os.environ["SNAPTOOL_SYSTEM_LOCALE"] = "zh_CN"
    cfg = Path(tmp) / "settings.json"
    cfg.write_text(json.dumps({
        "version": 2, "mode": "window", "capture": {"mods": 6, "vk": 65},
    }, ensure_ascii=False), encoding="utf-8")
    i18n.LANG.reload()
    ok_o7a = i18n.LANG.preference == "auto" and i18n.LANG.current == "zh_CN"

    i18n.LANG.set_preference("fr")
    raw = json.loads(cfg.read_text(encoding="utf-8"))
    i18n.LANG.reload()
    ok_o7 = (ok_o7a and raw.get("language") == "fr" and raw.get("mode") == "window"
             and raw.get("capture") == {"mods": 6, "vk": 65}
             and i18n.LANG.preference == "fr" and i18n.LANG.current == "fr")
    record("O7 语言设置写入 settings.json 且不丢其它配置", ok_o7,
           f"language={raw.get('language')} mode={raw.get('mode')}")

    # O8 auto 模式跟随系统（模拟不同系统语言，重启后仍生效）
    auto_ok = True
    for locale, expect in (("ja_JP", "ja"), ("de_DE", "de"),
                           ("zh-Hant-TW", "zh_TW"), ("ru_RU", "en")):
        os.environ["SNAPTOOL_SYSTEM_LOCALE"] = locale
        i18n.LANG.set_preference("auto")
        i18n.LANG.reload()
        auto_ok &= (i18n.LANG.preference == "auto" and i18n.LANG.current == expect)
    record("O8 auto 模式按系统语言启动", auto_ok,
           f"模拟 ja/de/zh-Hant/ru，当前={i18n.LANG.current}")

    # O9 切换语言发信号，已打开的窗口文本立即刷新
    from PySide6.QtWidgets import QApplication

    from hotkeys import Hotkey
    from snapui import AboutDialog, HelpWindow, LanguageDialog, MainWindow, make_icon

    app = QApplication.instance() or QApplication(sys.argv)
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp))
    mw.show()
    about = AboutDialog(None, make_icon())
    helpw = HelpWindow("help")
    ed = EditorWindow(make_image(160, 100), [], None)
    dlg = LanguageDialog(mw)
    seen: list[str] = []
    i18n.LANG.changed.connect(lambda code: seen.append(code))
    i18n.LANG.set_preference("en")
    app.processEvents()
    ok_o9 = ("en" in seen and mw.windowTitle() == "SnapTool"
             and mw._menus["file"].title() == "File(&F)"
             and mw._actions["quit"].text() == "Exit"
             and ed._menus["edit"].title() == "Edit(&E)"
             and "About SnapTool" in about.windowTitle()
             and "User Guide" in helpw.windowTitle())
    record("O9 切换后主窗口/编辑器/关于/帮助即时刷新", ok_o9,
           f"信号={seen[-1:] if seen else []} 标题={mw.windowTitle()}")

    # O10 英文界面不残留中文 UI 文案（动态文本也一起检查）
    texts = [mw.windowTitle(), mw._sub.text(), mw._tip.text(),
             mw._lbl_now.text(), mw._lbl_hotkey.text(), mw._lbl_mode.text()]
    texts += [m.title() for m in mw._menus.values()]
    texts += [a.text() for a in mw._actions.values()]
    texts += [b.text() for b in mw._mode_buttons.values()]
    texts += [a.text() for a in ed._actions.values()]
    cjk_left = [x for x in texts if re.search(r"[\u4e00-\u9fff]", x)]
    record("O10 英文界面无中文残留", not cjk_left, f"残留 {cjk_left[:2]}")

    # O11 8 种语言的长文档（帮助 8 节 / 关于邮箱 / 命令行参数）齐全
    docs_bad = []
    for code in LANGS:
        h, a, c = help_html(code), about_html(code), cli_help(code)
        if (h.count("<h2>") < 8 or "mailto:283096251@qq.com" not in a
                or "--shot" not in c or "--selftest" not in c):
            docs_bad.append(code)
    record("O11 帮助/关于/命令行 8 语言内容完整", not docs_bad,
           f"异常语言={docs_bad}")

    # O12 设置对话框 9 项（跟随系统 + 8 种），选中即可生效
    codes = [dlg.combo.itemData(i) for i in range(dlg.combo.count())]
    ok_o12 = len(codes) == 9 and set(codes) == {"auto", *LANGS}
    dlg.combo.setCurrentIndex(dlg.combo.findData("ko"))
    dlg._apply()
    ok_o12 = ok_o12 and i18n.LANG.preference == "ko" and i18n.LANG.current == "ko"
    record("O12 语言对话框含跟随系统 + 8 语言且可切换", ok_o12,
           f"选项={len(codes)} 当前={i18n.LANG.current}")

    # O13 拉丁语系译文确实与简体中文不同（抽查高频文案）
    sample = ("打开保存目录", "确定", "端点箭头", "取字", "已复制到剪贴板  {w}×{h}")
    latin = ("en", "fr", "de", "es")
    ok_o13 = all(i18n.LANG.translate(k, c) != ROWS[k][0]
                 for k in sample for c in latin)
    record("O13 译文非中文占位（抽查 4 语种）", ok_o13, f"抽查 {len(sample) * len(latin)} 组")

    # 恢复环境变量与语言，避免影响后续 / 真实配置
    if old_force is None:
        os.environ.pop("SNAPTOOL_LANG", None)
    else:
        os.environ["SNAPTOOL_LANG"] = old_force
    if old_home is None:
        os.environ.pop("SNAPTOOL_HOME", None)
    else:
        os.environ["SNAPTOOL_HOME"] = old_home
    if old_locale is None:
        os.environ.pop("SNAPTOOL_SYSTEM_LOCALE", None)
    else:
        os.environ["SNAPTOOL_SYSTEM_LOCALE"] = old_locale
    i18n.LANG.reload()
    for w in (mw, about, helpw, ed, dlg):
        w.hide()


def test_long_capture() -> None:
    """Stage P  独立「滚动长截图」命令：入口 → 框选 → 确定 → 直接拼接。"""
    import inspect
    import re
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import snap as snapmod
    from PySide6.QtWidgets import QApplication, QPushButton

    from hotkeys import Hotkey
    from i18n_docs import about_html, help_html
    from snapui import ABOUT_HTML, HELP_HTML, MainWindow, make_icon

    app = QApplication.instance() or QApplication(sys.argv)

    # P1 主窗口信号 / 菜单动作 / 按钮都在，且点击真能发出信号
    with TemporaryDirectory(prefix="snaptool-p-") as tmp:
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp))
        fired: list = []
        mw.long_capture_requested.connect(lambda: fired.append(1))
        has_signal = hasattr(mw, "long_capture_requested")
        a_long = mw._actions.get("long_capture")
        b_long = mw.findChild(QPushButton, "long")
        has_menu = a_long is not None and "滚动" in a_long.text()
        has_btn = b_long is not None and "滚动" in b_long.text()
        if a_long is not None:
            a_long.trigger()
        if b_long is not None:
            b_long.click()
        ok_p1 = has_signal and has_menu and has_btn and len(fired) == 2
        record("P1 主窗口信号/菜单/按钮三处入口齐备且可用", ok_p1,
               f"signal={has_signal} menu={has_menu} btn={has_btn} fired={len(fired)}")

        # P2 切换 8 种语言，按钮与菜单文案即时刷新且英文无中文残留
        bad_lang, cjk_bad = [], []
        for code in i18n.LANGS:
            i18n.LANG.set_preference(code, persist=False)
            app.processEvents()
            btn_text = b_long.text() if b_long is not None else ""
            menu_text = a_long.text() if a_long is not None else ""
            if not (btn_text and menu_text and menu_text in btn_text):
                bad_lang.append(code)
            if code == "en" and re.search(r"[\u4e00-\u9fff]", btn_text + menu_text):
                cjk_bad.append(btn_text)
        ok_p2 = not bad_lang and not cjk_bad
        record("P2 8 语言按钮/菜单即时刷新且英文无残留", ok_p2,
               f"异常语言={bad_lang} 英文残留={cjk_bad[:1]}")
        i18n.LANG.set_preference("zh_CN", persist=False)
        app.processEvents()
        mw.close()

    # P3 Overlay.set_long_mode：强制 rect、清窗口探测、切「确定」提示
    base = make_image(400, 200)
    ov = Overlay(base, dpr=2.0)
    ov.resize(200, 100)
    ov.set_capture_mode("window", lambda p: None)
    ov.set_long_mode(True)
    tip_key = ov.toolbar._tip_keys.get("action:确定")
    ok_p3 = (
        ov.long_mode and ov.capture_mode == "rect"
        and ov._window_picker is None and ov._mode == "idle"
        and tip_key == "开始滚动拼接 (Enter)"
        and ov.toolbar._actions["确定"].toolTip()
        == i18n.LANG.translate("开始滚动拼接 (Enter)")
    )
    record("P3 set_long_mode 强制 rect 并切换确定提示", ok_p3,
           f"mode={ov.capture_mode} tip_key={tip_key}")
    ov.close()

    # P4 长截图模式 _confirm：发 long_shot（逻辑坐标），不发 to_editor
    ov2 = Overlay(base, dpr=2.0)
    ov2.resize(200, 100)
    ov2.set_long_mode(True)
    ov2.sel = QRect(30, 20, 60, 40)
    ov2._mode = "editing"
    got_long, got_editor = [], []
    ov2.long_shot.connect(lambda r: got_long.append(QRect(r)))
    ov2.to_editor.connect(lambda b, sh: got_editor.append(1))
    ov2._confirm()
    ok_p4 = (
        len(got_long) == 1 and not got_editor
        and got_long[0] == QRect(30, 20, 60, 40)
    )
    record("P4 长截图确定发 long_shot 且逻辑坐标不变", ok_p4,
           f"long={len(got_long)} rect={got_long[0] if got_long else None} editor={len(got_editor)}")

    # 过小的选区不应触发拼接
    ov2b = Overlay(base, dpr=2.0)
    ov2b.resize(200, 100)
    ov2b.set_long_mode(True)
    ov2b.sel = QRect(10, 10, 3, 3)
    tiny: list = []
    ov2b.long_shot.connect(lambda r: tiny.append(1))
    ov2b._confirm()
    record("P4b 过小选区不启动拼接", not tiny, f"emitted={len(tiny)}")
    ov2.close(); ov2b.close()

    # P5 普通模式仍走 to_editor（回归）
    ov3 = Overlay(base, dpr=2.0)
    ov3.resize(200, 100)
    ov3.sel = QRect(30, 20, 60, 40)
    ov3._mode = "editing"
    norm_long, norm_editor = [], []
    ov3.long_shot.connect(lambda r: norm_long.append(1))
    ov3.to_editor.connect(lambda b, sh: norm_editor.append(b))
    ov3._confirm()
    ok_p5 = len(norm_editor) == 1 and not norm_long and norm_editor[0].size() == QRect(60, 40, 120, 80).size()
    record("P5 普通截图仍进编辑器（不回归）", ok_p5,
           f"editor={len(norm_editor)} long={len(norm_long)}")
    ov3.close()

    # P6 语言切换后「确定」提示仍用长截图 key
    ov4 = Overlay(base, dpr=2.0)
    ov4.set_long_mode(True)
    i18n.LANG.set_preference("en", persist=False)
    app.processEvents()
    en_tip = ov4.toolbar._actions["确定"].toolTip()
    ok_p6 = en_tip == "Start stitching (Enter)"
    record("P6 语言切换后确定提示仍按长截图文案", ok_p6, f"en={en_tip!r}")
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    ov4.close()

    # P7 局部逻辑选区 → 屏幕物理矩形（原点可为负、DPR 可为分数）
    r1 = snapmod.overlay_rect_to_screen(QRect(30, 20, 60, 40), QPoint(0, 0), 2.0)
    r2 = snapmod.overlay_rect_to_screen(QRect(30, 20, 60, 40), QPoint(-1920, 100), 1.5)
    ok_p7 = (
        (r1.x, r1.y, r1.w, r1.h) == (60, 40, 120, 80)
        and (r2.x, r2.y, r2.w, r2.h) == (-2835, 180, 90, 60)
    )
    record("P7 坐标换算含虚拟屏原点与 DPR", ok_p7,
           f"r1={(r1.x, r1.y, r1.w, r1.h)} r2={(r2.x, r2.y, r2.w, r2.h)}")

    # P8 start_long_capture 走 window + long_mode；busy / overlay 时不再启动
    holder = snapmod.App.__new__(snapmod.App)
    holder.overlay = None
    holder.busy = None
    calls: list = []
    holder._begin_capture = lambda mode, long_mode: calls.append((mode, long_mode))
    holder.start_long_capture()
    holder.overlay = object()
    holder.start_long_capture()
    holder.overlay = None
    holder.busy = object()
    holder.start_long_capture()
    ok_p8 = calls == [("window", True)]
    record("P8 start_long_capture 走 window+长截图且忙时不重入", ok_p8,
           f"calls={calls}")

    # P9 拼接期间不恢复自有窗口，结束后恢复
    holder2 = snapmod.App.__new__(snapmod.App)
    holder2._ocr_busy = True
    holder2.overlay = None
    restored: list = []
    holder2._restore_own_windows = lambda: restored.append(1)
    holder2._close_overlay(restore=False)
    no_restore = (not restored) and (holder2._ocr_busy is False)
    holder2._close_overlay()
    ok_p9 = no_restore and len(restored) == 1
    record("P9 拼接期间保持隐藏、结束统一恢复", ok_p9,
           f"no_restore={no_restore} restored={len(restored)}")

    # P10 App 已连接主窗口信号 / 托盘动作 / 语言刷新覆盖
    src_init = inspect.getsource(snapmod.App.__init__)
    src_retr = inspect.getsource(snapmod.App._retranslate_tray)
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    ok_p10 = (
        "long_capture_requested.connect(self.start_long_capture)" in src_init
        and 'self._tray_actions["long_capture"]' in src_init
        and '("long_capture", "滚动长截图…")' in src_retr
        and "_close_overlay(restore=False)" in src_long
        and "_restore_own_windows()" in src_long
        and "overlay_rect_to_screen(logical_rect, origin, dpr)" in src_long
    )
    record("P10 信号/托盘/坐标/窗口恢复均已接线", ok_p10,
           f"init={src_init.count('long_capture')} retr={src_retr.count('long_capture')}")

    # P11 关于 8 语言简介 + 邮箱，且无旧简介
    old_words = ("模仿微信", "与微信无关", "不涉及任何逆向")
    bad_about = []
    for code in i18n.LANGS:
        html = about_html(code)
        if ("mailto:283096251@qq.com" not in html
                or any(w in html for w in old_words)
                or "滚动" not in html and "Scroll" not in html and "スクロール" not in html
                and "스크롤" not in html and "défilante" not in html
                and "Scroll-" not in html and "Captura larga" not in html
                and "捲動" not in html):
            bad_about.append(code)
    ok_p11 = (
        "一个自制功能强大的Windows桌面截图软件。" in ABOUT_HTML
        and not bad_about
        and not any(w in ABOUT_HTML for w in old_words)
    )
    record("P11 关于 8 语言简介已替换且邮箱保留", ok_p11,
           f"异常语言={bad_about}")

    # P12 帮助 8 语言均为 11 节，且不再描述旧的工具条入口
    bad_help = []
    for code in i18n.LANGS:
        html = help_html(code)
        if (html.count("<h2>") != 12       # v34 贴图 + v52 录屏 + v53 授权
                or "9." not in html
                or "工具条「长截图」" in html):
            bad_help.append(code)
    ok_p12 = HELP_HTML.count("<h2>") == 12 and not bad_help
    record("P12 帮助 8 语言均含独立长截图章节且无旧入口", ok_p12,
           f"异常语言={bad_help} zh_h2={HELP_HTML.count('<h2>')}")

    # P13 集成：_begin_capture 真的给新建的 Overlay 打开长截图模式。
    # 用假抓屏 / 假虚拟屏 / 假托盘，避免依赖真实桌面与系统托盘。
    from unittest.mock import MagicMock

    from PIL import Image

    holder3 = snapmod.App.__new__(snapmod.App)
    holder3.app = app
    holder3.tray = MagicMock()
    holder3.overlay = None
    holder3.busy = None
    holder3.preview = None
    holder3.editor = None
    holder3._help_window = None
    holder3._about_box = None
    holder3._workers = []
    holder3._hidden_windows = []
    holder3._ocr_busy = False
    holder3.save_dir = Path(".")
    holder3._hide_own_windows = lambda: None
    holder3._hide_visible_own_windows = lambda: None
    holder3._restore_own_windows = lambda: None
    holder3.main_window = MagicMock()

    orig_grab = snapmod.snapback.grab_all_screens
    orig_vscreen = snapmod.snapback.virtual_screen
    snapmod.snapback.grab_all_screens = lambda: Image.new("RGB", (200, 100), (30, 60, 90))
    snapmod.snapback.virtual_screen = lambda: snapmod.snapback.ScreenRect(-100, -20, 200, 100)
    try:
        holder3._begin_capture("window", True)
        ov_p13 = holder3.overlay
        ok_p13 = (
            ov_p13 is not None and ov_p13.long_mode
            and ov_p13.capture_mode == "window"
            and ov_p13._window_picker is not None
            and ov_p13._mode == "picking"
            and ov_p13.toolbar._tip_keys.get("action:确定") == "开始滚动拼接 (Enter)"
            and holder3._capture_origin is not None
        )
        record("P13 _begin_capture 长截图模式端到端生效（窗口探测）", ok_p13,
               f"overlay={ov_p13 is not None} long_mode={getattr(ov_p13, 'long_mode', None)} "
               f"mode={getattr(ov_p13, 'capture_mode', None)} "
               f"origin={getattr(holder3, '_capture_origin', None)}")
    finally:
        snapmod.snapback.grab_all_screens = orig_grab
        snapmod.snapback.virtual_screen = orig_vscreen
        if holder3.overlay is not None:
            holder3.overlay.close()
            holder3.overlay = None

    # 恢复语言偏好，避免影响后续 / 真实配置
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()


def test_long_capture_v17() -> None:
    """Stage Q  选窗口式滚动长截图：左键暂停/继续、右键或打勾结束、到底自动结束。"""
    import time
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import snap as snapmod
    import numpy as np
    from PIL import Image
    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QKeyEvent, QMouseEvent
    from PySide6.QtWidgets import QApplication, QPushButton

    from hotkeys import Hotkey
    from i18n_docs import help_html
    from snapui import HELP_HTML, MainWindow, make_icon

    app = QApplication.instance() or QApplication(sys.argv)
    sb = snapmod.snapback

    def press(widget, button, x=50, y=50) -> None:
        ev = QMouseEvent(
            QEvent.MouseButtonPress, QPointF(x, y), QPointF(x, y),
            button, button, Qt.NoModifier,
        )
        widget.mousePressEvent(ev)

    # ---------------- Q1~Q6  ScrollControl 按键边沿与暂停语义 ----------------
    orig_key, orig_pos = sb.is_key_pressed, sb.get_cursor_pos
    state = {"l": False, "r": False, "pos": (9999, 9999)}
    sb.is_key_pressed = lambda vk: state["l"] if vk == sb.VK_LBUTTON else state["r"]
    sb.get_cursor_pos = lambda: state["pos"]
    try:
        c = sb.ScrollControl()
        c.poll()                      # 建立基线
        state["l"] = True; c.poll()  # 上升沿 → 暂停
        paused1 = c.paused
        c.poll()                      # 按住不放，不重复切换
        paused2 = c.paused
        state["l"] = False; c.poll()
        state["l"] = True; c.poll()  # 再按 → 继续
        paused3 = c.paused
        record("Q1 左键按下沿切换暂停/继续且按住不重复触发",
               paused1 and paused2 and not paused3,
               f"pause={paused1} hold={paused2} resume={not paused3}")

        c2 = sb.ScrollControl()
        c2.poll()
        state["r"] = True; c2.poll()
        record("Q2 右键按下沿结束且原因正确",
               c2.should_stop() and c2.stop_reason == "user-right-click",
               f"reason={c2.stop_reason}")
        state["r"] = False

        c3 = sb.ScrollControl()
        c3.request_stop("user-right-click")
        c3.request_stop("other")
        record("Q3 右键结束且 request_stop 幂等",
               c3.should_stop() and c3.stop_reason == "user-right-click",
               f"reason={c3.stop_reason}")

        c4 = sb.ScrollControl(exclude_rect=sb.ScreenRect(0, 0, 100, 100))
        state["pos"], state["l"], state["r"] = (50, 50), False, False
        c4.poll()
        state["l"] = True; c4.poll(); state["l"] = False; c4.poll()
        state["r"] = True; c4.poll(); state["r"] = False
        filtered = (not c4.paused) and (not c4.should_stop())
        state["pos"] = (300, 300)
        state["l"] = True; c4.poll(); state["l"] = False
        record("Q4 点在控制条上不触发暂停/结束，移出后正常生效",
               filtered and c4.paused, f"filtered={filtered} after={c4.paused}")

        state["l"], state["r"], state["pos"] = True, False, (9999, 9999)
        c5 = sb.ScrollControl()
        c5.poll()                     # baseline = 左键仍按住
        ignored = not c5.paused
        state["l"] = False; c5.poll()
        state["l"] = True; c5.poll()
        record("Q5 选窗口时仍按住的左键被忽略，下一次点击才暂停",
               ignored and c5.paused, f"baseline_ignored={ignored} next={c5.paused}")
        state["l"] = False

        c6 = sb.ScrollControl()
        t0 = time.monotonic(); c6.wait_while_paused(); quick = time.monotonic() - t0 < 0.1
        c6._paused = True
        c6.request_stop("user-confirm")
        t0 = time.monotonic(); c6.wait_while_paused(); quick2 = time.monotonic() - t0 < 0.1
        record("Q6 wait_while_paused 未暂停 / 已结束时立即返回", quick and quick2,
               f"quick={quick} stopped={quick2}")
    finally:
        sb.is_key_pressed, sb.get_cursor_pos = orig_key, orig_pos

    # ---------------- Q7~Q8  stitch_scroll 集成（假抓屏 / 假滚轮） ----------------
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}
    frame = np.full((40, 60, 3), 180, dtype=np.uint8)
    holder = {"grabs": 0, "wheels": 0, "before": 0, "after": 0, "paused_grabs": []}
    ctrl = sb.ScrollControl()
    changes: list = []
    ctrl.set_on_change(lambda: changes.append(ctrl.snapshot()))
    ticks = {"n": 0}
    # 每次 poll 读两次按键（左、右）；首轮还额外读两次建立基线
    seq = [
        (False, False),  # baseline
        (True, False),   # 左键按下 → 暂停
        (True, False),   # 按住
        (False, False),  # 松开
        (True, False),   # 再按 → 继续
        (False, False),
        (False, True),   # 右键 → 结束
    ]

    def scripted_key(vk: int) -> bool:
        ticks["n"] += 1
        idx = min((ticks["n"] - 1) // 2, len(seq) - 1)
        return seq[idx][0] if vk == sb.VK_LBUTTON else seq[idx][1]

    def fake_grab(_rect):
        holder["grabs"] += 1
        holder["paused_grabs"].append(ctrl.paused)
        return Image.fromarray(frame)

    def bump_before(): holder["before"] += 1
    def bump_after(): holder["after"] += 1

    try:
        sb.grab_region = fake_grab
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        sb._send_mouse_wheel = lambda n: holder.__setitem__("wheels", holder["wheels"] + 1)
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: None
        sb.is_key_pressed = scripted_key
        img, stats = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 40),
            settle_seconds=0,
            control=ctrl,
            on_before_grab=bump_before,
            on_after_grab=bump_after,
            hide_overlays=False, bottom_guard=0,
        )
        had_pause = any(s[0] and not s[1] for s in changes)   # 真正进入过暂停
        had_resume = any(not s[0] and not s[1] for s in changes)
        ok_q7 = (
            not any(holder["paused_grabs"])       # 抓帧时绝不处于暂停
            and had_pause and had_resume           # 左键暂停 / 再点继续
            and ctrl.should_stop()
            and stats["stop_reason"] == "user-right-click"
            and stats["frames"] == holder["grabs"] >= 1   # 结束后没有多抓一帧
            and holder["wheels"] <= holder["grabs"]
            and holder["before"] == holder["after"] == holder["grabs"]
            and img.height >= 40
        )
        record("Q7 暂停期间不抓帧、左键继续、右键结束且隐藏钩子成对调用", ok_q7,
               f"grabs={holder['grabs']} wheels={holder['wheels']} "
               f"before={holder['before']} after={holder['after']} "
               f"pause={had_pause} resume={had_resume} "
               f"reason={stats['stop_reason']} paused_grabs={holder['paused_grabs']}")

        # Q8 滚到底：新增行连续 3 帧都几乎为 0 才判到底（v19 抗误判）
        holder.update(grabs=0, wheels=0, before=0, after=0)
        sb.find_vertical_overlap = lambda a, b, **kw: (max(0, a.shape[0] - 10), 0.99)
        img2, stats2 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 40),
            settle_seconds=0,
            on_before_grab=bump_before,
            on_after_grab=bump_after,
            hide_overlays=False, bottom_guard=0,
        )
        ok_q8 = (
            stats2["stop_reason"] == "reached-bottom"
            and holder["grabs"] == 5          # 首帧 + 3 帧确认 + 1 次大步长复核
            and holder["before"] == holder["after"] == 5
            and img2.height == 40
            and stats2["retries"] == 3
        )
        record("Q8 滚到底自动结束且抓帧钩子成对调用", ok_q8,
               f"reason={stats2['stop_reason']} grabs={holder['grabs']} "
               f"hooks={holder['before']}/{holder['after']}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)
        sb.is_key_pressed = orig_key

    # ---------------- Q9~Q10  控制条几何 ----------------
    screen = QRect(0, 0, 1920, 1080)
    sel = QRect(300, 200, 800, 600)
    pos = snapmod.place_bar_outside(sel, screen, 510, 72)
    ok_place = (
        pos is not None and screen.contains(pos) and not pos.intersects(sel)
    )
    full = snapmod.place_bar_outside(QRect(0, 0, 1920, 1080), screen, 510, 72) is None
    neg_screen = QRect(-1920, 0, 3840, 1080)
    neg_sel = QRect(-1800, 100, 1600, 800)
    pos2 = snapmod.place_bar_outside(neg_sel, neg_screen, 510, 72)
    ok_neg = pos2 is not None and neg_screen.contains(pos2) and not pos2.intersects(neg_sel)
    record("Q9 控制条避开窗口、全屏返回 None、负原点多显示器可用",
           ok_place and full and ok_neg,
           f"normal={ok_place} fullscreen_no_place={full} negative_origin={ok_neg}")

    bar_q = snapmod.BusyBar()
    bar_q.move(100, 50)
    br = snapmod.bar_screen_rect(bar_q, 2.0)
    ok_q10 = (br.x, br.y, br.w, br.h) == (200, 100, 800, 144)
    record("Q10 bar_screen_rect 按 DPR 换算物理矩形", ok_q10,
           f"{(br.x, br.y, br.w, br.h)}")

    # ---------------- Q11~Q12  Overlay 选窗口即启动 ----------------
    base = make_image(400, 200)
    picker = lambda p: (QRect(20, 20, 120, 80), "测试窗口")
    ov_q = Overlay(base, dpr=1.0)
    ov_q.resize(400, 200)
    ov_q.set_long_mode(True, picker)
    mode_ok = (
        ov_q.long_mode and ov_q.capture_mode == "window"
        and ov_q._mode == "picking" and ov_q._window_picker is not None
    )
    got_q, got_editor_q = [], []
    ov_q.long_shot.connect(lambda r: got_q.append(QRect(r)))
    ov_q.to_editor.connect(lambda b, sh: got_editor_q.append(1))
    press(ov_q, Qt.LeftButton, 50, 50)
    ok_q11 = (
        mode_ok and len(got_q) == 1 and got_q[0] == QRect(20, 20, 120, 80)
        and not got_editor_q and ov_q.sel is None and ov_q._mode == "picking"
    )
    record("Q11 单击窗口直接发 long_shot 且不进编辑态", ok_q11,
           f"mode={ov_q.capture_mode} long={len(got_q)} "
           f"rect={got_q[0] if got_q else None} editor={len(got_editor_q)}")

    ov_q2 = Overlay(base, dpr=1.0)
    ov_q2.resize(400, 200)
    ov_q2.set_long_mode(True, picker)
    ov_q2._hover_rect = QRect(30, 30, 100, 70)
    enter_got, cancelled = [], []
    ov_q2.long_shot.connect(lambda r: enter_got.append(QRect(r)))
    ov_q2.cancelled.connect(lambda: cancelled.append(1))
    ov_q2.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.NoModifier))
    ov_q3 = Overlay(base, dpr=1.0)
    ov_q3.resize(400, 200)
    ov_q3.set_long_mode(True, picker)
    cancelled3 = []
    ov_q3.cancelled.connect(lambda: cancelled3.append(1))
    press(ov_q3, Qt.RightButton)
    record("Q12 Enter 直接启动、右键取消",
           len(enter_got) == 1 and len(cancelled) == 0 and len(cancelled3) == 1,
           f"enter={len(enter_got)} right_cancel={len(cancelled3)}")

    # ---------------- Q13  客户区取窗口 ----------------
    holder_app = snapmod.App.__new__(snapmod.App)
    ov_pick = Overlay(base, dpr=1.0)
    ov_pick.resize(400, 200)
    ov_pick.move(-100, -20)
    holder_app.overlay = ov_pick
    orig_win = sb.window_rect_at
    sb.window_rect_at = lambda x, y: sb.WindowInfo(
        sb.ScreenRect(0, 0, 400, 300), "T", 1,
        sb.ScreenRect(10, 30, 380, 260),
    )
    try:
        full_q = holder_app._pick_window(QPoint(50, 50))
        client_q = holder_app._pick_window(QPoint(50, 50), client=True)
    finally:
        sb.window_rect_at = orig_win
    ok_q13 = (
        full_q is not None and client_q is not None
        and client_q[0] != full_q[0]
        and client_q[0].x() > full_q[0].x()
        and client_q[0].width() < full_q[0].width()
    )
    record("Q13 _pick_window(client=True) 用客户区而非完整边框", ok_q13,
           f"full={full_q[0] if full_q else None} client={client_q[0] if client_q else None}")

    # ---------------- Q14  BusyBar 控制条 ----------------
    no_btn = (not hasattr(bar_q, "finish_btn")
              and not hasattr(bar_q, "finish_clicked"))
    hint_ok = ("右键" in bar_q.hint.text() and "Esc" in bar_q.hint.text())
    bar_q.set_paused(True)
    paused_text = "暂停" in bar_q.title.text()
    bar_q.set_paused(False)
    running_text = "正在" in bar_q.title.text()
    bar_q.update_text(3, 2400)
    detail_ok = "3" in bar_q.detail.text() and "2400" in bar_q.detail.text()
    bad_lang_q = []
    for code in i18n.LANGS:
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        if not (bar_q.hint.text() and bar_q.title.text()):
            bad_lang_q.append(code)
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    record("Q14 控制条无确定键、暂停状态、帧数、8 语言即时刷新",
           no_btn and hint_ok and paused_text and running_text and detail_ok and not bad_lang_q,
           f"no_btn={no_btn} hint={hint_ok} paused={paused_text} running={running_text} "
           f"detail={detail_ok} bad_lang={bad_lang_q}")

    # ---------------- Q15  8 语言帮助 / 词条 ----------------
    keywords = ("左键", "左鍵", "left-click", "左クリック", "왼쪽 클릭",
                "clic gauche", "Linksklick", "clic izquierdo")
    stale = ("工具条「长截图」", "Drag to select", "按住鼠标左键框选",
             "按住滑鼠左鍵框選", "Faites glisser pour choisir",
             "Mit Ziehen den scrollenden", "Arrastre para elegir")
    bad_help_q = []
    for code in i18n.LANGS:
        h = help_html(code) if code != "zh_CN" else HELP_HTML
        if (h.count("<h2>") != 12          # v34 贴图 + v52 录屏 + v53 授权
                or not any(k in h for k in keywords)
                or any(s in h for s in stale)):
            bad_help_q.append(code)
    new_keys = (
        "点击窗口后自动滚动拼接成长图",
        "单击选择要截长屏的窗口，自动向下滚屏    右键 / Esc 取消",
        "已暂停 · 左键继续", "已拼 {frames} 帧 · {height}px",
        "左键暂停 / 继续 · 右键或 Esc 结束 · 滚到底自动结束",
        "已滚动到底，长截图自动结束",
    )
    keys_ok = all(len(i18n.ROWS.get(k, ())) == 8 for k in new_keys)
    record("Q15 8 语言帮助描述新流程、无旧入口且新词条齐全",
           not bad_help_q and keys_ok,
           f"bad_help={bad_help_q} keys_ok={keys_ok}")

    # ---------------- Q16  Worker 接线 ----------------
    import inspect
    w = snapmod.StitchWorker(sb.ScreenRect(0, 0, 10, 10))
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    ok_q16 = (
        isinstance(w.control, sb.ScrollControl)
        and hasattr(w, "state_changed") and w.before_grab is None
        and "set_exclude_rect" in src_long
        and "make_bar_hook" in src_long
        and "place_bar_outside" in src_long
        and "finish_clicked" not in src_long
    )
    record("Q16 Worker 带控制器且隐藏钩子已接线、无确定按钮", ok_q16,
           f"control={type(w.control).__name__} hooks={w.before_grab is None}")

    # ---------------- Q17  主窗口副标题 ----------------
    with TemporaryDirectory(prefix="snaptool-q-") as tmp:
        mw_q = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp))
        b_long_q = mw_q.findChild(QPushButton, "long")
        zh_ok = (b_long_q is not None and "滚动" in b_long_q.text()
                 and "自动滚屏" in mw_q._panel._b_long.desc_label.text())
        i18n.LANG.set_preference("en", persist=False)
        app.processEvents()
        en_ok = (b_long_q is not None and b_long_q.text() == "Scrolling Capture…"
                 and "auto-scroll" in mw_q._panel._b_long.desc_label.text())
        i18n.LANG.set_preference("zh_CN", persist=False)
        app.processEvents()
        mw_q.close()
    record("Q17 主窗口长截图入口文案（标题+副标题）随语言刷新", zh_ok and en_ok,
           f"zh={zh_ok} en={en_ok}")

    for wgt in (ov_q, ov_q2, ov_q3, ov_pick, bar_q):
        wgt.close()
        wgt.deleteLater()
    app.processEvents()


def test_mosaic_style_panel() -> None:
    """Stage R：马赛克工具 / 马赛克标注都不弹样式面板，普通标注不回归。"""
    app = QApplication.instance()
    base = make_image(400, 300)

    def shown(panel) -> bool:
        # 离屏下父窗口未必可见，isVisible() 会连带返回 False；
        # isHidden() 只反映显式 show/hide，正好用来断言「弹出意图」。
        return not panel.isHidden()

    mos = Shape(kind="mosaic", rect=QRect(20, 20, 80, 60))
    rect = Shape(kind="rect", rect=QRect(120, 20, 80, 60))

    cv = Canvas(base, [], None)
    ov = Overlay(base, dpr=1.0)
    ov.sel = QRect(10, 10, 300, 200)

    # R1 允许判定：默认允许；马赛克工具 / 选中马赛克不允许；其它标注允许
    ok_r1 = cv._style_panel_allowed() and ov._style_panel_allowed()
    cv._set_tool("mosaic")
    ov._set_tool("mosaic")
    ok_r1 &= not cv._style_panel_allowed() and not ov._style_panel_allowed()
    cv._set_tool("select")
    ov._set_tool("select")
    cv._selected = ov._selected = mos
    ok_r1 &= not cv._style_panel_allowed() and not ov._style_panel_allowed()
    cv._selected = ov._selected = rect
    ok_r1 &= cv._style_panel_allowed() and ov._style_panel_allowed()
    record("R1 马赛克工具/标注被样式面板过滤，普通标注保留", ok_r1,
           f"canvas={cv._style_panel_allowed()} overlay={ov._style_panel_allowed()}")

    # R2 窗口编辑器：画完马赛克自动选中不弹，普通标注仍自动弹出
    cv._selected = None
    cv._on_select_changed()
    cv._selected = mos
    cv._on_select_changed()
    mos_hidden = cv.style_panel.isHidden()
    cv._selected = rect
    cv._on_select_changed()
    rect_shown = shown(cv.style_panel)
    record("R2 Canvas 马赛克自动选中不弹面板、矩形仍弹出", mos_hidden and rect_shown,
           f"mosaic_hidden={mos_hidden} rect_shown={rect_shown}")

    # R3 遮罩编辑器：同样的行为
    ov._selected = mos
    ov._on_select_changed()
    ov_mos_hidden = ov.style_panel.isHidden()
    ov._selected = rect
    ov._on_select_changed()
    ov_rect_shown = shown(ov.style_panel)
    record("R3 Overlay 马赛克自动选中不弹面板、矩形仍弹出",
           ov_mos_hidden and ov_rect_shown,
           f"mosaic_hidden={ov_mos_hidden} rect_shown={ov_rect_shown}")

    # R4 切到马赛克工具立刻收起已开面板；手动打开（菜单 / 工具条）也被拦住
    before = shown(cv.style_panel) and shown(ov.style_panel)
    cv._set_tool("mosaic")
    ov._set_tool("mosaic")
    after_tool = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._toggle_style_panel()
    ov._toggle_style_panel()
    after_toggle = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._selected = ov._selected = mos
    cv._set_tool("select")
    ov._set_tool("select")
    cv._toggle_style_panel()
    ov._toggle_style_panel()
    after_sel = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    record("R4 切工具收起面板 + 手动入口也被拦截",
           before and after_tool and after_toggle and after_sel,
           f"before={before} tool={after_tool} toggle={after_toggle} selected={after_sel}")

    # R5 取字结束恢复编辑态时，不会把面板重新弹回马赛克上
    cv._selected = ov._selected = mos
    cv._hide_ocr_panel()
    ov.hide_ocr_panel()
    hidden_mos = cv.style_panel.isHidden() and ov.style_panel.isHidden()
    cv._selected = ov._selected = rect
    cv._hide_ocr_panel()
    ov.hide_ocr_panel()
    shown_rect = shown(cv.style_panel) and shown(ov.style_panel)
    record("R5 OCR 恢复时马赛克不弹、普通标注仍弹", hidden_mos and shown_rect,
           f"mosaic_hidden={hidden_mos} rect_shown={shown_rect}")

    cv.close()
    ov.close()
    cv.deleteLater()
    ov.deleteLater()
    app.processEvents()


def test_v19_features() -> None:
    """Stage S：长截图抗中断 / 透明色与填充 alpha / 画布视图放缩。"""
    import numpy as np
    from PIL import Image

    import i18n
    import snap as snapmod
    import snapback as sb
    from snapeditor import StylePanel, _text_edit_color, draw_shape

    app = QApplication.instance()

    # ---------------- S1~S4 / S6  拼接抗中断（假抓屏、假滚轮） ----------------
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}

    def run(finder, *, frame_h: int = 200, max_frames: int = 5):
        frame = np.full((frame_h, 60, 3), 120, dtype=np.uint8)
        h = {"grabs": 0, "wheels": 0, "cursor": 0}

        def fake_grab(_rect):
            h["grabs"] += 1
            return Image.fromarray(frame)

        sb.grab_region = fake_grab
        sb.find_vertical_overlap = finder
        sb._send_mouse_wheel = lambda n: h.__setitem__("wheels", h["wheels"] + 1)
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: h.__setitem__("cursor", h["cursor"] + 1)
        img, stats = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, frame_h),
            settle_seconds=0, max_frames=max_frames,
            hide_overlays=False, bottom_guard=0,
        )
        return img, stats, h

    try:
        # S1 单帧低新增 → 重试确认，不会立刻 reached-bottom
        c1 = {"n": 0}

        def finder1(a, b, **kw):
            c1["n"] += 1
            return (a.shape[0] - (10 if c1["n"] == 1 else 100), 0.99)

        img1, st1, h1 = run(finder1, max_frames=5)
        ok_s1 = (st1["stop_reason"] != "reached-bottom" and st1["retries"] >= 1
                 and img1.height > 200 and st1["frames"] >= 4)
        record("S1 单帧几乎没动不会误判到底", ok_s1,
               f"reason={st1['stop_reason']} retries={st1['retries']} height={img1.height}")

        # S2 匹配失败先重试再继续
        c2 = {"n": 0}

        def finder2(a, b, **kw):
            c2["n"] += 1
            if c2["n"] <= 2:
                return (0, 0.1)
            return (a.shape[0] - 100, 0.99)

        img2, st2, h2 = run(finder2, max_frames=6)
        ok_s2 = (st2["retries"] == 2 and img2.height > 200
                 and st2["stop_reason"] not in ("match-failed", "no-overlap"))
        record("S2 匹配失败重试后继续拼接", ok_s2,
               f"reason={st2['stop_reason']} retries={st2['retries']} height={img2.height}")

        # S3 匹配失败时先分清「页面没动」和「页面在动但对不上」（v46）
        #   a) 画面完全没变 → 判到底，不无限重试
        img3, st3, h3 = run(lambda a, b, **kw: (0, 0.1), max_frames=8)
        ok_s3a = st3["stop_reason"] == "reached-bottom" and st3["degraded"] == 0
        #   b) 画面一直在变（弹窗 / 视频 / 整屏吸附）→ 降级继续，绝不中断
        rng3 = np.random.default_rng(3)
        sb.grab_region = lambda _r: Image.fromarray(
            rng3.integers(0, 255, (200, 60, 3), dtype=np.uint8)
        )
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.1)
        _, st3b = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 60, 200), settle_seconds=0, max_frames=6,
            hide_overlays=False, bottom_guard=0,
        )
        ok_s3b = (
            st3b["stop_reason"] == "max-frames"      # 跑满帧数而不是中途断掉
            and st3b["degraded"] >= 1
            and st3b["stop_reason"] not in ("match-failed", "no-overlap")
        )
        record("S3 失配时区分「没动→到底」与「在动→降级继续」",
               ok_s3a and ok_s3b,
               f"still={st3['stop_reason']} moving={st3b['stop_reason']} "
               f"degraded={st3b['degraded']}")

        # S4 一次滚过头（重叠只剩 20 行）→ 自适应减小步长
        img4, st4, h4 = run(lambda a, b, **kw: (a.shape[0] - 20, 0.99),
                            frame_h=200, max_frames=4)
        ok_s4 = abs(st4["notches"]) < 3 and st4["stop_reason"] == "max-frames"
        record("S4 自适应减小滚轮步长", ok_s4,
               f"notches={st4['notches']} reason={st4['stop_reason']}")

        # S6 v51：恢复 v48 每帧锁定光标，保证滚轮发给目标窗口
        ok_s6 = h4["cursor"] >= h4["wheels"] >= 1
        record("S6 每帧滚轮前重新锁定光标、滚轮正常发出", ok_s6,
               f"cursor={h4['cursor']} wheels={h4['wheels']}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)

    # S5 模板偏移：frame[20:60] 对应 acc[120:160]，应换算出 frame 第 0 行 = acc 第 100 行
    rng = np.random.default_rng(7)
    acc = rng.integers(0, 256, (300, 60, 3), dtype=np.uint8)
    # v20：重叠区（frame 前 200 行）必须与 canvas 尾部一致，真实拼接里
    # 这两段本来就是同一块页面内容；后半段才是本次滚动新进画面的内容。
    fr = np.vstack([acc[100:300], rng.integers(0, 256, (120, 60, 3), dtype=np.uint8)])
    top5, score5 = sb.find_vertical_overlap(
        acc, fr, search_rows=300, template_rows=40, template_offset=20
    )
    ok_s5 = abs(top5 - 100) <= 2 and score5 > 0.9
    record("S5 模板偏移换算回 frame 第 0 行", ok_s5,
           f"top={top5} score={score5:.3f}")

    # S7 控制条显示匹配分数
    bar_s = snapmod.BusyBar()
    bar_s.update_text(3, 2400, 0.93)
    ok_s7 = "0.93" in bar_s.detail.text() and "3" in bar_s.detail.text()
    record("S7 控制条显示最近匹配分数", ok_s7, bar_s.detail.text())
    bar_s.close()
    bar_s.deleteLater()

    # ---------------- S8~S11  透明色 / 填充透明度 ----------------
    def draw_rect(color: QColor) -> QColor:
        img = QImage(100, 60, QImage.Format_ARGB32_Premultiplied)
        img.fill(QColor(255, 255, 255))
        p = QPainter(img)
        s = Shape(kind="rect")
        s.rect, s.color, s.width = QRect(20, 10, 50, 30), color, 3
        draw_shape(p, s, img, 1.0)
        p.end()
        return img.pixelColor(20, 25)

    clear = draw_rect(QColor("#00000000"))
    red = draw_rect(QColor("#ff0000"))
    ok_s8 = (clear.red() == 255 and clear.green() == 255 and clear.blue() == 255
             and red.red() > 200 and red.green() < 80)
    record("S8 透明线条不产生边框像素", ok_s8,
           f"transparent=({clear.red()},{clear.green()},{clear.blue()}) "
           f"red=({red.red()},{red.green()},{red.blue()})")

    sp_s = StylePanel(show_pen_arrows=True)
    defaults_s = {
        "color": QColor("#ff0000"), "width": 3, "line_style": "solid",
        "font_size": 18, "bg_color": None,
        "pen_arrow_start": False, "pen_arrow_end": False,
    }
    sp_s.set_state(Shape(kind="text", text="x", pos=QPoint(0, 0)), defaults_s)
    hidden_text = sp_s._transparent_btn.isHidden()
    sp_s.set_state(Shape(kind="rect", rect=QRect(0, 0, 10, 10)), defaults_s)
    ok_s9 = hidden_text and not sp_s._transparent_btn.isHidden()
    record("S9 文字隐藏透明色块、封闭图形显示", ok_s9,
           f"text_hidden={hidden_text} rect_hidden={sp_s._transparent_btn.isHidden()}")

    got_s: list = []
    sp_s.style_changed.connect(lambda d: got_s.append(d))
    sp_s.set_state(Shape(kind="rect", rect=QRect(0, 0, 10, 10),
                         fill_color=QColor("#40ff0000")), defaults_s)
    back_alpha = sp_s._fill_alpha_slider.value()
    sp_s._fill_alpha_slider.setValue(80)
    emitted = got_s[-1] if got_s else {}
    ok_s10 = back_alpha == 25 and emitted.get("fill_color") == "#ccff0000"
    record("S10 填充透明度回填与修改", ok_s10,
           f"back={back_alpha} emitted={emitted}")
    sp_s.close()
    sp_s.deleteLater()

    ok_s11 = (_text_edit_color(QColor("#00000000")) == "#ffffff"
              and _text_edit_color(QColor("#ff0000")) == "#ff0000")
    record("S11 文字编辑框对透明色兜底", ok_s11,
           _text_edit_color(QColor("#00000000")))

    # ---------------- S12~S15  画布视图放缩 ----------------
    cv_s = Canvas(make_image(1600, 900), [], None)
    cv_s.resize(1000, 680)
    cv_s._fit()
    anchor = QPoint(300, 250)
    before = cv_s._to_image(anchor)
    cv_s._set_view_scale(cv_s.view_scale * 2, anchor)
    composed = cv_s.compose()
    ok_s12 = (cv_s._to_image(anchor) == before
              and composed.width() == 1600 and composed.height() == 900)
    record("S12 锚点放缩且导出保持全分辨率", ok_s12,
           f"anchor={before.x()},{before.y()} -> {cv_s._to_image(anchor).x()},"
           f"{cv_s._to_image(anchor).y()} export={composed.width()}x{composed.height()}")

    ed_s = EditorWindow(make_image(160, 90), [], None)
    acts = [ed_s._actions[f"view{i}"] for i in range(4)]  # v39：视图下拉按钮的动作
    ok_menu = (len(acts) == 4 and all(a.text() for a in acts)
               and all(not a.shortcut().isEmpty() for a in acts))
    bad_lang_s = []
    for code in i18n.LANGS:
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        if not all(a.text() for a in acts):
            bad_lang_s.append(code)
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    ok_s13 = ok_menu and not bad_lang_s and "%" in ed_s.statusBar().currentMessage()
    record("S13 视图菜单 4 项 + 快捷键 + 8 语言 + 状态栏", ok_s13,
           f"menu={ok_menu} bad_lang={bad_lang_s} status={ed_s.statusBar().currentMessage()}")

    cv_e = ed_s.canvas
    s0 = cv_e.view_scale
    cv_e.zoom_in()
    s1 = cv_e.view_scale
    cv_e.zoom_out()
    s2 = cv_e.view_scale
    cv_e.zoom_actual()
    s3 = cv_e.view_scale
    cv_e.zoom_fit()
    s4 = cv_e.view_scale
    ok_s14 = (s1 > s0 and abs(s2 - s0) < 1e-6
              and abs(s3 - 1.0) < 1e-6 and abs(s4 - s0) < 1e-6)
    record("S14 放大/缩小/1:1/适应窗口倍率正确", ok_s14,
           f"{s0:.3f} -> {s1:.3f} -> {s2:.3f} -> {s3:.3f} -> {s4:.3f}")

    cv_e.zoom_in()
    cv_e.zoom_in()
    old_off = (cv_e.off_x, cv_e.off_y)
    p0 = QPoint(400, 300)
    cv_e.mousePressEvent(QMouseEvent(
        QEvent.MouseButtonPress, p0, p0, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    p1 = QPoint(460, 330)
    cv_e.mouseMoveEvent(QMouseEvent(
        QEvent.MouseMove, p1, p1, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    moved = (cv_e.off_x, cv_e.off_y) != old_off
    scale_kept = abs(cv_e.view_scale - s1 * 1.25) < 1e-6
    cv_e.mouseReleaseEvent(QMouseEvent(
        QEvent.MouseButtonRelease, p1, p1, Qt.MiddleButton, Qt.MiddleButton, Qt.NoModifier))
    ok_s15 = moved and scale_kept and cv_e._mode == "idle"
    record("S15 中键平移不改变显示比例", ok_s15,
           f"moved={moved} scale={cv_e.view_scale:.3f} mode={cv_e._mode}")

    for w in (cv_s, ed_s):
        w.close()
        w.deleteLater()
    app.processEvents()


def test_v20_long_capture_quality() -> None:
    """Stage T：长截图画质 —— 浮层清理 / 安全光标 / 抗干扰对齐。"""
    import numpy as np
    from PIL import Image

    import snapback as sb

    capture = sb.ScreenRect(100, 100, 1200, 800)

    # ---------------- T1~T2  浮层判定与非 Windows 降级 ----------------
    ime = sb.ScreenRect(1100, 700, 160, 40)
    main_win = sb.ScreenRect(100, 100, 1200, 800)
    away = sb.ScreenRect(3000, 3000, 120, 40)
    huge = sb.ScreenRect(100, 100, 1000, 700)
    core = "Windows.UI.Core.CoreWindow"
    ok_t1 = (
        sb._is_floating_overlay(capture, ime, core, "", "textinputhost.exe", 111, 999)
        and sb._is_floating_overlay(capture, ime, "tooltips_class32", "", "chrome.exe", 112, 999)
        and sb._is_floating_overlay(capture, ime, "X", "输入法候选", "sogouimebroker.exe", 113, 999)
        and sb._is_floating_overlay(capture, ime, "WeirdClass", "", "vendor.exe", 117, 999, sb.WS_EX_TOOLWINDOW)
        and not sb._is_floating_overlay(capture, ime, "OrdinaryWindow", "note", "app.exe", 118, 999, 0)
        and not sb._is_floating_overlay(capture, main_win, "Chrome_WidgetWin_1", "Bing", "chrome.exe", 114, 999)
        and not sb._is_floating_overlay(capture, away, core, "", "textinputhost.exe", 115, 999)
        and not sb._is_floating_overlay(capture, huge, core, "", "textinputhost.exe", 116, 999)
        and not sb._is_floating_overlay(capture, ime, core, "", "textinputhost.exe", 999, 999)
    )
    record("T1 只隐藏与选区相交的小浮层，主窗口/窗口外/本进程都排除", ok_t1,
           "ime/tooltip/toolwindow hit; main/away/huge/own excluded")

    orig_u32 = sb.user32
    try:
        sb.user32 = None
        no_win = sb.find_floating_overlays(capture) == []
        sb.hide_floating_overlays([1])
        sb.restore_floating_overlays([1])
    finally:
        sb.user32 = orig_u32
    record("T2 非 Windows 环境浮层处理静默降级", no_win, f"find={no_win}")

    # ---------------- T3~T4  隐藏/恢复、底部安全行、右侧光标 ----------------
    names = (
        "grab_region", "find_vertical_overlap", "_send_mouse_wheel",
        "get_cursor_pos", "set_cursor_pos", "find_floating_overlays",
        "hide_floating_overlays", "restore_floating_overlays",
    )
    orig = {n: getattr(sb, n) for n in names}
    seen: dict = {"hide": 0, "restore": 0, "rects": [], "cursor": []}
    blank = np.full((200, 60, 3), 120, dtype=np.uint8)

    try:
        sb.find_floating_overlays = lambda r: [101, 102]
        sb.hide_floating_overlays = lambda hs: seen.__setitem__("hide", seen["hide"] + 1)
        sb.restore_floating_overlays = lambda hs: seen.__setitem__(
            "restore", seen["restore"] + 1
        )
        sb.find_vertical_overlap = lambda a, b, **kw: (max(0, a.shape[0] - 60), 0.99)
        sb._send_mouse_wheel = lambda n: None
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: seen["cursor"].append((x, y))

        def fake_grab(r):
            seen["rects"].append(r)
            return Image.fromarray(blank)

        sb.grab_region = fake_grab
        img3, st3 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=2,
            hide_overlays=True, bottom_guard=24,
        )
        ok_t3 = (
            seen["hide"] >= 3 and seen["restore"] == 1
            and st3["overlays_hidden"] == 2
            and "align_diff" in st3 and "bottom_guard" in st3
        )
        record("T3 浮层每帧压住、结束恢复且统计字段齐全", ok_t3,
               f"hide={seen['hide']} restore={seen['restore']} stats={sorted(st3)}")

        # 抓帧抛异常时也必须恢复，否则输入法工具条会一直消失
        def boom(_r):
            raise RuntimeError("grab failed")

        sb.grab_region = boom
        try:
            sb.stitch_scroll(
                sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=1,
                hide_overlays=True, bottom_guard=0,
            )
        except RuntimeError:
            pass
        ok_t4 = seen["restore"] == 2
        record("T4 抓帧异常时浮层仍被恢复", ok_t4,
               f"restore={seen['restore']}")

        sb.grab_region = fake_grab
        seen["rects"].clear()
        seen["cursor"].clear()
        img5, st5 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=2,
            hide_overlays=False, bottom_guard=24,
        )
        guarded = [r for r in seen["rects"] if r.h == 216]
        # v51：恢复 v48——滚轮前把光标锁到右侧滚动条，结束写回起点
        ok_t5 = (
            len(guarded) == len(seen["rects"]) >= 1
            and st5["bottom_guard"] == 24
            and len(seen["cursor"]) >= 1
            and st5["cursor_restored"]
        )
        record("T5 捕获区底部预留安全行、光标锁右侧滚动条",
               ok_t5, f"rects={[r.h for r in seen['rects']]} "
                      f"set_cursor_calls={len(seen['cursor'])}")

        # T11 到底补尾：正常帧都用缩短的捕获区，最后一帧用完整 rect
        # v46：用 top=0（内容完全贴在画布末尾＝这一帧没滚动）来表达「到底」；
        # 旧断言用的 a.h-10 实际是「重叠 10 行」，语义上属于「几乎滚了整屏」。
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        seen["rects"].clear()
        img11, st11 = sb.stitch_scroll(
            sb.ScreenRect(0, 0, 600, 240), settle_seconds=0, max_frames=6,
            hide_overlays=False, bottom_guard=24,
        )
        ok_t11 = (
            st11["stop_reason"] == "reached-bottom"
            and seen["rects"][-1].h == 240
            and any(r.h == 216 for r in seen["rects"][:-1])
        )
        record("T11 滚到底后补抓完整画面，长图不缺尾", ok_t11,
               f"reason={st11['stop_reason']} rects={[r.h for r in seen['rects']]}")
    finally:
        for n, fn in orig.items():
            setattr(sb, n, fn)

    # ---------------- T6~T9  抗浮层对齐 ----------------
    rng = np.random.default_rng(3)
    page = rng.integers(0, 256, (500, 80, 3), dtype=np.uint8)

    def make_case(with_fake_peak: bool):
        acc = page[:300].copy()
        fr = np.vstack([
            page[200:300], rng.integers(0, 256, (100, 80, 3), dtype=np.uint8)
        ])
        if with_fake_peak:
            acc[60:100] = fr[30:70].copy()   # 相关系数更高但整体错位
        # 每帧固定在屏幕右下 / 左下的浮层（输入法工具条 / URL 提示条）
        white = np.full((18, 26, 3), 255, dtype=np.uint8)
        blue = np.full((14, 50, 3), 200, dtype=np.uint8)
        fr[-18:, -26:] = white
        fr[-14:, 0:50] = blue
        acc[-18:, -26:] = white
        acc[-14:, 0:50] = blue
        return acc, fr

    acc6, fr6 = make_case(False)
    top6, score6 = sb.find_vertical_overlap(
        acc6, fr6, search_rows=300, template_rows=40, template_offset=30
    )
    record("T6 带固定浮层仍能精确对齐（top≈200）",
           abs(top6 - 200) <= 2 and score6 > 0.9,
           f"top={top6} score={score6:.3f}")

    acc7, fr7 = make_case(True)
    top7, score7 = sb.find_vertical_overlap(
        acc7, fr7, search_rows=300, template_rows=40, template_offset=30
    )
    record("T7 假相关峰值被重叠区一致性验证纠正",
           abs(top7 - 200) <= 2 and score7 > 0.9,
           f"top={top7} score={score7:.3f}")

    d_ok = sb.overlap_row_diff(acc7, fr7, 200)
    d_bad = sb.overlap_row_diff(acc7, fr7, 197)
    record("T8 重叠区行差能分辨正确对齐与 3px 错位",
           d_ok < 5 and d_bad > d_ok + 5,
           f"correct={d_ok:.1f} shifted={d_bad:.1f}")

    same = np.zeros((100, 20, 3), dtype=np.uint8)
    record("T9 到底时重叠不足 8 行不误伤匹配分数",
           sb.overlap_row_diff(same, same, 95) == 0.0,
           f"diff={sb.overlap_row_diff(same, same, 95)}")

    # ---------------- T10  版本记录 ----------------
    from pathlib import Path
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    record("T10 README 已记录 v20 画质修复", "v20" in readme and "输入法" in readme,
           f"v20={'v20' in readme} ime={'输入法' in readme}")


def test_v21_shape_corner_resize() -> None:
    """Stage U：矩形 / 椭圆四角拖柄（Overlay + 窗口编辑器 + 放缩）。"""
    from pathlib import Path

    from PySide6.QtGui import QPixmap

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        SHAPE_MIN_SIZE,
        shape_corner_cursor,
        shape_corner_points,
        shape_hit_corner,
        shape_resize_rect,
    )

    P, M, R = (
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.MouseButtonRelease,
    )

    def overlay_event(typ, p: QPoint) -> QMouseEvent:
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    r = QRect(10, 20, 100, 60)
    pts = dict(shape_corner_points(r))

    # ---------------- U1~U5  纯几何函数 ----------------
    ok_u1 = (
        pts["nw"] == QPoint(10, 20) and pts["ne"] == QPoint(109, 20)
        and pts["se"] == QPoint(109, 79) and pts["sw"] == QPoint(10, 79)
        and len(shape_corner_points(r)) == 4
    )
    record("U1 四角点坐标与顺序正确（nw/ne/se/sw）", ok_u1,
           f"pts={[(k, v.x(), v.y()) for k, v in pts.items()]}")

    ok_u2 = (
        all(shape_hit_corner(r, p) == k for k, p in pts.items())
        and shape_hit_corner(r, QPoint(60, 50)) == ""
        and shape_hit_corner(r, QPoint(109 + 20, 79)) == ""
        and shape_hit_corner(QRect(), QPoint(10, 20)) == ""
    )
    record("U2 四角命中、中心与半径外不命中、空矩形不命中", ok_u2)

    a = shape_resize_rect(r, "se", QPoint(200, 150))
    b = shape_resize_rect(r, "nw", QPoint(0, 0))
    c = shape_resize_rect(r, "ne", QPoint(200, 0))
    d = shape_resize_rect(r, "sw", QPoint(0, 150))
    ok_u3 = (
        (a.left(), a.top(), a.right(), a.bottom()) == (10, 20, 200, 150)
        and (b.left(), b.top(), b.right(), b.bottom()) == (0, 0, 109, 79)
        and (c.left(), c.top(), c.right(), c.bottom()) == (10, 0, 200, 79)
        and (d.left(), d.top(), d.right(), d.bottom()) == (0, 20, 109, 150)
    )
    record("U3 拖任一角时对角精确固定，翻转不偏移 1px", ok_u3,
           f"se={a} nw={b} ne={c} sw={d}")

    tiny = shape_resize_rect(r, "se", QPoint(11, 21))
    flip = shape_resize_rect(r, "se", QPoint(0, 0))
    ok_u4 = (
        tiny.width() >= SHAPE_MIN_SIZE and tiny.height() >= SHAPE_MIN_SIZE
        and flip.left() == 0 and flip.top() == 0
        and flip.right() == 10 and flip.bottom() == 20   # se 的固定对角是 nw
        and shape_resize_rect(r, "xx", QPoint(500, 500)) == r
    )
    record("U4 最小尺寸 / 拖过对角翻转 / 非法角原样返回", ok_u4,
           f"tiny={tiny} flip={flip}")

    ok_u5 = (
        shape_corner_cursor("nw") == Qt.SizeFDiagCursor
        and shape_corner_cursor("se") == Qt.SizeFDiagCursor
        and shape_corner_cursor("ne") == Qt.SizeBDiagCursor
        and shape_corner_cursor("sw") == Qt.SizeBDiagCursor
        and shape_corner_cursor("") is None
    )
    record("U5 四角斜向缩放光标映射正确", ok_u5)

    # ---------------- U6~U11  窗口编辑器 Canvas ----------------
    cv = Canvas(make_image(1600, 900), [], None)
    cv.resize(1000, 680)
    cv._fit()

    def draw(kind: str, p1: QPoint, p2: QPoint):
        cv._set_tool(kind)
        cv.toolbar._on_tool(kind)
        cv.mousePressEvent(mouse_event(P, cv, p1))
        cv.mouseMoveEvent(mouse_event(M, cv, p2))
        cv.mouseReleaseEvent(mouse_event(R, cv, p2))
        return cv.shapes[-1]

    rect_s = draw("rect", QPoint(200, 150), QPoint(400, 300))
    r0 = QRect(rect_s.rect)
    rp = dict(shape_corner_points(rect_s.rect.normalized()))
    ok_u6 = (
        cv._selected is rect_s
        and len(cv._shape_corner_points()) == 4
        and cv._hit_shape_corner(rp["se"]) == "se"
        and cv._hit_shape_corner(rp["nw"]) == "nw"
    )
    record("U6 画完矩形自动选中并显示 4 个可命中的角柄", ok_u6,
           f"rect={rect_s.rect} handles={len(cv._shape_corner_points())}")

    cv.mousePressEvent(mouse_event(P, cv, rp["se"]))
    mode_press = cv._mode
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(520, 380)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(520, 380)))
    rr = rect_s.rect.normalized()
    ok_u7 = (
        mode_press == "resizing_shape" and cv._mode == "idle"
        and cv._selected is rect_s
        and abs(rr.left() - r0.left()) <= 2 and abs(rr.top() - r0.top()) <= 2
        and abs(rr.right() - 520) <= 3 and abs(rr.bottom() - 380) <= 3
        and cv.compose().width() == 1600 and cv.compose().height() == 900
    )
    record("U7 拖 se 角放大矩形：左上固定、状态复位、导出仍全分辨率", ok_u7,
           f"mode={mode_press}->{cv._mode} rect={rr}")

    ell = draw("ellipse", QPoint(600, 200), QPoint(760, 320))
    e0 = QRect(ell.rect)
    ep = dict(shape_corner_points(ell.rect.normalized()))
    cv.mousePressEvent(mouse_event(P, cv, ep["nw"]))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(560, 160)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(560, 160)))
    er = ell.rect.normalized()
    ok_u8 = (
        cv._selected is ell
        and abs(er.right() - e0.right()) <= 2
        and abs(er.bottom() - e0.bottom()) <= 2
        and abs(er.left() - 560) <= 3 and abs(er.top() - 160) <= 3
    )
    record("U8 椭圆拖 nw 角同样可缩放，对角固定", ok_u8, f"ellipse={er}")

    ep2 = dict(shape_corner_points(ell.rect.normalized()))
    before_flip = QRect(ell.rect)
    cv.mousePressEvent(mouse_event(P, cv, ep2["se"]))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(400, 100)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(400, 100)))
    fr = ell.rect.normalized()
    ok_u9 = (
        abs(fr.left() - 400) <= 3 and abs(fr.top() - 100) <= 3
        and abs(fr.right() - before_flip.left()) <= 2
        and abs(fr.bottom() - before_flip.top()) <= 2
        and fr.width() >= SHAPE_MIN_SIZE and fr.height() >= SHAPE_MIN_SIZE
    )
    record("U9 拖过对角翻转后仍保持可编辑的最小形状", ok_u9, f"flipped={fr}")

    cv._set_view_scale(cv.view_scale * 2.0, QPoint(cv.width() // 2, cv.height() // 2))
    zc = dict(shape_corner_points(ell.rect.normalized()))["nw"]
    cv.mousePressEvent(mouse_event(P, cv, zc))
    ok_u10 = cv._mode == "resizing_shape" and len(cv._shape_corner_points()) == 4
    cv.mouseReleaseEvent(mouse_event(R, cv, zc))
    record("U10 画布放大 2 倍后四角命中范围仍准确", ok_u10,
           f"scale={cv.view_scale:.3f} mode={cv._mode}")

    mos = Shape(kind="mosaic")
    mos.rect = QRect(100, 100, 80, 60)
    cv.shapes.append(mos)
    cv._selected = mos
    no_handles = (
        cv._shape_corner_points() == []
        and cv._hit_shape_corner(dict(shape_corner_points(mos.rect))["se"]) == ""
    )
    arr = Shape(kind="arrow")
    arr.start, arr.end = QPoint(10, 10), QPoint(90, 90)
    arrow_hit = None
    cv._selected = arr
    no_handles_arrow = cv._shape_corner_points() == []
    arrow_hit = cv._hit_arrow_endpoint(QPoint(90, 90), selected_only=True)
    ok_u11 = (
        no_handles and no_handles_arrow
        and arrow_hit is not None and arrow_hit[0] is arr
    )
    record("U11 马赛克/箭头不出现四角柄，箭头端点拉伸未回归", ok_u11)

    # ---------------- U12~U14  截图遮罩 Overlay ----------------
    ov = Overlay(make_image(400, 200), dpr=1.0)
    ov.resize(400, 200)
    ov.sel = QRect(10, 10, 360, 170)
    sel0 = QRect(ov.sel)
    ov._mode = "editing"
    sh = Shape(kind="ellipse")
    sh.rect = QRect(50, 50, 100, 60)
    sh.color = QColor(255, 0, 0)
    ov.shapes = [sh]
    ov._selected = sh
    op = dict(shape_corner_points(sh.rect.normalized()))
    hit_ok = ov._hit_shape_corner(op["se"]) == "se" and len(ov._shape_corner_points()) == 4
    ov.mousePressEvent(overlay_event(P, op["se"]))
    ov_mode = ov._mode
    ov.mouseMoveEvent(overlay_event(M, QPoint(220, 150)))
    ov.mouseReleaseEvent(overlay_event(R, QPoint(220, 150)))
    nr = sh.rect.normalized()
    ok_u12 = (
        hit_ok and ov_mode == "resizing_shape" and ov._mode == "editing"
        and ov.sel == sel0
        and (nr.left(), nr.top()) == (50, 50)
        and (nr.right(), nr.bottom()) == (220, 150)
    )
    record("U12 Overlay 拖角只改图形，不改选区、不误触选区八点", ok_u12,
           f"shape={nr} sel={ov.sel} mode={ov_mode}->{ov._mode}")

    op2 = dict(shape_corner_points(sh.rect.normalized()))
    ov.mousePressEvent(overlay_event(P, op2["se"]))
    ov.mouseMoveEvent(overlay_event(M, QPoint(390, 195)))
    ov.mouseReleaseEvent(overlay_event(R, QPoint(390, 195)))
    nr2 = sh.rect.normalized()
    mos2 = Shape(kind="mosaic")
    mos2.rect = QRect(60, 60, 80, 50)
    ov._selected = mos2
    ok_u13 = (
        (nr2.right(), nr2.bottom()) == (368, 178)
        and ov.sel == sel0
        and ov._shape_corner_points() == []
        and ov._hit_shape_corner(QPoint(139, 109)) == ""
    )
    record("U13 角点被限制在选区内；Overlay 马赛克无四角柄", ok_u13,
           f"clamped=({nr2.right()},{nr2.bottom()}) sel_bound=(368,178)")

    ov._selected = sh
    cv._selected = rect_s
    render_ok, err = True, ""
    try:
        pm = QPixmap(cv.size())
        cv.render(pm)
        pm2 = QPixmap(ov.size())
        ov.render(pm2)
    except Exception as exc:  # noqa: BLE001
        render_ok, err = False, str(exc)
    record("U14 两个编辑器绘制四角控制柄不抛异常", render_ok, err)

    # ---------------- U15  文档与 8 语言帮助 ----------------
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "corner handles",
        "ja": "四隅のハンドル",
        "ko": "모서리 핸들",
        "fr": "poignées d'angle",
        "de": "Eckgriffe",
        "es": "tiradores de esquina",
        "zh_TW": "四角控制點",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_u15 = (
        "v21" in readme and "四角" in readme
        and "四角" in HELP_HTML and not missing
    )
    record("U15 README / 中文帮助 / 7 语言帮助已同步四角缩放说明", ok_u15,
           f"missing={missing}")

    cv.close()
    ov.close()
    cv.deleteLater()
    ov.deleteLater()


def test_v22_shape_rotation() -> None:
    """Stage V：矩形 / 椭圆 / 文字旋转 + 整图旋转时文字联动。"""
    from pathlib import Path

    from PySide6.QtCore import QPointF, QRectF
    from PySide6.QtGui import QPixmap

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        ROTATABLE_KINDS,
        Overlay,
        Shape,
        draw_shape,
        normalize_angle,
        paint_shape_rotate_handle,
        rotate_angle_from_drag,
        rotate_point_about,
        shape_angle,
        shape_hit_rotate_handle,
        shape_hit_rotated_corner,
        shape_rotate_center,
        shape_rotate_handle_point,
        shape_rotate_point,
        shape_rotate_rect,
        shape_rotated_bbox,
        shape_rotated_corners,
        shape_text_box,
        shape_unrotate_point,
        shape_corner_points,
        shape_resize_rect,
        unrotate_point_about,
    )
    from snap_editor import Canvas

    P, M, R = (
        QEvent.Type.MouseButtonPress,
        QEvent.Type.MouseMove,
        QEvent.Type.MouseButtonRelease,
    )

    def ov_ev(typ, p: QPoint) -> QMouseEvent:
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    # ---------------- V1 角度归一化 / 变换往返 ----------------
    vals = [normalize_angle(x) for x in (0, 90, 180, 270, -190, 370)]
    sh = Shape(kind="rect")
    sh.rect = QRect(10, 20, 100, 60)
    sh.angle = 30.0
    back = shape_unrotate_point(sh, shape_rotate_point(sh, QPoint(10, 20)))
    ok_v1 = (
        vals == [0.0, 90.0, 180.0, -90.0, 170.0, 10.0]
        and abs(back.x() - 10) < 0.5 and abs(back.y() - 20) < 0.5
        and shape_angle(Shape(kind="mosaic")) == 0.0
    )
    record("V1 角度归一化与旋转变换往返", ok_v1, f"vals={vals} back={back}")

    # ---------------- V2 文字包围盒 / 外接框 / 中心 ----------------
    tx = Shape(kind="text", text="Hello", pos=QPoint(30, 80))
    tb = shape_text_box(tx)
    ok_v2 = (
        tb.width() >= 40 and tb.height() > 10
        and shape_rotate_rect(tx) == tb
        and abs(QRectF(tb).center().x() - shape_rotate_center(tx).x()) < 0.01
        and shape_rotate_rect(Shape(kind="pen")).isNull()
    )
    record("V2 文字包围盒 / 旋转外接框 / 旋转中心", ok_v2,
           f"textbox={tb} center={shape_rotate_center(tx)}")

    # ---------------- V3 旋转后四角 ----------------
    sh.angle = 90.0
    pts = shape_rotated_corners(sh)
    ok_v3 = (
        len(pts) == 4
        and pts[0] != dict(shape_corner_points(sh.rect))["nw"]
        and shape_hit_rotated_corner(sh, pts[2]) == "se"
        and shape_hit_rotated_corner(sh, QPoint(900, 900)) == ""
        and shape_rotated_bbox(sh).isValid()
        and shape_hit_rotated_corner(Shape(kind="text"), pts[0]) == ""
    )
    record("V3 旋转后四角点、命中与外接框", ok_v3,
           f"pts={[(p.x(), p.y()) for p in pts]}")

    # ---------------- V4 旋转柄 ----------------
    sh.angle = 30.0
    h = shape_rotate_handle_point(sh)
    ok_v4 = (
        shape_hit_rotate_handle(sh, h)
        and not shape_hit_rotate_handle(sh, h + QPoint(40, 40))
        and not shape_hit_rotate_handle(Shape(kind="mosaic"), h)
        and shape_hit_rotate_handle(tx, shape_rotate_handle_point(tx))
    )
    record("V4 旋转柄位置与命中，马赛克排除", ok_v4, f"handle={h}")

    # ---------------- V5 拖动转角 / 跨 ±180 / 吸附 ----------------
    c = QRect(10, 20, 100, 60).center()
    cf = QPointF(c)
    a90 = rotate_angle_from_drag(0, cf, QPoint(c.x(), c.y() - 50),
                                 QPoint(c.x() + 50, c.y()))
    across = rotate_angle_from_drag(170, cf, QPoint(c.x() - 50, c.y()),
                                    QPoint(c.x() + 50, c.y()))
    snap = rotate_angle_from_drag(0, cf, QPoint(c.x(), c.y() - 50),
                                  QPoint(c.x() + 36, c.y() - 35), True)
    ok_v5 = (
        abs(a90 - 90.0) < 0.01 and abs(across + 10.0) < 0.01
        and abs(snap - 45.0) < 0.01
        and abs(snap / 15 - round(snap / 15)) < 0.01
    )
    record("V5 拖动转角、跨 ±180 不跳变、Shift 吸附 15°", ok_v5,
           f"a90={a90} across={across} snap={snap}")

    # ---------------- V6 draw_shape 真的按角度绘制 ----------------
    base = make_image(300, 200, (255, 255, 255))

    def render_one(angle: float) -> QImage:
        im = QImage(300, 200, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        s = Shape(kind="rect", color=QColor(255, 0, 0))
        s.rect = QRect(40, 40, 160, 60)
        s.width = 4
        s.angle = angle
        draw_shape(p, s, base, 1.0)
        p.end()
        return im

    a0, a90img = render_one(0.0), render_one(90.0)
    diff = sum(
        1 for y in range(0, 200, 2) for x in range(0, 300, 2)
        if a0.pixelColor(x, y).rgb() != a90img.pixelColor(x, y).rgb()
    )
    ok_v6 = diff > 200
    record("V6 draw_shape 按角度绘制不同像素", ok_v6, f"diff_pixels={diff}")

    # ---------------- V6b 旋转文字像素中心不偏移 ----------------
    # Qt6 的 drawText(QPoint, str) 在旋转 world transform 下会把文字基线
    # 额外平移（实测约 2×ascent ≈ 63px），导致旋转文字整体错位；v22 改用
    # QPainterPath 字形路径绘制，像素中心必须贴合 shape_text_box() 中心。
    from PySide6.QtCore import QRectF
    from snapeditor import shape_text_box

    def text_pixel_center(angle: float):
        im = QImage(400, 400, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        pp = QPainter(im)
        pp.setRenderHint(QPainter.Antialiasing, True)
        ts = Shape(kind="text", text="ROTATE", pos=QPoint(100, 200),
                   color=QColor(220, 0, 0))
        ts.font_size = 34
        ts.angle = angle
        draw_shape(pp, ts, im, 1.0)
        pp.end()
        xs: list[int] = []
        ys: list[int] = []
        for yy in range(400):
            for xx in range(400):
                c = im.pixelColor(xx, yy)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(xx)
                    ys.append(yy)
        if not xs:
            return None
        return ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)

    tbox = Shape(kind="text", text="ROTATE", pos=QPoint(100, 200))
    tbox.font_size = 34
    want = QRectF(shape_text_box(tbox)).center()
    centers = {a: text_pixel_center(a) for a in (0.0, 90.0, -90.0, 45.0)}
    ok_v6b = all(
        c is not None
        and abs(c[0] - want.x()) <= 6
        and abs(c[1] - want.y()) <= 6
        for c in centers.values()
    )
    record("V6b 旋转文字像素中心贴合包围盒中心（字形路径绘制）", ok_v6b,
           f"want=({want.x():.1f},{want.y():.1f}) " +
           " ".join(f"{a}°={c}" for a, c in centers.items()))

    # ---------------- V7~V10 Canvas 交互 ----------------
    cv = Canvas(make_image(1200, 800), [], None)
    cv.resize(1000, 680)
    cv._fit()
    cv._set_tool("rect")
    cv.mousePressEvent(mouse_event(P, cv, QPoint(200, 150)))
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(400, 300)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(400, 300)))
    sh2 = cv.shapes[0]
    hp = cv._rotate_handle_pos()
    cv.mousePressEvent(mouse_event(P, cv, hp))
    mode_start = cv._mode
    cc = sh2.rect.center()
    cv.mouseMoveEvent(mouse_event(M, cv, QPoint(cc.x() + 70, cc.y() - 30)))
    cv.mouseReleaseEvent(mouse_event(R, cv, QPoint(cc.x() + 70, cc.y() - 30)))
    ok_v7 = (
        cv._hit_rotate_handle(cv._rotate_handle_pos())
        and mode_start == "rotating_shape"
        and abs(sh2.angle) > 5
        and cv._mode == "idle"
        and cv.compose().size() == cv.base.size()
    )
    record("V7 Canvas 拖旋转柄改角度、状态复位、导出全分辨率", ok_v7,
           f"mode={mode_start}->{cv._mode} angle={sh2.angle}")

    cv._begin_shape_rotate(cv._rotate_handle_pos())
    cv._apply_shape_rotate(QPoint(cc.x() + 40, cc.y() - 40), snap=True)
    ok_v8 = abs(sh2.angle / 15 - round(sh2.angle / 15)) < 0.01
    record("V8 Canvas Shift 吸附到 15° 整数倍", ok_v8, f"angle={sh2.angle}")
    cv._mode, cv._rotating_shape = "idle", None

    sh2.angle = 0.0
    step_ok = cv.rotate_selected(90)
    cv._refresh_style_panel()
    # v44：角度控件已彻底移除（原来是无 parent 的独立小窗），旋转仍走菜单步进
    ok_v9 = (
        step_ok and abs(sh2.angle - 90.0) < 0.01
        and not hasattr(cv.style_panel, "_angle_slider")
        and not hasattr(cv.style_panel, "_angle_box")
    )
    record("V9 菜单 90° 步进 + 角度控件已移除", ok_v9,
           f"angle={sh2.angle} has_angle_ui={hasattr(cv.style_panel, '_angle_slider')}")

    tx2 = Shape(kind="text", text="ABC", pos=QPoint(500, 400))
    cv.shapes.append(tx2)
    cv._selected = tx2
    cv._on_select_changed()
    ok_v10 = (
        cv._hit_rotate_handle(cv._rotate_handle_pos())
        and cv.rotate_selected(90) and abs(tx2.angle - 90.0) < 0.01
        and tx2.kind in ROTATABLE_KINDS
    )
    record("V10 Canvas 文字可旋转（角度工具条已移除）", ok_v10,
           f"angle={tx2.angle}")

    # ---------------- V11 Overlay ----------------
    ov = Overlay(make_image(500, 400), dpr=1.0)
    ov.resize(500, 400)
    ov.sel = QRect(10, 10, 470, 370)
    ov._mode = "editing"
    osh = Shape(kind="ellipse")
    osh.rect = QRect(100, 100, 160, 90)
    ov.shapes = [osh]
    ov._selected = osh
    oh = ov._rotate_handle_pos()
    ov.mousePressEvent(ov_ev(P, oh))
    ov.mouseMoveEvent(ov_ev(M, oh + QPoint(0, 80)))
    ov.mouseReleaseEvent(ov_ev(R, oh + QPoint(0, 80)))
    ok_v11 = (
        abs(osh.angle) > 5
        and ov.sel == QRect(10, 10, 470, 370)
        and ov._mode == "editing"
        and ov._hit_rotate_handle(ov._rotate_handle_pos())
    )
    record("V11 Overlay 拖旋转柄改角度，选区与状态不变", ok_v11,
           f"angle={osh.angle} sel={ov.sel}")

    # ---------------- V12 旋转后四角缩放用局部坐标 ----------------
    sh3 = Shape(kind="rect")
    sh3.rect = QRect(10, 20, 100, 60)
    sh3.angle = 45.0
    c3 = shape_rotate_center(sh3)
    p0 = QPointF(77, 33)
    p2 = unrotate_point_about(rotate_point_about(p0, c3, 45), c3, 45)
    local = shape_unrotate_point(sh3, QPoint(200, 150)).toPoint()
    nr = shape_resize_rect(sh3.rect, "se", local)
    ok_v12 = (
        abs(p2.x() - p0.x()) < 0.01 and abs(p2.y() - p0.y()) < 0.01
        and nr.isValid() and nr.width() >= 8 and nr.height() >= 8
        and local != QPoint(200, 150)
    )
    record("V12 旋转后四角缩放用局部坐标、逆变换不漂移", ok_v12,
           f"local={local} resized={nr}")

    # ---------------- V13 整图旋转联动 ----------------
    c4 = Canvas(make_image(300, 200), [], None)
    c4.resize(1000, 680)
    c4._fit()
    rr = Shape(kind="rect", rect=QRect(20, 30, 80, 40))
    rr.angle = 30.0
    tt = Shape(kind="text", text="Hi", pos=QPoint(60, 90))
    mm = Shape(kind="mosaic", rect=QRect(100, 50, 30, 30))
    c4.shapes = [rr, tt, mm]
    c4.transform_image("cw")
    ok_v13 = (
        abs(c4.shapes[1].angle - 90.0) < 0.01
        and abs(c4.shapes[0].angle - 30.0) < 0.01
        and abs(c4.shapes[2].angle) < 0.01
    )
    c4.transform_image("ccw")
    ok_v13 = (
        ok_v13 and abs(c4.shapes[1].angle) < 0.01
        and abs(c4.shapes[0].angle - 30.0) < 0.01
    )
    c4.shapes[1].angle = 45.0
    c4.transform_image("flip_h")
    ok_v13 = ok_v13 and abs(c4.shapes[1].angle + 45.0) < 0.01
    c4.undo()
    # 撤销会换成快照里的克隆对象，必须读 c4.shapes 而不是旧引用
    ok_v13 = ok_v13 and abs(c4.shapes[1].angle - 45.0) < 0.01
    record("V13 整图旋转文字 ±90°、矩形角度不变、镜像取负、撤销恢复", ok_v13,
           f"text={c4.shapes[1].angle} rect={c4.shapes[0].angle}")

    # ---------------- V14 放缩后命中 ----------------
    cv._selected = sh2
    cv._set_view_scale(2.0)
    hp2 = cv._rotate_handle_pos()
    ok_v14 = (
        cv._hit_rotate_handle(hp2)
        and not cv._hit_rotate_handle(hp2 + QPoint(40, 40))
        and cv._rotate_handle_dist() >= 18
    )
    record("V14 画布放缩后旋转柄命中按显示比例反算", ok_v14,
           f"scale={cv.view_scale} dist={cv._rotate_handle_dist()}")

    # ---------------- V15 不可旋转标注 ----------------
    mo = Shape(kind="mosaic", rect=QRect(10, 10, 30, 30))
    cv._selected = mo
    ok_v15 = (
        cv._rotate_handle_pos() == QPoint()
        and not cv._hit_rotate_handle(cv._rotate_handle_pos())
        and cv._shape_corner_points() == []
        and not cv.rotate_selected(90)
        and abs(mo.angle) < 0.01
    )
    pm = QPixmap(cv.size())
    try:
        pmp = QPainter(pm)
        paint_shape_rotate_handle(pmp, mo)
        pmp.end()
        ov._selected = osh
        pm2 = QPixmap(ov.size())
        ov.render(pm2)
    except Exception as exc:  # noqa: BLE001
        ok_v15 = False
        print("    绘制异常：", exc)
    record("V15 马赛克无旋转柄、不受角度影响、绘制不抛错", ok_v15)

    # ---------------- V16 文档与 i18n ----------------
    from i18n_data import _ROWS as ROWS

    keys = ("旋转角度", "旋转选中形状",
            "顺时针旋转选中 90°", "逆时针旋转选中 90°")
    ok_keys = all(k in ROWS and len(ROWS[k]) == 8 and all(ROWS[k]) for k in keys)
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "rotation handle",
        "ja": "回転ハンドル",
        "ko": "회전 핸들",
        "fr": "poignée de rotation",
        "de": "Drehgriff",
        "es": "tirador de rotación",
        "zh_TW": "旋轉控制柄",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_v16 = (
        "v22" in readme and "旋转柄" in readme
        and "形状旋转" in HELP_HTML and "字形与底图一起旋转" in HELP_HTML
        and ok_keys and not missing
    )
    record("V16 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步", ok_v16,
           f"keys={ok_keys} missing={missing}")

    for w in (cv, ov, c4):
        w.close()
        w.deleteLater()


def test_v23_text_background() -> None:
    """Stage W：文字背景透明度 + 文字背景边框（颜色可透明 / 线宽 / 线型）。"""
    from pathlib import Path

    from PySide6.QtCore import QPoint, QRectF
    from PySide6.QtGui import QPainter

    from i18n_data import _ROWS as ROWS
    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import Overlay, StylePanel, Shape, draw_shape, shape_text_box

    def make_text() -> Shape:
        s = Shape(kind="text", text="HELLO", pos=QPoint(40, 100))
        s.font_size = 28
        s.color = QColor(0, 0, 0)
        return s

    def render(s: Shape) -> QImage:
        im = QImage(320, 200, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw_shape(p, s, im, 1.0)
        p.end()
        return im

    def red_stats(im: QImage):
        xs, ys = [], []
        for y in range(im.height()):
            for x in range(im.width()):
                c = im.pixelColor(x, y)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(x)
                    ys.append(y)
        if not xs:
            return 0, None
        return len(xs), ((min(xs) + max(xs)) / 2.0, (min(ys) + max(ys)) / 2.0)

    # ---------------- W1 默认字段 ----------------
    d = Shape(kind="text")
    ok_w1 = (
        d.bg_border is False
        and isinstance(d.bg_border_color, QColor)
        and d.bg_border_color.alpha() == 255
        and d.bg_border_width == 2
        and d.bg_border_style == "solid"
    )
    record("W1 文字背景边框默认值齐全", ok_w1,
           f"border={d.bg_border} width={d.bg_border_width} style={d.bg_border_style}")

    # ---------------- W2 背景透明度可调 ----------------
    s = make_text()
    s.bg_color = QColor(0, 0, 255, 64)
    box = shape_text_box(s)
    probe = (box.x() + 2, box.y() + box.height() // 2)
    im25 = render(s)
    c25 = im25.pixelColor(*probe)
    s.bg_color = QColor(0, 0, 255, 255)
    im100 = render(s)
    c100 = im100.pixelColor(*probe)
    ok_w2 = (c25.blue() - c25.red()) < (c100.blue() - c100.red()) - 80
    record("W2 文字背景透明度 25% 与 100% 渲染不同", ok_w2,
           f"diff25={c25.blue()-c25.red()} diff100={c100.blue()-c100.red()}")

    # ---------------- W3 填充与背景透明度各自独立 ----------------
    sp = StylePanel()
    got: list[dict] = []
    sp.style_changed.connect(lambda dct: got.append(dct))
    sp._fill_alpha_slider.setValue(20)
    sp._bg_alpha_slider.setValue(80)
    fills = [d["fill_color"] for d in got if "fill_color" in d]
    bgs = [d["bg_color"] for d in got if "bg_color" in d]
    a_fill = QColor(fills[-1]).alpha() if fills else -1
    a_bg = QColor(bgs[-1]).alpha() if bgs else -1
    pick_fill = QColor(sp._picked("fill_color", "#ff0000")).alpha()
    pick_bg = QColor(sp._picked("bg_color", "#00ff00")).alpha()
    ok_w3 = (a_fill == 51 and a_bg == 204 and pick_fill == 51 and pick_bg == 204)
    record("W3 填充透明度与背景透明度各自独立", ok_w3,
           f"fill={a_fill}/{pick_fill} bg={a_bg}/{pick_bg}")

    # ---------------- W4 边框开关 ----------------
    s = make_text()
    s.bg_color = QColor(0, 0, 255, 64)
    s.bg_border_color = QColor(220, 0, 0)
    n_off, _ = red_stats(render(s))
    s.bg_border = True
    n_on, _ = red_stats(render(s))
    ok_w4 = n_off == 0 and n_on > 40
    record("W4 启用边框后出现描边像素", ok_w4, f"off={n_off} on={n_on}")

    # ---------------- W5 边框颜色透明 ----------------
    s.bg_border_color = QColor(0, 0, 0, 0)
    n_trans, _ = red_stats(render(s))
    s.bg_border_color = QColor(220, 0, 0)
    ok_w5 = n_trans == 0
    record("W5 边框颜色设为透明等于不描边", ok_w5, f"transparent_pixels={n_trans}")

    # ---------------- W6 边框线宽 ----------------
    s.bg_border_width = 1
    n1, _ = red_stats(render(s))
    s.bg_border_width = 8
    n8, _ = red_stats(render(s))
    ok_w6 = n8 > n1 * 2
    record("W6 边框线宽 1 与 8 像素量不同", ok_w6, f"w1={n1} w8={n8}")

    # ---------------- W7 边框线型 ----------------
    s.bg_border_width = 4
    s.bg_border_style = "solid"
    n_solid, _ = red_stats(render(s))
    s.bg_border_style = "dash"
    n_dash, _ = red_stats(render(s))
    s.bg_border_style = "dot"
    n_dot, _ = red_stats(render(s))
    ok_w7 = n_solid > n_dash > 0 and n_solid > n_dot > 0 and n_dash != n_dot
    record("W7 边框实线 / 虚线 / 点线各不相同", ok_w7,
           f"solid={n_solid} dash={n_dash} dot={n_dot}")

    # ---------------- W8 只描边不填背景 ----------------
    s.bg_color = None
    s.bg_border = True
    s.bg_border_style = "solid"
    n_only, _ = red_stats(render(s))
    ok_w8 = n_only > 40
    record("W8 无背景色时也能单独显示边框", ok_w8, f"pixels={n_only}")

    # ---------------- W9 旋转文字时边框跟着转 ----------------
    s.bg_color = QColor(0, 0, 255, 64)
    s.angle = 90.0
    n_rot, center_rot = red_stats(render(s))
    want = QRectF(shape_text_box(s)).center()
    ok_w9 = (
        n_rot > 40 and center_rot is not None
        and abs(center_rot[0] - want.x()) <= 8
        and abs(center_rot[1] - want.y()) <= 8
    )
    record("W9 旋转文字时边框一起转且位置正确", ok_w9,
           f"pixels={n_rot} center={center_rot} want=({want.x():.1f},{want.y():.1f})")

    # ---------------- W10 面板边框信号 ----------------
    got.clear()
    sp._bg_border_check.setChecked(True)
    sp._bg_border_btns[0].click()
    sp._bg_border_transparent_btn.click()
    keys = [list(d)[0] for d in got]
    colors = [d["bg_border_color"] for d in got if "bg_border_color" in d]
    ok_w10 = (
        any(d.get("bg_border") is True for d in got)
        and len(colors) >= 2
        and QColor(colors[0]).alpha() == 255
        and QColor(colors[-1]).alpha() == 0
    )
    record("W10 面板启用边框 / 预设色 / ∅ 透明信号正确", ok_w10,
           f"keys={keys} alphas={[QColor(c).alpha() for c in colors]}")

    # ---------------- W11 set_state 回填 ----------------
    t = make_text()
    t.bg_color = QColor(0, 0, 255, 64)
    t.bg_border = True
    t.bg_border_color = QColor(255, 0, 0)
    t.bg_border_width = 7
    t.bg_border_style = "dash"
    sp.set_state(t, {})
    ok_w11 = (
        sp._bg_check.isChecked() and sp._bg_border_check.isChecked()
        and sp._bg_alpha_slider.value() == 25
        and sp._bg_border_width_slider.value() == 7
        and sp._bg_border_style_combo.currentData() == "dash"
        # 离屏下面板本身没 show()，子控件 isVisible() 恒 False，用 isHidden()
        and not sp._bg_border_transparent_btn.isHidden()
        and not sp._bg_border_width_slider.isHidden()
    )
    record("W11 面板状态回填颜色 / 透明度 / 线宽 / 线型", ok_w11,
           f"alpha={sp._bg_alpha_slider.value()} width={sp._bg_border_width_slider.value()} "
           f"style={sp._bg_border_style_combo.currentData()}")

    # ---------------- W12 Canvas 应用新样式键 ----------------
    cv = Canvas(make_image(400, 300), [], None)
    cv.resize(900, 600)
    cv._fit()
    ct = make_text()
    cv.shapes.append(ct)
    cv._selected = ct
    cv._apply_style({
        "bg_color": "#40ff0000",
        "bg_border": True,
        "bg_border_color": "#ff00aa00",
        "bg_border_width": 5,
        "bg_border_style": "dot",
    })
    ok_cv = (
        ct.bg_border is True and ct.bg_border_width == 5
        and ct.bg_border_style == "dot"
        and ct.bg_color.alpha() == 64
        and ct.bg_border_color.green() == 170
    )
    cv._selected = None
    cv._apply_style({"bg_border_width": 9, "bg_border_style": "dash"})
    ok_cv = ok_cv and cv._bg_border_width == 9 and cv._bg_border_style == "dash"
    record("W12 Canvas 选中标注与新建默认值都写入新键", ok_cv,
           f"shape=({ct.bg_border},{ct.bg_border_width},{ct.bg_border_style}) "
           f"default=({cv._bg_border_width},{cv._bg_border_style})")

    # ---------------- W13 Overlay 应用新样式键 ----------------
    ov = Overlay(make_image(400, 300), dpr=1.0)
    ot = make_text()
    ov.shapes.append(ot)
    ov._selected = ot
    ov._apply_style({
        "bg_border": True,
        "bg_border_color": "#ffff0000",
        "bg_border_width": 6,
        "bg_border_style": "dash",
    })
    ok_ov = (
        ot.bg_border is True and ot.bg_border_width == 6
        and ot.bg_border_style == "dash"
        and ot.bg_border_color.red() == 255
        and ov._bg_border_width == 6
    )
    record("W13 Overlay 同样写入新键", ok_ov,
           f"shape=({ot.bg_border},{ot.bg_border_width},{ot.bg_border_style})")

    # ---------------- W14 克隆与撤销保留边框字段 ----------------
    cl = Canvas._clone(ct)
    ok_cl = (
        cl.bg_border == ct.bg_border
        and cl.bg_border_width == ct.bg_border_width
        and cl.bg_border_style == ct.bg_border_style
        and QColor(cl.bg_border_color) == QColor(ct.bg_border_color)
    )
    cv2 = Canvas(make_image(400, 300), [], None)
    cv2.resize(900, 600)
    cv2._fit()
    cv2.shapes = [make_text()]
    cv2.shapes[0].bg_border = True
    cv2.shapes[0].bg_border_width = 6
    cv2.shapes[0].bg_border_style = "dash"
    cv2.shapes[0].bg_border_color = QColor(255, 0, 0)
    cv2.transform_image("cw")
    cv2.undo()
    u = cv2.shapes[0]
    ok_w14 = (
        ok_cl and u.bg_border is True and u.bg_border_width == 6
        and u.bg_border_style == "dash" and u.bg_border_color.red() == 255
    )
    record("W14 克隆 / 撤销恢复边框全部字段", ok_w14,
           f"clone={ok_cl} undo=({u.bg_border},{u.bg_border_width},{u.bg_border_style})")

    # ---------------- W15 文档与 i18n 同步 ----------------
    keys = ("背景透明度", "文字背景边框", "启用边框",
            "边框颜色", "边框线宽", "边框线型")
    ok_keys = all(k in ROWS and len(ROWS[k]) == 8 and all(ROWS[k]) for k in keys)
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "Background opacity", "ja": "背景の不透明度",
        "ko": "배경 불투명도", "fr": "Opacité du fond",
        "de": "Hintergrund-Deckkraft", "es": "Opacidad del fondo",
        "zh_TW": "背景透明度",
    }
    missing = [code for code, mark in markers.items() if mark not in help_html(code)]
    ok_w15 = (
        "v23" in readme and "文字背景边框" in readme
        and "文字背景透明度" in HELP_HTML and "文字背景边框" in HELP_HTML
        and ok_keys and not missing
    )
    record("W15 README / 中文帮助 / 7 语言帮助 / 8 语言词条同步", ok_w15,
           f"keys={ok_keys} missing={missing}")

    for w in (sp, cv, ov, cv2):
        w.close()
        w.deleteLater()


def test_v24_text_input_position() -> None:
    """Stage X：文字提交后不跳位（QLineEdit 左上角 ≠ Shape.pos 基线）。"""
    from pathlib import Path

    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QPainter

    from i18n_docs import help_html
    from snapui import HELP_HTML
    from snapeditor import (
        Overlay, Shape, draw_shape, shape_rotate_point,
        text_edit_baseline_offset,
    )
    from snap_editor import Canvas

    def red_bbox(im: QImage):
        xs, ys = [], []
        for y in range(im.height()):
            for x in range(im.width()):
                c = im.pixelColor(x, y)
                if c.red() > 150 and c.green() < 90 and c.blue() < 90:
                    xs.append(x)
                    ys.append(y)
        return (min(xs), min(ys), max(xs), max(ys)) if xs else None

    def edit_pixels(e, w, h):
        im = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        e.render(im, e.pos())
        return red_bbox(im)

    def shape_pixels(s, w, h, base):
        im = QImage(w, h, QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw_shape(p, s, base, 1.0)
        p.end()
        return red_bbox(im)

    def shape_pixels_screen(cv, s, base):
        """把图像坐标里的标注按视图变换画到屏幕坐标，便于和输入框比像素。"""
        im = QImage(cv.width(), cv.height(), QImage.Format_ARGB32_Premultiplied)
        im.fill(QColor(255, 255, 255))
        p = QPainter(im)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.translate(cv.off_x, cv.off_y)
        p.scale(cv.view_scale, cv.view_scale)
        draw_shape(p, s, base, 1.0)
        p.end()
        return red_bbox(im)

    def aligned(a, b, tol=2):
        return (a is not None and b is not None
                and all(abs(x - y) <= tol for x, y in zip(a, b)))

    # ---------------- X1~X3 新建文字：像素对齐 / 旧写法确实跳位 ----------------
    rows = []
    for fs in (18, 28, 34, 48):
        base = make_image(600, 400, (255, 255, 255))
        ov = Overlay(base, dpr=1.0)
        ov._font_size = fs
        ov._begin_text(QPoint(100, 150))
        e = ov._text_edit
        e.setText("TEST")
        off = text_edit_baseline_offset(e)
        b_edit = edit_pixels(e, 600, 400)
        ov._commit_text()
        s = ov.shapes[-1]
        b_new = shape_pixels(s, 600, 400, base)
        # 旧实现：直接把输入框左上角当基线
        old = Shape(kind="text", text="TEST", pos=QPoint(e.pos()),
                    font_size=fs, color=QColor(s.color))
        b_old = shape_pixels(old, 600, 400, base)
        rows.append((fs, off, b_edit, b_new,
                     b_edit[1] - b_old[1] if b_edit and b_old else 0))
        ov.close()
        ov.deleteLater()

    dys = [r[1].y() for r in rows]
    ok_x1 = (all(r[1].x() > 0 and r[1].y() >= r[0] * 0.6 for r in rows)
             and dys == sorted(dys) and dys[0] < dys[-1])
    record("X1 左上角→基线偏移随字号增长且非零", ok_x1,
           f"offsets={[(r[0], r[1].x(), r[1].y()) for r in rows]}")

    ok_x2 = all(aligned(r[2], r[3], 2) for r in rows)
    record("X2 各字号输入框文字与提交后绘制像素重合", ok_x2,
           f"pairs={[(r[0], r[2], r[3]) for r in rows]}")

    ok_x3 = all(r[4] >= 15 for r in rows)
    record("X3 回归锁定：旧写法会让文字上跳 ≥15px", ok_x3,
           f"jumps={[(r[0], r[4]) for r in rows]}")

    # ---------------- X4 Overlay 双击编辑：反放输入框、位置不漂移 ----------------
    base = make_image(600, 400, (255, 255, 255))
    ov = Overlay(base, dpr=1.0)
    ov._font_size = 34
    s = Shape(kind="text", text="HELLO", pos=QPoint(150, 220))
    s.font_size = 34
    s.color = QColor(255, 59, 48)
    ov.shapes.append(s)
    ov._selected = s
    b_before = shape_pixels(s, 600, 400, base)
    ov._begin_text(QPoint(0, 0), existing=s)
    e = ov._text_edit
    off = text_edit_baseline_offset(e)
    # 双击编辑默认全选文本（蓝底白字），先取消选区才能比对字形颜色
    e.deselect()
    b_edit4 = edit_pixels(e, 600, 400)
    placed = e.pos() == s.pos - off
    e.setText("WORLD")
    ov._commit_text()
    ok_x4 = (placed and s.pos == QPoint(150, 220) and s.text == "WORLD"
             and aligned(b_before, b_edit4, 2))
    record("X4 双击编辑时输入框盖在原字上、提交后坐标不变", ok_x4,
           f"placed={placed} pos={s.pos} bbox={b_before}/{b_edit4}")
    ov.close()
    ov.deleteLater()

    # ---------------- X5 Canvas 新建（1:1）像素对齐 ----------------
    base = make_image(900, 600, (255, 255, 255))
    cv = Canvas(base, [], None)
    cv.resize(1000, 700)
    cv._fit()
    cv._set_view_scale(1.0)
    cv._font_size = 30
    cv._set_tool("text")
    cv._begin_text(QPoint(200, 240))
    e = cv._text_edit
    e.setText("TEST")
    b_edit5 = edit_pixels(e, cv.width(), cv.height())
    want5 = cv._to_image(e.pos() + text_edit_baseline_offset(e))
    cv._commit_text()
    s5 = cv.shapes[-1]
    b_new5 = shape_pixels_screen(cv, s5, base)
    ok_x5 = s5.pos == want5 and aligned(b_edit5, b_new5, 4)
    record("X5 窗口编辑器 1:1 视图：提交后文字像素不位移", ok_x5,
           f"pos={s5.pos} want={want5} bbox={b_edit5}/{b_new5}")

    # ---------------- X6 Canvas 缩放视图 ----------------
    zoom = []
    for vs in (0.75, 1.5, 0.5):
        c = Canvas(base, [], None)
        c.resize(1000, 700)
        c._fit()
        c._set_view_scale(vs)
        c._font_size = 30
        c._set_tool("text")
        c._begin_text(QPoint(200, 240))
        ed = c._text_edit
        ed.setText("TEST")
        b_e = edit_pixels(ed, c.width(), c.height())
        want = c._to_image(ed.pos() + text_edit_baseline_offset(ed))
        c._commit_text()
        sh = c.shapes[-1]
        b_s = shape_pixels_screen(c, sh, base)
        zoom.append((vs, sh.pos == want, aligned(b_e, b_s, 6)))
        c.close()
        c.deleteLater()
    ok_x6 = all(a and b for _, a, b in zoom)
    record("X6 放大 / 缩小视图下按屏幕字号换算仍对齐", ok_x6, f"scales={zoom}")

    # ---------------- X7 Canvas 双击编辑（含旋转文字）往返 ----------------
    cv7 = Canvas(base, [], None)
    cv7.resize(1000, 700)
    cv7._fit()
    s7 = Shape(kind="text", text="HELLO", pos=QPoint(300, 260))
    s7.font_size = 28
    s7.color = QColor(255, 59, 48)
    cv7.shapes = [s7]
    cv7._selected = s7
    roundtrip = []
    for ang in (0.0, 90.0, -35.0):
        s7.angle = ang
        before = QPoint(s7.pos)
        cv7._begin_text(QPoint(0, 0), existing=s7)
        ed = cv7._text_edit
        off = text_edit_baseline_offset(ed)
        want = cv7._to_screen(shape_rotate_point(s7, before)) - off
        placed7 = ed.pos() == want
        ed.setText("EDIT")
        cv7._commit_text()
        roundtrip.append((ang, placed7, s7.pos == before))
    ok_x7 = all(a and b for _, a, b in roundtrip)
    record("X7 双击编辑（含旋转文字）输入框落点正确、坐标不漂移", ok_x7,
           f"roundtrip={roundtrip}")
    cv7.close()
    cv7.deleteLater()

    # ---------------- X8 高 DPI 遮罩 ----------------
    ov8 = Overlay(make_image(600, 400, (255, 255, 255)), dpr=2.0)
    ov8._font_size = 28
    ov8._begin_text(QPoint(100, 150))
    ed8 = ov8._text_edit
    ed8.setText("TEST")
    target8 = ed8.pos() + text_edit_baseline_offset(ed8)
    ov8._commit_text()
    s8 = ov8.shapes[-1]
    phys = ov8.to_phys(QRect(s8.pos.x(), s8.pos.y(), 1, 1)).topLeft()
    ok_x8 = (s8.pos == target8
             and abs(phys.x() - target8.x() * 2) <= 1
             and abs(phys.y() - target8.y() * 2) <= 1)
    record("X8 高 DPI 遮罩逻辑坐标 / 物理坐标换算不丢偏移", ok_x8,
           f"pos={s8.pos} phys={phys}")
    ov8.close()
    ov8.deleteLater()

    # ---------------- X9 连续输入与撤销 ----------------
    cv9 = Canvas(base, [], None)
    cv9.resize(1000, 700)
    cv9._fit()
    cv9._set_tool("text")
    want9 = []
    for pt in (QPoint(120, 120), QPoint(360, 280)):
        cv9._begin_text(pt)
        ed = cv9._text_edit
        ed.setText("AB")
        want9.append(cv9._to_image(ed.pos() + text_edit_baseline_offset(ed)))
        cv9._commit_text()
    ok_before = len(cv9.shapes) == 2 and cv9.shapes[0].pos == want9[0] \
        and cv9.shapes[1].pos == want9[1]
    cv9.undo()
    ok_x9 = (ok_before and len(cv9.shapes) == 1
             and cv9.shapes[0].pos == want9[0])
    record("X9 连续输入互不干扰、撤销恢复正确位置", ok_x9,
           f"positions={want9} undo_count={len(cv9.shapes)}")
    cv9.close()
    cv9.deleteLater()
    cv.close()
    cv.deleteLater()

    # ---------------- X10 文档同步 ----------------
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")
    markers = {
        "en": "where you typed", "ja": "入力した位置",
        "ko": "입력한 위치", "fr": "position saisie",
        "de": "eingegebenen Position", "es": "posición escrita",
        "zh_TW": "輸入的位置",
    }
    missing = [code for code, mark in markers.items()
               if mark not in help_html(code)]
    ok_x10 = ("v24" in readme and "文字输入位置" in readme
              and "输入位置" in HELP_HTML and not missing)
    record("X10 README / 中文帮助 / 7 语言帮助同步输入位置修复", ok_x10,
           f"missing={missing}")


def test_v25_bundle_size() -> None:
    """Stage Y：v25 绿色版瘦身只改打包配置，锁住过滤规则与 optimize 设置。"""
    import re
    from pathlib import Path

    spec = Path(__file__).with_name("SnapTool.spec").read_text(encoding="utf-8")
    readme = Path(__file__).with_name("README.md").read_text(encoding="utf-8")

    # ---------------- Y1 冗余文件过滤规则仍在 ----------------
    must_drop = (
        "opencv_videoio_ffmpeg", "opengl32sw.dll", "qt6qml",
        "qt6virtualkeyboard", "qt6opengl", "qt6svg",
        "plugins/platforms/qdirect2d", "plugins/imageformats/qgif",
        "plugins/tls/", "pil/_avif", "cryptography/hazmat/bindings/_rust",
        "onnxruntime/datasets/", "onnxruntime/tools/", ".dist-info/",
        "chardet/models/", "certifi/cacert.pem",
    )
    missing = [k for k in must_drop if k not in spec]
    record("Y1 spec 保留冗余文件过滤规则", not missing, f"missing={missing}")

    # ---------------- Y2 过滤名单不能误伤必需文件 ----------------
    def tuple_items(var: str) -> list[str]:
        m = re.search(var + r"\s*=\s*\((.*?)\n\)", spec, re.S)
        return re.findall(r"'([^']+)'", m.group(1)) if m else []

    items = [x.lower() for x in tuple_items("_drop_binaries")
             + tuple_items("_drop_datas")]
    forbidden = (
        "cv2/cv2", "pp-ocrv6", "onnxruntime/capi", "qt6core", "qt6gui",
        "qt6widgets", "qt6network", "qwindows", "qico", "qjpeg", "qwebp",
        "libcrypto", "libssl", "ocr_test", "app.ico", "avatar",
    )
    bad = [(k, f) for k in items for f in forbidden if f in k]
    record("Y2 过滤规则不误伤必需依赖", bool(items) and not bad,
           f"rules={len(items)} bad={bad}")

    # ---------------- Y3 optimize 必须保持 0 ----------------
    ok_y3 = (re.search(r"optimize\s*=\s*0\s*,", spec) is not None
             and "numpy" in spec and "docstring" in spec)
    record("Y3 optimize=0（numpy docstring 回归锁定）", ok_y3,
           f"optimize0={bool(re.search(r'optimize\s*=\s*0\s*,', spec))}")

    # ---------------- Y4 README 体积数字同步 ----------------
    marks = ("v25", "265 MB", "117 MB", "238 项")
    absent = [m for m in marks if m not in readme]
    record("Y4 README 同步 v25 体积数字", not absent, f"absent={absent}")


def test_v26_copy_button() -> None:
    print("\n--- Stage Z: v26 确认阶段复制按钮 ---")
    import inspect
    from pathlib import Path
    from unittest.mock import MagicMock

    import snap as snapmod
    import i18n
    import i18n_docs
    from snapeditor import Shape

    # Z1 确认模式（v43）：顺序「确定 / 复制 / 钉在桌面 / ✕取消」，取字已去掉
    base = QImage(400, 200, QImage.Format_RGB32)
    base.fill(QColor(30, 120, 220))
    ov = Overlay(base, dpr=2.0)
    ov.resize(200, 100)
    ov.toolbar.set_confirm_mode(True)
    shown = [k for k in ov.toolbar._actions if not ov.toolbar._actions[k].isHidden()]
    # 按真实布局顺序（不是 dict 顺序）检查左右位置
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if w is None:
            continue
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    ok_z1 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and "取字" not in shown
        and all(k not in shown for k in ("撤销", "保存", "长截图"))
    )
    record("Z1 确认模式顺序确定/复制/钉图/取消", ok_z1, f"order={order} shown={shown}")
    ov.toolbar.set_confirm_mode(False)

    # Z2/Z3 点复制：发原图（不含标注），不进编辑器
    ov2 = Overlay(base, dpr=2.0)
    ov2.resize(200, 100)
    ov2.sel = QRect(50, 40, 60, 30)
    ov2._mode = "editing"
    ov2.shapes = [Shape(kind="rect", rect=QRect(50, 40, 30, 20), color=QColor(255, 0, 0))]
    got: dict = {}
    ov2.copy_only.connect(lambda im: got.setdefault("img", im.copy()))
    ov2.to_editor.connect(lambda *_: got.setdefault("editor", True))
    ov2._copy_only()
    expect = base.copy(QRect(100, 80, 120, 60))
    im = got.get("img")
    ok_z2 = (
        im is not None
        and im.size() == expect.size()
        and im.pixelColor(0, 0) == expect.pixelColor(0, 0)
    )
    record("Z2 复制按钮发出原图（不含标注）", ok_z2,
           f"size={im.size() if im else None} expect={expect.size()}")
    ok_z3 = not got.get("editor", False) and ov2._confirm_mode is False
    record("Z3 点复制不进编辑器、遮罩确认态复位", ok_z3,
           f"editor={got.get('editor', False)} confirm={ov2._confirm_mode}")

    # Z4 App 收到信号：写剪贴板 + 关闭遮罩
    fake = MagicMock()
    cimg = QImage(64, 32, QImage.Format_RGB32)
    cimg.fill(QColor(9, 8, 7))
    snapmod.App._on_copy_only(fake, cimg)
    snapmod.App._copy_to_clipboard(cimg)
    clip = QApplication.clipboard().image()
    ok_z4 = (
        fake._copy_to_clipboard.called
        and fake._copy_to_clipboard.call_args[0][0].size() == cimg.size()
        and fake._close_overlay.called
        and clip.size() == cimg.size()
        and clip.pixelColor(1, 1) == cimg.pixelColor(1, 1)
    )
    record("Z4 App 复制并关闭遮罩、剪贴板内容正确", ok_z4,
           f"clip={clip.size()} close={fake._close_overlay.called}")

    # Z5 全屏直截 / 长截图完成路径也自动复制
    src_init = inspect.getsource(snapmod.App._begin_capture)
    src_long = inspect.getsource(snapmod.App._on_long_shot)
    src_overlay_init = inspect.getsource(snapmod.Overlay.__init__)
    src_copy = inspect.getsource(snapmod.Overlay._copy_only)
    ok_z5 = (
        "self.overlay.copy_only.connect(self._on_copy_only)" in src_init
        and "self.toolbar.copy_clicked.connect(self._copy_only)" in src_overlay_init
        and "self.raw_crop()" in src_copy
        and "self._copy_to_clipboard(qimg)" in src_long
        and "self._open_editor(qimg, [])" in src_long
    )
    record("Z5 全屏/长截图完成自动复制接线", ok_z5,
           f"init={src_init.count('copy_only')} long={src_long.count('_copy_to_clipboard')}")

    # Z6 文档同步
    readme = Path("README.md").read_text(encoding="utf-8")
    help_zh = Path("snapui.py").read_text(encoding="utf-8")
    marks = {
        "en": "far left of the toolbar", "ja": "ツールバー左端",
        "ko": "도구 모음 맨 왼쪽", "fr": "tout à gauche",
        "de": "ganz links", "es": "a la izquierda",
        "zh_TW": "工具條最左側",
    }
    bad = [c for c, m in marks.items() if m not in i18n_docs.help_html(c)]
    ok_z6 = (
        not bad
        and "v26" in readme and "不打开程序窗口" in readme
        and "不打开编辑器" in help_zh
    )
    record("Z6 README / 中文帮助 / 7 语言帮助同步", ok_z6,
           f"bad={bad} readme={'v26' in readme}")


def test_v27_copy_closes_windows() -> None:
    print("\n--- Stage AA: v27 复制关两窗 / 打勾开编辑器 ---")
    import inspect
    from pathlib import Path
    from types import SimpleNamespace
    from unittest.mock import MagicMock

    import snap as snapmod
    from snap_editor import EditorWindow

    # AA1 复制路径：复制原图 + 不恢复旧窗口 + 关编辑器 + 隐藏主窗口
    fake = MagicMock()
    fake._hidden_windows = ["stale"]
    cimg = QImage(48, 24, QImage.Format_RGB32)
    cimg.fill(QColor(5, 6, 7))
    snapmod.App._on_copy_only(fake, cimg)
    fake._close_overlay.assert_called_once_with(restore=False)
    ok_aa1 = (
        fake._copy_to_clipboard.called
        and fake._close_editor_silently.called
        and fake.main_window.hide.called
        and fake._hidden_windows == []
    )
    record("AA1 复制关闭截图编辑与截屏助手、不恢复旧窗口", ok_aa1,
           f"restore={fake._close_overlay.call_args} "
           f"editor={fake._close_editor_silently.called} "
           f"main_hide={fake.main_window.hide.called} hidden={fake._hidden_windows}")

    # AA2 关闭旧编辑器先断开 closed 回调，避免主窗口被弹回来
    ed = MagicMock()
    fake2 = MagicMock()
    fake2.editor = ed
    snapmod.App._close_editor_silently(fake2)
    ok_aa2 = (
        fake2.editor is None
        and ed.closed.disconnect.called
        and ed.close.called
        and ed.deleteLater.called
        and not fake2._on_editor_closed.called
    )
    record("AA2 关闭编辑器先断开 closed 回调", ok_aa2,
           f"editor={fake2.editor} disconnect={ed.closed.disconnect.called} "
           f"close={ed.close.called}")

    # AA3 真实编辑器：silent close 不触发回调且窗口隐藏
    real_ed = EditorWindow(QImage(80, 60, QImage.Format_RGB32), [], Path("."))
    holder = SimpleNamespace(editor=real_ed, calls=0)
    def _on_closed() -> None:
        holder.calls += 1
    holder._on_editor_closed = _on_closed
    real_ed.closed.connect(_on_closed)
    real_ed.show()
    snapmod.App._close_editor_silently(holder)
    ok_aa3 = holder.editor is None and holder.calls == 0 and not real_ed.isVisible()
    record("AA3 真实编辑器关闭后回调未触发且窗口隐藏", ok_aa3,
           f"calls={holder.calls} visible={real_ed.isVisible()}")
    real_ed.deleteLater()

    # AA4 打勾路径：隐藏主窗口 + 打开编辑器
    fake3 = MagicMock()
    fake3.overlay = MagicMock()
    fake3.editor = MagicMock()
    fake3._hidden_windows = []
    snapmod.App._on_to_editor(fake3, cimg, [])
    ok_aa4 = fake3.main_window.hide.called and fake3._open_editor.called
    record("AA4 打勾打开截图编辑窗口并保持主窗口隐藏", ok_aa4,
           f"hide={fake3.main_window.hide.called} open={fake3._open_editor.called}")

    # AA5 源码接线锁定
    src_copy = inspect.getsource(snapmod.App._on_copy_only)
    src_silent = inspect.getsource(snapmod.App._close_editor_silently)
    src_open = inspect.getsource(snapmod.App._open_editor)
    src_to = inspect.getsource(snapmod.App._on_to_editor)
    ok_aa5 = (
        "_close_overlay(restore=False)" in src_copy
        and "self.main_window.hide()" in src_copy
        and "self.editor = None" in src_silent
        and "closed.disconnect" in src_silent
        and "self._close_editor_silently()" in src_open
        and "self.main_window.hide()" in src_to
        and "self._open_editor(base_img, shapes)" in src_to
    )
    record("AA5 复制 / 打勾两条路径源码接线正确", ok_aa5,
           f"copy_restore={src_copy.count('restore=False')} "
           f"to_hide={src_to.count('main_window.hide')}")

    # AA6 文档同步
    readme = Path("README.md").read_text(encoding="utf-8")
    help_zh = Path("snapui.py").read_text(encoding="utf-8")
    docs = Path("i18n_docs.py").read_text(encoding="utf-8")
    marks = ("v27", "v40", "v41", "v42", "v43", "v44", "v45", "v46",
             "关闭截图编辑与截屏助手两个窗口",
             "合计 250 项", "合计 368 项", "合计 375 项", "合计 381 项", "合计 386 项",
             "合计 392 项", "合计 398 项", "合计 406 项", "dist/v16", "dist/v41",
             "dist/v42", "dist/v43", "dist/v44", "dist/v45", "dist/v46")
    missing = [m for m in marks if m not in readme]
    # v38 新界面在 8 语言文档里都要出现对应说法
    lang_marks = ("command panel", "コマンドパネル", "명령 패널",
                  "panneau de commandes", "Befehlsfenster",
                  "panel de comandos", "命令面板")
    missing_lang = [m for m in lang_marks if m not in docs]
    ok_aa6 = (
        not missing
        and not missing_lang
        and "并关闭截图编辑与截屏助手两个窗口" in help_zh
        and "才打开截图编辑窗口" in help_zh
        and "悬浮条" in help_zh and "命令面板" in help_zh and "确认条" in help_zh
    )
    record("AA6 README / 中文帮助同步 v27 复制即关 + v38 新界面", ok_aa6,
           f"missing={missing} lang={missing_lang}")


def test_v28_warmup_and_input_gate() -> None:
    print("\n--- Stage AB: v28 启动预热 + 首帧输入门闩 ---")
    import inspect
    from pathlib import Path
    from unittest.mock import MagicMock

    from PySide6.QtWidgets import QApplication

    import snap as snapmod

    def ov_ev(typ, p: QPoint):
        return QMouseEvent(typ, QPoint(p), QPoint(p), Qt.LeftButton,
                           Qt.LeftButton, Qt.NoModifier)

    # AB1 门闩默认开放：直接构造的 Overlay 可立即接收鼠标（兼容既有自测）
    ov = Overlay(QImage(200, 100, QImage.Format_RGB32), dpr=1.0)
    ov.resize(200, 100)
    ok_ab1 = ov._ready is True
    record("AB1 Overlay 默认输入开放（不破坏离线自测）", ok_ab1,
           f"ready={ov._ready}")

    # AB2 lock_input 上闩 + 等待光标；上闩后鼠标按下被吞、不进入 selecting
    ov.lock_input()
    ov._mode = "idle"
    ov.mousePressEvent(ov_ev(QEvent.Type.MouseButtonPress, QPoint(40, 30)))
    ok_ab2a = (
        ov._ready is False
        and ov.cursor().shape() == Qt.WaitCursor
        and ov._mode == "idle"
        and ov.sel is None
    )
    record("AB2 上闩后吞掉鼠标按下、无选区、显示等待光标", ok_ab2a,
           f"ready={ov._ready} cursor={ov.cursor().shape()} mode={ov._mode} sel={ov.sel}")

    # AB3 移动同样被吞（不产生 hover / 不改光标）
    ov.mouseMoveEvent(ov_ev(QEvent.Type.MouseMove, QPoint(90, 60)))
    ok_ab3 = ov._ready is False and ov._mode == "idle"
    record("AB3 上闩后吞掉鼠标移动", ok_ab3, f"mode={ov._mode}")

    # AB4 真正绘制一帧后 unlock_input 由 paintEvent 调度；直接验证解锁恢复十字
    ov.unlock_input()
    ok_ab4 = ov._ready is True and ov.cursor().shape() == Qt.CrossCursor
    record("AB4 解锁后恢复十字光标与输入", ok_ab4,
           f"ready={ov._ready} cursor={ov.cursor().shape()}")
    ov.close()

    # AB5 paintEvent 末尾确实挂了解锁调度（两种模式分支都要有）
    src_paint = inspect.getsource(Overlay.paintEvent)
    src_press = inspect.getsource(Overlay.mousePressEvent)
    src_move = inspect.getsource(Overlay.mouseMoveEvent)
    src_release = inspect.getsource(Overlay.mouseReleaseEvent)
    ok_ab5 = (
        src_paint.count("QTimer.singleShot(0, self.unlock_input)") == 2
        and "if not self._ready:" in src_press
        and "if not self._ready:" in src_move
        and "if not self._ready:" in src_release
    )
    record("AB5 两个绘制分支 + 三个鼠标入口都接了门闩/解锁", ok_ab5,
           f"unlock_sched={src_paint.count('unlock_input')} "
           f"guards={sum('if not self._ready:' in s for s in (src_press, src_move, src_release))}")

    # AB6 宿主流程：show 前上闩、show 后同步 repaint
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    lock_pos = src_begin.find("lock_input()")
    repaint_pos = src_begin.find("repaint()")
    show_pos = src_begin.find("self.overlay.show()")
    ok_ab6 = (
        lock_pos > 0 and repaint_pos > lock_pos and show_pos > lock_pos
        and repaint_pos > show_pos
    )
    record("AB6 宿主 show 前上闩、show 后同步 repaint", ok_ab6,
           f"lock={lock_pos} show={show_pos} repaint={repaint_pos}")

    # AB7 启动预热方法存在，且用 singleShot(0) 调度、不阻塞启动
    src_init = inspect.getsource(snapmod.App.__init__)
    src_warm = inspect.getsource(snapmod.App._warmup)
    ok_ab7 = (
        "QTimer.singleShot(0, self._warmup)" in src_init
        and "probe.render(surface)" in src_warm
        and "Overlay(warm_img" in src_warm
        and "grab_region" in src_warm
        and "except Exception" in src_warm
    )
    record("AB7 启动预热构造+离屏绘制+抓屏后端且异常吞掉", ok_ab7,
           f"scheduled={'self._warmup' in src_init} render={'render' in src_warm}")

    # AB8 预热真的能跑通（离屏环境不应抛异常、不应留下可见窗口）
    fake = MagicMock()
    try:
        snapmod.App._warmup(fake)
        warm_ok = True
    except Exception as exc:  # noqa: BLE001
        warm_ok = False
        warm_err = repr(exc)
    ok_ab8 = warm_ok
    record("AB8 预热离屏空跑无异常", ok_ab8,
           f"ok={warm_ok} {'' if warm_ok else warm_err}")

    # AB9 lock_input 带兜底 timer，异常时也能解锁不卡死
    src_lock = inspect.getsource(Overlay.lock_input)
    ok_ab9 = "QTimer.singleShot(200, self.unlock_input)" in src_lock
    record("AB9 上闩带 200ms 兜底解锁，绝不卡死输入", ok_ab9,
           f"fallback={'singleShot(200' in src_lock}")

    # AB10 行为级：完整走一遍 上闩→show→绘制→事件循环→自动解锁
    ov2 = Overlay(QImage(120, 80, QImage.Format_RGB32), 1.0)
    ov2.setGeometry(0, 0, 120, 80)
    ov2.lock_input()
    ov2.show()
    ov2.update()
    app = QApplication.instance()
    app.processEvents()
    app.processEvents()
    ok_ab10 = ov2._ready is True and ov2.cursor().shape() == Qt.CrossCursor
    record("AB10 首帧绘制后经事件循环自动解锁（行为级）", ok_ab10,
           f"ready={ov2._ready} cursor={ov2.cursor().shape()}")
    ov2.close()

    # AB11 README 仍保留 v28 预热特性描述（历史版本记录，不写死当前总数）
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ab11 = "v28" in readme and "预热" in readme
    record("AB11 README 保留 v28 预热特性记录", ok_ab11,
           f"v28={'v28' in readme} warmup={'预热' in readme}")


def test_v31_sticky_tools_and_single_instance() -> None:
    print("\n--- Stage AC: v31 工具粘滞 + 单实例不弹框 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPoint, QRect
    from PySide6.QtGui import QImage, QMouseEvent
    from PySide6.QtWidgets import QApplication

    import snap as snapmod
    from snapeditor import Overlay, Toolbar
    from snap_editor import Canvas

    def mk_ev(typ, p: QPoint, button=Qt.LeftButton):
        return QMouseEvent(typ, QPoint(p), QPoint(p), button,
                           button, Qt.NoModifier)

    # AC1 工具条：点不同工具=切换；再点当前工具=取消回 select
    tb = Toolbar(None)
    tb._on_tool("arrow")
    ok_ac1a = tb.current == "arrow" and tb._buttons["arrow"].isChecked()
    tb._on_tool("arrow")  # 再次点击同一工具 → 取消
    ok_ac1b = tb.current == "select" and not tb._buttons["arrow"].isChecked()
    tb._on_tool("rect")
    ok_ac1c = tb.current == "rect" and tb._buttons["rect"].isChecked()
    record("AC1 工具条切换/再次点击取消/切回选择", ok_ac1a and ok_ac1b and ok_ac1c,
           f"a={ok_ac1a} b={ok_ac1b} c={ok_ac1c}")
    tb.close()

    # AC2 行为级 Canvas：画完一个箭头仍保持 arrow 工具，可接着画第二个
    base = make_image(160, 100)
    cv = Canvas(base, [], None)
    cv._set_tool("arrow")
    # 第一个箭头
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(60, 60)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(60, 60)))
    after_first = (len(cv.shapes), cv._tool)
    # 第二个箭头（同一次工具会话内）
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(80, 30)))
    cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(130, 70)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(130, 70)))
    after_second = (len(cv.shapes), cv._tool)
    ok_ac2 = (
        after_first == (1, "arrow")
        and after_second == (2, "arrow")
    )
    record("AC2 Canvas 连续画两个箭头且保持工具", ok_ac2,
           f"first={after_first} second={after_second}")
    cv.close()

    # AC3 行为级 Overlay：画完矩形仍保持 rect 工具（遮罩内粘滞同样生效）
    ov = Overlay(QImage(200, 120, QImage.Format_RGB32), dpr=1.0)
    ov.setGeometry(0, 0, 200, 120)
    ov._mode = "editing"             # 选区确认后的编辑态，允许选区内绘制
    ov._tool = "rect"
    ov.sel = QRect(0, 0, 200, 120)
    ov.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    ov.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(60, 60)))
    ov.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(60, 60)))
    ok_ac3 = len(ov.shapes) == 1 and ov._tool == "rect"
    record("AC3 Overlay 画完矩形保持 rect 工具", ok_ac3,
           f"shapes={len(ov.shapes)} tool={ov._tool}")

    # AC4 右键结束粘滞：Overlay 右键回 select、不取消截图
    ov.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(100, 90),
                             Qt.RightButton))
    ok_ac4 = ov._tool == "select" and ov.sel is not None
    record("AC4 Overlay 右键结束工具回 select 且不取消截图", ok_ac4,
           f"tool={ov._tool} sel={ov.sel}")
    ov.close()

    # AC5 行为级 Canvas：右键结束工具回 select，编辑器不关
    cv2 = Canvas(make_image(160, 100), [], None)
    cv2._set_tool("ellipse")
    cv2.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(30, 30),
                              Qt.RightButton))
    ok_ac5 = cv2._tool == "select" and cv2.isVisible() is False  # 未建立窗口，仅验证工具态
    record("AC5 Canvas 右键结束工具回 select", ok_ac5,
           f"tool={cv2._tool}")
    cv2.close()

    # AC6 文字提交后保持文字工具（两处源码接线）
    src_ov_commit = inspect.getsource(Overlay._commit_text)
    src_cv_commit = inspect.getsource(Canvas._commit_text)
    ok_ac6 = (
        "_set_tool(\"select\")" not in src_ov_commit
        and "_set_tool(\"select\")" not in src_cv_commit
    )
    record("AC6 文字提交后不切回 select（覆盖两编辑器）", ok_ac6,
           f"ov={'select' in src_ov_commit} cv={'select' in src_cv_commit}")

    # AC7 绘制完成后不切回 select（两处 mouseReleaseEvent 源码）
    src_ov_rel = inspect.getsource(Overlay.mouseReleaseEvent)
    src_cv_rel = inspect.getsource(Canvas.mouseReleaseEvent)
    ok_ac7 = (
        "self.toolbar._on_tool(\"select\")" not in src_ov_rel
        and "self.toolbar._on_tool(\"select\")" not in src_cv_rel
    )
    record("AC7 绘制完成不切回 select（覆盖两编辑器）", ok_ac7,
           f"ov={'on_tool' in src_ov_rel} cv={'on_tool' in src_cv_rel}")

    # AC8 单实例：默认路径不弹对话框，signal_existing 后直接返回 False
    src_resolve = inspect.getsource(snapmod._resolve_existing_instance)
    default_block = src_resolve.split("if not restart:")[1].split("killed =")[0]
    ok_ac8 = (
        "MessageBoxW" not in default_block
        and "return False" in default_block
        and "signal_existing()" in src_resolve
    )
    record("AC8 单实例默认唤醒不弹框、直接退出新进程", ok_ac8,
           f"no_dialog={'MessageBoxW' not in default_block} "
           f"returns_false={'return False' in default_block}")

    # AC9 显式 --restart 仍保留重启链路
    restart_block = src_resolve.split("killed =")[1]
    ok_ac9 = "kill_recorded" in restart_block and "return True" in restart_block
    record("AC9 显式 --restart 保留强制重启链路", ok_ac9,
           f"kill={'kill_recorded' in restart_block}")

    # AC10 7 种绘制工具都在 TOOLS 中（粘滞覆盖全部标注命令）
    from snapeditor import TOOLS
    tool_keys = {k for k, _ in TOOLS}
    need = {"rect", "ellipse", "arrow", "line", "pen", "mosaic", "text"}
    ok_ac10 = need.issubset(tool_keys)
    record("AC10 七种标注工具全部纳入粘滞", ok_ac10,
           f"tools={sorted(tool_keys)}")

    # AC11 README 同步到 v31 / 工具粘滞与单实例行为
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ac11 = (
        "v31" in readme
        and "粘滞" in readme
        and "不再弹" in readme
    )
    record("AC11 README 同步 v31 工具粘滞与单实例行为", ok_ac11,
           f"v31={'v31' in readme} sticky={'粘滞' in readme} "
           f"nodlg={'不再弹' in readme}")


# ---------------------------------------------------------------------------
def test_v32_pen_smoothing() -> None:
    print("\n--- Stage AD: v32 画笔笔迹平滑 ---")
    from pathlib import Path
    import random

    from PySide6.QtCore import QEvent, QPoint, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication

    from snapeditor import _smooth_polyline

    def mk_ev(typ, p: QPoint, button=Qt.LeftButton):
        return QMouseEvent(typ, QPoint(p), QPoint(p), button,
                           button, Qt.NoModifier)

    # AD1 平滑函数存在，返回 QPainterPath 且首尾锚点精确
    path = _smooth_polyline(QPointF(0, 0), [QPointF(10, 5), QPointF(20, 0)],
                            QPointF(30, 5))
    ok_ad1 = (
        hasattr(path, "elementCount") and path.elementCount() > 0
        and path.pointAtPercent(0) == QPointF(0, 0)
        and path.pointAtPercent(1) == QPointF(30, 5)
    )
    record("AD1 平滑路径首尾锚点精确保留", ok_ad1,
           f"start={path.pointAtPercent(0)} end={path.pointAtPercent(1)}")

    # AD2 路径含有曲线段（不再是逐点直线折线）
    types = [path.elementAt(i).type for i in range(path.elementCount())]
    has_curve = any("CurveTo" in str(t) for t in types)
    record("AD2 画笔路径使用贝塞尔曲线段", has_curve,
           f"types={[str(t).split('.')[-1] for t in types]}")

    # AD3 行为级：模拟真实手抖（水平线 ±2px 高频抖动），平滑后相邻抖动明显下降
    random.seed(7)
    shaky = [QPointF(0, 100)]
    x = 0
    for _ in range(30):
        x += 3
        shaky.append(QPointF(x, 100 + random.choice([-2, -1, -1, 0, 0, 0, 1, 1, 2])))
    sm = _smooth_polyline(shaky[0], shaky[1:-1], shaky[-1])
    curve_pts = [sm.pointAtPercent(i / 60) for i in range(61)]

    def avg_dy(seq):
        return sum(abs(seq[i + 1].y() - seq[i].y()) for i in range(len(seq) - 1)) / (len(seq) - 1)

    raw_jitter, smooth_jitter = avg_dy(shaky), avg_dy(curve_pts)
    ok_ad3 = smooth_jitter < raw_jitter * 0.5
    record("AD3 手抖锯齿被平顺（相邻抖动降幅>50%）", ok_ad3,
           f"raw={raw_jitter:.2f}px smooth={smooth_jitter:.2f}px")

    # AD4 两个编辑器 mouseMove 都做了最小间距过滤（丢弃几乎重合的采样点）
    import inspect
    from snapeditor import Overlay as Ovl
    from snap_editor import Canvas as Cvs
    src_ov = inspect.getsource(Ovl.mouseMoveEvent)
    src_cv = inspect.getsource(Cvs.mouseMoveEvent)
    ok_ad4 = (
        "manhattanLength() >= pen_smooth_min_step()" in src_ov
        and "manhattanLength() >= pen_smooth_min_step()" in src_cv
    )
    record("AD4 两编辑器采集端都过滤重合抖动点", ok_ad4,
           f"overlay={'pen_smooth_min_step' in src_ov} canvas={'pen_smooth_min_step' in src_cv}")

    # AD5 行为级：密集微抖点被真实丢弃（1px 步进只保留间隔>=2的点）
    cv = Canvas(make_image(200, 120), [], None)
    cv._set_tool("pen")
    cv.mousePressEvent(mk_ev(QEvent.Type.MouseButtonPress, QPoint(20, 20)))
    for dx in range(1, 11):  # 每步只移动 1px
        cv.mouseMoveEvent(mk_ev(QEvent.Type.MouseMove, QPoint(20 + dx, 20)))
    cv.mouseReleaseEvent(mk_ev(QEvent.Type.MouseButtonRelease, QPoint(30, 20)))
    stored = cv.shapes[0].points if cv.shapes else []
    # 起点 + 每隔 2px 一个 ≈ 6 个点，而非 11 个
    ok_ad5 = 4 <= len(stored) <= 7
    record("AD5 1px 微抖采样点被丢弃", ok_ad5,
           f"stored={len(stored)} pts={[ (p.x(),p.y()) for p in stored ]}")
    cv.close()

    # AD6 画笔箭头仍可用（平滑没有破坏端点切线/箭头）
    base = make_image(200, 120)
    pts = [QPointF(30, 60), QPointF(80, 40), QPointF(160, 60)]
    plain = Canvas(base, [__import__("snapeditor").Shape(
        kind="pen", points=[QPoint(int(p.x()), int(p.y())) for p in pts],
        color=QColor(255, 0, 0), width=3)], None).compose()
    arrow = Canvas(base, [__import__("snapeditor").Shape(
        kind="pen", points=[QPoint(int(p.x()), int(p.y())) for p in pts],
        color=QColor(255, 0, 0), width=3, pen_arrow_end=True)], None).compose()
    diff = 0
    for yy in range(35, 85):
        for xx in range(140, 180):
            if plain.pixelColor(xx, yy) != arrow.pixelColor(xx, yy):
                diff += 1
    record("AD6 平滑后画笔端点箭头仍正常", diff > 20, f"箭头差异像素={diff}")

    # AD7 README 同步到 v32
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ad7 = "v32" in readme and "平滑" in readme and "锯齿" in readme
    record("AD7 README 同步 v32 画笔平滑", ok_ad7,
           f"v32={'v32' in readme} smooth={'平滑' in readme}")


# ---------------------------------------------------------------------------
def test_v33_pen_smooth_levels() -> None:
    print("\n--- Stage AE: v33 画笔平滑档位可调 ---")
    import inspect
    import os
    import random
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF

    import hotkeys
    import snapeditor
    from snapeditor import (
        PEN_SMOOTH_LEVELS, PEN_SMOOTH_DEFAULT,
        get_pen_smooth, set_pen_smooth, pen_smooth_min_step,
        _smooth_polyline,
    )

    # AE1 四档齐全，默认中等
    ok_ae1 = (
        tuple(PEN_SMOOTH_LEVELS) == ("off", "low", "medium", "high")
        and PEN_SMOOTH_DEFAULT == "medium"
        and hotkeys.PEN_SMOOTH_LEVELS == PEN_SMOOTH_LEVELS
    )
    record("AE1 四档齐全且两模块档位一致，默认中等", ok_ae1,
           f"levels={PEN_SMOOTH_LEVELS} default={PEN_SMOOTH_DEFAULT}")

    # AE2 非法档位回退默认，且不崩溃
    before = get_pen_smooth()
    ok_ae2 = set_pen_smooth("bogus") is False and get_pen_smooth() == PEN_SMOOTH_DEFAULT
    set_pen_smooth(before)   # 还原，避免影响后续测试
    record("AE2 非法档位回退默认", ok_ae2, f"now={get_pen_smooth()}")

    # AE3 采集端最小间距随档位：关闭=1（不丢点），其它=2
    set_pen_smooth("off")
    step_off = pen_smooth_min_step()
    set_pen_smooth("high")
    step_high = pen_smooth_min_step()
    set_pen_smooth(PEN_SMOOTH_DEFAULT)
    ok_ae3 = step_off == 1 and step_high == 2
    record("AE3 关闭档不丢采样点，其它档去抖", ok_ae3,
           f"off={step_off} high={step_high}")

    # AE4 行为级：四档平滑强度递增（曲率单调下降）
    random.seed(7)
    pts = [QPointF(0, 100)]
    x = 0
    for _ in range(30):
        x += 3
        pts.append(QPointF(x, 100 + random.choice([-2, -1, -1, 0, 0, 0, 1, 1, 2])))

    def curvature(seq):
        return sum(abs(seq[i + 1].y() - 2 * seq[i].y() + seq[i - 1].y())
                   for i in range(1, len(seq) - 1))

    curv = {}
    for lv, radius in (("off", 0), ("low", 0), ("medium", 1), ("high", 2)):
        if lv == "off":
            seq = [QPointF(p) for p in pts]           # 原始折线
        else:
            path = _smooth_polyline(pts[0], pts[1:-1], pts[-1], radius=radius)
            seq = [path.pointAtPercent(i / 90) for i in range(91)]
        curv[lv] = curvature(seq)
    ok_ae4 = (
        curv["off"] > curv["low"] > curv["medium"] > curv["high"]
        and curv["medium"] < curv["low"] * 0.6   # 默认明显比旧版(low)平滑
    )
    record("AE4 四档曲率递减，默认比旧版明显更平滑", ok_ae4,
           f"off={curv['off']:.1f} low={curv['low']:.1f} "
           f"med={curv['medium']:.1f} high={curv['high']:.1f}")

    # AE5 持久化往返（临时配置目录，不污染真实配置）
    with tempfile.TemporaryDirectory() as td:
        os.environ["SNAPTOOL_HOME"] = td
        try:
            defaults = hotkeys.load_pen_smooth()
            roundtrip = {}
            for lv in PEN_SMOOTH_LEVELS:
                hotkeys.save_pen_smooth(lv)
                roundtrip[lv] = hotkeys.load_pen_smooth()
            # 损坏值回退
            (Path(td) / "settings.json").write_text(
                '{"pen_smooth":"garbage"}', encoding="utf-8")
            fallback = hotkeys.load_pen_smooth()
        finally:
            os.environ.pop("SNAPTOOL_HOME", None)
    ok_ae5 = (
        defaults == PEN_SMOOTH_DEFAULT
        and all(roundtrip[lv] == lv for lv in PEN_SMOOTH_LEVELS)
        and fallback == PEN_SMOOTH_DEFAULT
    )
    record("AE5 平滑档位持久化往返与损坏回退", ok_ae5,
           f"defaults={defaults} roundtrip={roundtrip} fallback={fallback}")

    # AE6 菜单接线：主窗口有子菜单、四档 action、点击发信号
    from snapui import MainWindow, make_icon, PEN_SMOOTH_LABELS
    mw = MainWindow(make_icon(), __import__("hotkeys").Hotkey(),
                    "rect", Path("."), "medium")
    fired = []
    mw.pen_smooth_changed.connect(lambda lv: fired.append(lv))
    ok_ae6a = (
        "pen_smooth" in mw._menus
        and set(mw._pen_smooth_actions) == set(PEN_SMOOTH_LEVELS)
        and mw._pen_smooth_actions["medium"].isChecked()
    )
    mw._on_pen_smooth("high")
    ok_ae6b = fired == ["high"] and mw._pen_smooth == "high"
    record("AE6 设置菜单四档勾选与信号", ok_ae6a and ok_ae6b,
           f"menu={ok_ae6a} signal={fired}")
    mw.close()

    # AE7 App 启动时读取配置并应用；菜单改动即时生效
    import snap as snapmod
    ok_ae7 = (
        "set_pen_smooth(self.pen_smooth)" in inspect.getsource(snapmod.App.__init__)
        and "pen_smooth_changed.connect(self._on_pen_smooth_changed)"
        in inspect.getsource(snapmod.App.__init__)
        and "save_pen_smooth(level)" in inspect.getsource(snapmod.App._on_pen_smooth_changed)
    )
    record("AE7 App 启动应用+菜单改动持久化的接线", ok_ae7,
           f"apply={'set_pen_smooth(self.pen_smooth)' in inspect.getsource(snapmod.App.__init__)}")

    # AE8 i18n：新增文案 8 语言齐全，占位符一致
    from i18n_data import _ROWS, LANGS
    need_keys = ("画笔平滑度", "关闭（原始线条）", "轻度", "中等", "强",
                 "画笔平滑度已设为：{level}")
    bad = []
    for k in need_keys:
        row = _ROWS.get(k)
        if not row or len(row) != len(LANGS) or any(not s for s in row):
            bad.append(k)
    row = _ROWS.get("画笔平滑度已设为：{level}", ())
    if any("{level}" not in s for s in row):
        bad.append("占位符{level}")
    record("AE8 平滑度相关文案 8 语言齐全且占位符一致", not bad, f"bad={bad}")

    # AE9 README 同步到 v33
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ae9 = "v33" in readme and "平滑度" in readme and "档" in readme
    record("AE9 README 同步 v33 可调平滑度", ok_ae9,
           f"v33={'v33' in readme} level={'平滑度' in readme}")


# ---------------------------------------------------------------------------
def test_v34_pin_to_desktop() -> None:
    print("\n--- Stage AF: v34 贴图钉在桌面 ---")
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtGui import QImage, QColor

    from pinwindow import PinWindow, MIN_SCALE, MAX_SCALE, OPACITY_STEPS
    from snapeditor import Overlay, Toolbar
    import hotkeys

    img = make_image(400, 300)

    # AF1 PinWindow 基本属性：尺寸、缩放、透明度、置顶、关闭信号
    pin = PinWindow(img)
    ok_af1a = (pin.width() >= 400 and pin.height() >= 300 and pin.scale == 1.0
               and pin.opacity_pct == 100 and pin.always_on_top is True)
    closed = []
    pin.closed.connect(lambda: closed.append(1))
    pin.zoom(1)
    zin = pin.scale
    pin.zoom(-1)
    zout = pin.scale
    pin.set_opacity(50)
    op50 = pin.opacity_pct
    pin.set_always_on_top(False)
    top_off = pin.always_on_top
    pin.close()
    ok_af1b = (zin > 1.0 and abs(zout - 1.0) < 1e-6 and op50 == 50
               and top_off is False and closed == [1])
    record("AF1 浮窗属性/缩放/透明度/置顶/关闭信号", ok_af1a and ok_af1b,
           f"zin={zin:.2f} zout={zout:.2f} op={op50} top={top_off} closed={closed}")

    # AF2 缩放钳制在 [MIN_SCALE, MAX_SCALE]
    pin2 = PinWindow(img)
    pin2.set_scale(9999)
    hi = pin2.scale
    pin2.set_scale(0.0001)
    lo = pin2.scale
    pin2.close()
    record("AF2 缩放上下限钳制", abs(hi - MAX_SCALE) < 1e-6 and abs(lo - MIN_SCALE) < 1e-6,
           f"hi={hi} lo={lo} range=[{MIN_SCALE},{MAX_SCALE}]")

    # AF3 透明度档位齐全且 set_opacity 钳制
    pin3 = PinWindow(img)
    applied = [pin3.set_opacity(p) for p in OPACITY_STEPS]
    clamped_hi = pin3.set_opacity(500)
    clamped_lo = pin3.set_opacity(-5)
    pin3.close()
    ok_af3 = (applied == list(OPACITY_STEPS) and clamped_hi == 100 and clamped_lo == 5)
    record("AF3 透明度档位与钳制", ok_af3,
           f"applied={applied} clamp=({clamped_hi},{clamped_lo})")

    # AF4 拖动移动改窗口位置
    pin4 = PinWindow(img)
    pin4.move(100, 100)
    before = pin4.pos()
    from PySide6.QtGui import QMouseEvent
    press = QMouseEvent(QEvent.Type.MouseButtonPress, QPoint(20, 20), QPoint(20, 20),
                        QPoint(120, 120), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    pin4.mousePressEvent(press)
    move = QMouseEvent(QEvent.Type.MouseMove, QPoint(60, 50), QPoint(60, 50),
                       QPoint(160, 150), Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    pin4.mouseMoveEvent(move)
    after = pin4.pos()
    pin4.close()
    ok_af4 = after.x() == before.x() + 40 and after.y() == before.y() + 30
    record("AF4 左键拖动移动浮窗", ok_af4,
           f"before=({before.x()},{before.y()}) after=({after.x()},{after.y()})")

    # AF5 右键菜单含全部动作
    pin5 = PinWindow(img)
    menu = pin5._build_menu()
    texts = [a.text() for a in menu.actions()]
    submenus = [a.menu() for a in menu.actions() if a.menu() is not None]
    op_texts = [a.text() for a in submenus[0].actions()] if submenus else []
    pin5.close()
    ok_af5 = (
        any("复制" in x for x in texts)
        and any("另存" in x for x in texts)
        and any("置顶" in x for x in texts)
        and any("重置" in x for x in texts)
        and any("关闭" in x for x in texts)
        and op_texts == [f"{p}%" for p in OPACITY_STEPS]
    )
    record("AF5 右键菜单动作齐全", ok_af5,
           f"actions={texts} op={op_texts}")

    # AF6 工具条/遮罩：确认阶段有「钉在桌面」按钮，且连接 pin_requested
    tb = Toolbar(None, exclude=("顺旋", "逆旋", "左右", "上下"))
    tb.set_confirm_mode(True)
    pin_btn = tb._actions.get("钉在桌面")
    # 父工具条未 show，isVisible() 恒 False；用 isHidden() 判断显式显隐
    ok_af6a = pin_btn is not None and not pin_btn.isHidden()
    # v41：编辑器底部 Dock 不再重复钉在桌面 / 复制（顶部图标栏已有），
    # 但按钮对象仍在、信号仍连着，顶部按钮照常可用。
    from snap_editor import Canvas as _Canvas
    ed_tb = _Canvas(make_image(20, 20), [], None).toolbar
    ed_pin = ed_tb._actions.get("钉在桌面")
    ok_af6b = ed_pin is not None and ed_pin.isHidden()
    ov = Overlay(img, 1.0)
    ok_af6c = hasattr(ov, "pin_requested") and "钉在桌面" in tb._tip_keys.get("action:钉在桌面", "钉在桌面")
    # 行为级：模拟选区后点钉按钮 → 发 pin_requested
    ov.resize(600, 500)
    ov.sel = __import__("PySide6").QtCore.QRect(50, 50, 200, 150)
    fired = []
    ov.pin_requested.connect(lambda q: fired.append((q.width(), q.height())))
    ov._pin_only()
    ok_af6d = len(fired) == 1 and fired[0] == (200, 150)
    record("AF6 工具条/遮罩钉在桌面按钮与信号",
           ok_af6a and ok_af6b and ok_af6c and ok_af6d,
           f"btn={ok_af6a}/{ok_af6b} sig={ok_af6c} fired={fired}")

    # AF7 编辑器：Canvas/EditorWindow 有 pin_requested 且菜单项存在
    from snap_editor import Canvas, EditorWindow
    cv = Canvas(img, [], None)
    ok_af7a = hasattr(cv, "pin_requested")
    ew = EditorWindow(img, [], Path("."))
    ok_af7b = hasattr(ew, "pin_requested") and "钉在桌面" in ew._FILE_TEXTS
    ew.close()
    record("AF7 编辑器钉在桌面接线", ok_af7a and ok_af7b,
           f"canvas={ok_af7a} editor={ok_af7b}")

    # AF8 贴图热键持久化往返 + 默认值
    with tempfile.TemporaryDirectory() as td:
        os.environ["SNAPTOOL_HOME"] = td
        try:
            default_pin = hotkeys.load_pin_hotkey()
            hk = hotkeys.Hotkey(hotkeys.MOD_CONTROL | hotkeys.MOD_ALT, 0x50)
            saved = hotkeys.save_pin_hotkey(hk)
            loaded = hotkeys.load_pin_hotkey()
            (Path(td) / "settings.json").write_text(
                '{"pin_hotkey":{"mods":999,"vk":0}}', encoding="utf-8")
            fallback = hotkeys.load_pin_hotkey()
        finally:
            os.environ.pop("SNAPTOOL_HOME", None)
    ok_af8 = (
        default_pin.vk == 0x50 and default_pin.mods == (hotkeys.MOD_CONTROL | hotkeys.MOD_SHIFT)
        and saved is True and loaded == hk and fallback.vk == 0x50
    )
    record("AF8 贴图热键默认/持久化/非法回退", ok_af8,
           f"default={default_pin.label()} roundtrip={loaded.label()} fallback={fallback.label()}")

    # AF9 App 四入口接线（源码级）+ PinWindow 列表管理
    import inspect
    import snap as snapmod
    src_init = inspect.getsource(snapmod.App.__init__)
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    src_open_ed = inspect.getsource(snapmod.App._open_editor)
    ok_af9a = (
        "pin_hotkey" in src_init
        and "self.pins" in src_init
        and "self.overlay.pin_requested.connect(self._on_pin_requested)" in src_begin
        and "editor.pin_requested.connect(self._on_editor_pin)" in src_open_ed
        and "pin_clipboard" in src_init
    )
    # 行为级：_pin_image 建浮窗并加入列表，关闭后从列表移除
    #   用 __new__ 避免完整构造（注册全局热键 / 显示窗口 / 单实例锁干扰）
    q = snapmod.App.__new__(snapmod.App)
    q.app = QApplication.instance()
    q.pins = []
    before_n = len(q.pins)
    pinx = q._pin_image(make_image(50, 40))
    after_n = len(q.pins)
    pinx.close()
    q.app.processEvents()
    after_close = len(q.pins)
    ok_af9b = before_n == 0 and after_n == 1 and after_close == 0
    record("AF9 App 四入口接线与浮窗列表管理", ok_af9a and ok_af9b,
           f"wiring={ok_af9a} list={before_n}->{after_n}->{after_close}")

    # AF10 i18n：新文案 8 语言齐全且占位符一致
    from i18n_data import _ROWS, LANGS
    need_keys = (
        "钉在桌面", "贴图", "贴出剪贴板图片", "设置贴图热键…", "设置贴图热键 - {app}",
        "贴图热键已改为 {label}", "已把截图钉在桌面  {w}×{h}",
        "已把剪贴板图片钉在桌面  {w}×{h}", "剪贴板里没有图片，无法贴图。",
        "复制图片", "另存为…", "透明度", "保持置顶", "重置大小", "关闭贴图",
        "贴图用法", "贴图操作",
    )
    bad = []
    for k in need_keys:
        row = _ROWS.get(k)
        if not row or len(row) != len(LANGS) or any(not s for s in row):
            bad.append(k)
    for k, ph in (("设置贴图热键 - {app}", "{app}"),
                  ("贴图热键已改为 {label}", "{label}"),
                  ("已把截图钉在桌面  {w}×{h}", "{w}")):
        if any(ph not in s for s in _ROWS.get(k, ())):
            bad.append(k + ph)
    record("AF10 贴图相关文案 8 语言齐全且占位符一致", not bad, f"bad={bad}")

    # AF11 README 同步 v34
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_af11 = "v34" in readme and "贴图钉在桌面" in readme
    record("AF11 README 同步 v34 贴图钉在桌面", ok_af11,
           f"v34={'v34' in readme} pin={'贴图钉在桌面' in readme}")


def test_v35_window_capture_accuracy() -> None:
    print("\n--- Stage AG: v35 窗口截图准确性修复 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect
    from PySide6.QtGui import QImage, QMouseEvent
    from PIL import Image

    import snapback as sb
    import snap as snapmod
    from snapeditor import Overlay

    base = make_image(320, 240)

    # AG1 类名黑名单：正常窗口放行，菜单/提示/任务栏/桌面/输入法一律拒绝
    deny_exact = [
        sb.is_pickable_window_class(c)
        for c in ("#32768", "tooltips_class32", "Shell_TrayWnd",
                  "Progman", "WorkerW")
    ]
    deny_sub = [
        sb.is_pickable_window_class(c)
        for c in ("IMEUI", "SogouIME", "CandidateList", "输入法窗口")
    ]
    ok_ag1 = (
        sb.is_pickable_window_class("Chrome_WidgetWin_1")
        and sb.is_pickable_window_class("")
        and not any(deny_exact) and not any(deny_sub)
    )
    record("AG1 窗口类名黑名单过滤", ok_ag1,
           f"allow={sb.is_pickable_window_class('Chrome_WidgetWin_1')} "
           f"deny_exact={deny_exact} deny_sub={deny_sub}")

    # AG2 Z 序优先：最前面的大窗口胜过被点中的小窗口（旧逻辑会选小的）
    big_top = sb.WindowInfo(sb.ScreenRect(0, 0, 1000, 800), "Top", 1, z=0)
    small_bottom = sb.WindowInfo(sb.ScreenRect(100, 100, 200, 200), "Bottom", 2, z=5)
    picked = sb.pick_top_window([big_top, small_bottom])
    ok_ag2 = picked is big_top and sb.pick_top_window([]) is None
    record("AG2 窗口选择改为 Z 序优先（不再取最小面积）", ok_ag2,
           f"picked={picked.title if picked else None}")

    # AG3 WindowInfo.dpr：DPI → 缩放比
    ok_ag3 = (
        abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=96).dpr - 1.0) < 1e-9
        and abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=144).dpr - 1.5) < 1e-9
        and abs(sb.WindowInfo(sb.ScreenRect(0, 0, 1, 1), "", 0, dpi=0).dpr - 1.0) < 1e-9
    )
    record("AG3 WindowInfo.dpr 换算（含损坏回退）", ok_ag3, "96->1.0 144->1.5 0->1.0")

    # AG4 Win32 辅助函数在无有效句柄 / 无显示器信息时安全降级
    ok_ag4 = (
        sb.foreground_window(0) is False
        and isinstance(sb.monitor_physical_rects(), list)
    )
    record("AG4 foreground_window / 显示器枚举安全降级", ok_ag4,
           f"fg0={sb.foreground_window(0)} monitors={sb.monitor_physical_rects()}")

    # AG5 混合 DPI 纯换算：主屏 150%、副屏物理原点偏移、无显示器信息回退
    mons = [sb.ScreenRect(0, 0, 1920, 1080), sb.ScreenRect(1920, 0, 1024, 768)]
    p_main = snapmod.physical_from_screen(QPoint(100, 50), QRect(0, 0, 1280, 720),
                                          1.5, mons, 1.0)
    p_second = snapmod.physical_from_screen(QPoint(1300, 100), QRect(1280, 0, 683, 384),
                                            1.5, mons, 1.0)
    p_fallback = snapmod.physical_from_screen(QPoint(100, 50), QRect(0, 0, 800, 800),
                                              2.0, [], 1.0)
    ok_ag5 = p_main == (150, 75) and p_second == (1950, 150) and p_fallback == (200, 100)
    record("AG5 混合 DPI 物理坐标换算", ok_ag5,
           f"main={p_main} second={p_second} fallback={p_fallback}")

    # AG6 _pick_window 附带 hwnd，并走新的坐标换算
    holder = snapmod.App.__new__(snapmod.App)
    ov_pick = Overlay(base, dpr=1.0)
    ov_pick.resize(400, 200)
    ov_pick.move(-100, -20)
    holder.overlay = ov_pick
    orig_win = sb.window_rect_at
    sb.window_rect_at = lambda x, y: sb.WindowInfo(
        sb.ScreenRect(0, 0, 400, 300), "T", 777, sb.ScreenRect(10, 30, 380, 260)
    )
    try:
        picked = holder._pick_window(QPoint(50, 50))
    finally:
        sb.window_rect_at = orig_win
    src_pick = inspect.getsource(snapmod.App._pick_window)
    ok_ag6 = (
        picked is not None and len(picked) == 3 and picked[2] == 777
        and "global_logical_to_physical" in src_pick
    )
    record("AG6 _pick_window 返回 hwnd 且用新坐标换算", ok_ag6,
           f"len={len(picked) if picked else 0} hwnd={picked[2] if picked else None}")

    # AG7 update_base 原子替换底图与预生成图；空图拒绝
    ov_base = Overlay(base, dpr=2.0)
    fresh = make_image(80, 60)
    changed = ov_base.update_base(fresh)
    ok_ag7 = (
        changed is True and ov_base.base is fresh
        and ov_base.base_logical.width() == 40 and ov_base.base_logical.height() == 30
        and ov_base.dim_logical.width() == 40
        and ov_base.update_base(QImage()) is False
    )
    record("AG7 Overlay.update_base 原子替换底图", ok_ag7,
           f"changed={changed} logical={ov_base.base_logical.width()}x{ov_base.base_logical.height()}")

    # AG8 重抓回调：正常调用 + 未设置回调 + 异常降级（保留旧底图）
    fired: list[int] = []
    ov_rg = Overlay(base, dpr=1.0)
    ov_rg.set_window_regrab(lambda h: fired.append(h) or make_image(60, 40))
    ok_rg1 = ov_rg._regrab_for_window(999) is True and fired == [999] and ov_rg.base.width() == 60
    ov_no = Overlay(base, dpr=1.0)
    ok_rg2 = ov_no._regrab_for_window(1) is False
    ov_err = Overlay(base, dpr=1.0)

    def _boom(_h):
        raise RuntimeError("grab failed")
    ov_err.set_window_regrab(_boom)
    ok_rg3 = ov_err._regrab_for_window(1) is False and ov_err.base is base
    record("AG8 重抓回调调用与异常降级", ok_rg1 and ok_rg2 and ok_rg3,
           f"fired={fired} no_cb={ok_rg2} fallback={ok_rg3}")

    # AG9 _update_hover 保存 hwnd（新 3 元组 + 旧 2 元组兼容）
    ov_hover = Overlay(base, dpr=1.0)
    ov_hover.resize(300, 200)
    ov_hover.set_capture_mode("window", lambda p: (QRect(10, 10, 100, 80), "Title", 321))
    ov_hover._update_hover(QPoint(50, 50), force=True)
    ok_h1 = ov_hover._hover_hwnd == 321 and ov_hover._hover_rect == QRect(10, 10, 100, 80)
    ov_hover._window_picker = lambda p: (QRect(20, 20, 50, 50), "Old")
    ov_hover._update_hover(QPoint(30, 30), force=True)
    ok_h2 = ov_hover._hover_hwnd == 0 and ov_hover._hover_rect == QRect(20, 20, 50, 50)
    record("AG9 _update_hover 记录 hwnd 且兼容旧签名", ok_h1 and ok_h2,
           f"new={ov_hover._hover_hwnd} legacy_ok={ok_h2}")

    # AG10 行为级：picking 点击 → 先重抓底图 → 再进入确认态
    ov_click = Overlay(base, dpr=1.0)
    ov_click.resize(400, 300)
    ov_click.set_capture_mode("window", lambda p: (QRect(20, 20, 200, 150), "W", 555))
    click_fired: list[int] = []
    ov_click.set_window_regrab(lambda h: click_fired.append(h) or make_image(120, 90))
    ev = QMouseEvent(QEvent.Type.MouseButtonPress, QPointF(50, 50),
                     Qt.MouseButton.LeftButton, Qt.MouseButton.LeftButton,
                     Qt.KeyboardModifier.NoModifier)
    ov_click.mousePressEvent(ev)
    ok_ag10 = (
        click_fired == [555] and ov_click._mode == "editing"
        and ov_click.base.width() == 120
    )
    record("AG10 点击窗口先重抓再确认（所见即所得）", ok_ag10,
           f"fired={click_fired} mode={ov_click._mode} base_w={ov_click.base.width()}")

    # AG11 App._regrab_window_base 端到端（mock 抓屏 / 前置 / 遮罩）
    q = snapmod.App.__new__(snapmod.App)
    q.app = QApplication.instance()

    class _FakeOverlay:
        def __init__(self):
            self.visible = True
            self.calls: list[str] = []

        def isVisible(self):
            return self.visible

        def hide(self):
            self.visible = False
            self.calls.append("hide")

        def show(self):
            self.visible = True
            self.calls.append("show")

        def raise_(self):
            self.calls.append("raise")

        def activateWindow(self):
            self.calls.append("activate")

    fake_ov = _FakeOverlay()
    q.overlay = fake_ov
    orig_grab, orig_fg = sb.grab_all_screens, sb.foreground_window
    fg_calls: list[int] = []
    sb.grab_all_screens = lambda: Image.new("RGB", (33, 22), (10, 20, 30))
    sb.foreground_window = lambda h: fg_calls.append(h) or True
    try:
        grabbed = q._regrab_window_base(888)
    finally:
        sb.grab_all_screens, sb.foreground_window = orig_grab, orig_fg
    ok_ag11 = (
        grabbed is not None and grabbed.width() == 33
        and fg_calls == [888]
        and fake_ov.calls == ["hide", "show", "raise", "activate"]
        and fake_ov.visible is True
    )
    record("AG11 App 重抓流程：前置/隐藏/抓屏/恢复", ok_ag11,
           f"size={grabbed.width()}x{grabbed.height()} fg={fg_calls} calls={fake_ov.calls}")

    # AG12 各入口接线（静态源码检查，防回归）
    src_begin = inspect.getsource(snapmod.App._begin_capture)
    src_mouse = inspect.getsource(Overlay.mousePressEvent)
    src_key = inspect.getsource(Overlay.keyPressEvent)
    ok_ag12 = (
        "set_window_regrab(self._regrab_window_base)" in src_begin
        and "_regrab_for_window(self._hover_hwnd)" in src_mouse
        and "_regrab_for_window(self._hover_hwnd)" in src_key
    )
    record("AG12 重抓回调四处接线", ok_ag12,
           f"begin={'set_window_regrab' in src_begin} "
           f"mouse={'_regrab_for_window' in src_mouse} key={'_regrab_for_window' in src_key}")

    # AG13 长截图不走重抓（它自行逐帧抓图）
    ov_long = Overlay(base, dpr=1.0)
    ov_long.set_long_mode(True, lambda p: QRect(0, 0, 10, 10))
    record("AG13 长截图模式不启用重抓", ov_long._window_regrab is None,
           f"regrab={ov_long._window_regrab}")

    # AG14 README 同步 v35
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ag14 = "v35" in readme and "窗口截图" in readme
    record("AG14 README 同步 v35 窗口截图修复", ok_ag14,
           f"v35={'v35' in readme} window={'窗口截图' in readme}")


# ---------------------------------------------------------------------------
# Stage AH — v36 取字跨行选择 + 编辑器光标「不画图显示箭头」
# ---------------------------------------------------------------------------
def test_v36_ocr_multiline_and_cursor() -> None:
    print("\n--- Stage AH: v36 取字跨行选择 + 光标修复 ---")
    import inspect
    from pathlib import Path

    from PySide6.QtCore import QEvent, QPointF, QRect, Qt
    from PySide6.QtGui import QKeyEvent, QMouseEvent

    from snapeditor import OcrLayer, Overlay

    def raw_mouse(typ: QEvent.Type, widget, lp: QPointF) -> QMouseEvent:
        """在 widget 本地坐标系造鼠标事件（取字层/遮罩都是本地坐标）。"""
        return QMouseEvent(typ, lp, lp, Qt.LeftButton, Qt.LeftButton,
                           Qt.NoModifier)

    base = make_image(1600, 900)
    ed = EditorWindow(base, [], None)
    ed.resize(1000, 680)
    ed.show()
    cv = ed.canvas
    cv._fit()

    lines = [
        {"text": "第一行文字", "box": [100, 80, 420, 120], "score": 0.98},
        {"text": "第二行文字", "box": [100, 200, 420, 240], "score": 0.95},
        {"text": "末行", "box": [600, 700, 900, 745], "score": 0.90},
    ]
    cv.show_ocr_lines(lines, "rapidocr")
    lay = cv.ocr_layer
    blocks = lay._ordered_blocks()
    ok_ah1 = (
        len(blocks) == 3
        and blocks[0].geometry().top() <= blocks[1].geometry().top()
        <= blocks[2].geometry().top()
    )
    record("AH1 行块按阅读顺序排列", ok_ah1,
           f"tops={[b.geometry().top() for b in blocks]}")

    # AH2 行块鼠标/焦点穿透，拖选统一由层接管
    ok_ah2 = (
        all(bool(b.testAttribute(Qt.WA_TransparentForMouseEvents)) for b in blocks)
        and all(b.focusPolicy() == Qt.NoFocus for b in blocks)
        and lay.focusPolicy() == Qt.StrongFocus
        and lay.cursor().shape() == Qt.IBeamCursor
    )
    record("AH2 行块鼠标穿透、层接管拖选", ok_ah2,
           f"transparent={[bool(b.testAttribute(Qt.WA_TransparentForMouseEvents)) for b in blocks]} "
           f"layer_cursor={lay.cursor().shape()}")

    # AH3 跨行拖选：按下→拖到第三行文字末端，三行都被选中，文本按行拼接
    # （取点贴文字：离屏/回退字体下块可能比文字宽，中心点会落在文字外）
    p0 = QPointF(blocks[0].geometry().left() + 6,
                 blocks[0].geometry().center().y())
    p2 = QPointF(blocks[2].geometry().right() - 4,
                 blocks[2].geometry().center().y())
    lay.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, lay, p0))
    lay.mouseMoveEvent(raw_mouse(QEvent.Type.MouseMove, lay, p2))
    sel_counts = [len(b.extraSelections()) for b in blocks]
    txt = lay._selection_text()
    ok_ah3 = (
        all(c == 1 for c in sel_counts)
        and txt == "第一行文字\n第二行文字\n末行"
    )
    record("AH3 跨行拖选高亮并按行拼接", ok_ah3,
           f"sel_counts={sel_counts} txt={txt!r}")

    # AH4 复制选区：内容进剪贴板并触发收起反馈
    lay.copy_selection()
    clip = QApplication.clipboard().text()
    ok_ah4 = clip == "第一行文字\n第二行文字\n末行" and lay._closing
    record("AH4 复制跨行选区到剪贴板", ok_ah4, f"clip={clip!r} closing={lay._closing}")

    # AH5 反向拖选（从下往上）与部分选区顺序无关
    cv.show_ocr_lines(lines, "rapidocr")
    lay2 = cv.ocr_layer
    b = lay2._ordered_blocks()
    lay2.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, lay2,
                                   QPointF(b[2].geometry().right() - 4,
                                           b[2].geometry().center().y())))
    lay2.mouseMoveEvent(raw_mouse(QEvent.Type.MouseMove, lay2,
                                  QPointF(b[0].geometry().left() + 6,
                                          b[0].geometry().center().y())))
    ok_ah5 = lay2._selection_text() == "第一行文字\n第二行文字\n末行"
    record("AH5 反向拖选结果一致", ok_ah5, f"txt={lay2._selection_text()!r}")

    # AH6 Ctrl+A 全选
    lay2.select_all()
    ok_ah6 = len(lay2._selection_text().splitlines()) == 3 and all(
        len(e.extraSelections()) == 1 for e in lay2._blocks
    )
    record("AH6 Ctrl+A 全选", ok_ah6, f"txt={lay2._selection_text()!r}")

    # AH7 双击选词：只选中所在行
    cv.show_ocr_lines(lines, "rapidocr")
    lay3 = cv.ocr_layer
    b3 = lay3._ordered_blocks()
    dbl = QMouseEvent(QEvent.Type.MouseButtonDblClick,
                      QPointF(b3[1].geometry().center()),
                      QPointF(b3[1].geometry().center()),
                      Qt.LeftButton, Qt.LeftButton, Qt.NoModifier)
    lay3.mouseDoubleClickEvent(dbl)
    mid_sels = b3[1].extraSelections()
    mid_sel = len(mid_sels) == 1
    others_clear = len(b3[0].extraSelections()) == 0 and len(b3[2].extraSelections()) == 0
    word_txt = mid_sels[0].cursor.selectedText() if mid_sel else ""
    ok_ah7 = mid_sel and others_clear and len(word_txt) > 0
    record("AH7 双击选词（仅所在行高亮）", ok_ah7, f"word={word_txt!r}")

    # AH8 空白处定位：取竖直方向最近的行块（Word 式隔空选行）
    gap_pt = QPointF((b3[0].geometry().left() + b3[1].geometry().left()) // 2 + 10,
                     (b3[0].geometry().bottom() + b3[1].geometry().top()) // 2)
    loc = lay3._locate(gap_pt.toPoint())
    ok_ah8 = loc is not None and loc[0] in (b3[0], b3[1])
    record("AH8 行间空白定位到最近行块", ok_ah8,
           f"nearest={'第一行' if loc and loc[0] is b3[0] else '第二行'}")

    # AH9 层级按键：Esc 关闭 / Ctrl+A 全选（焦点在层上）
    cv.show_ocr_lines(lines, "rapidocr")
    lay4 = cv.ocr_layer
    lay4.select_all()
    lay4.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_A,
                                 Qt.ControlModifier))
    ok_ah9a = all(len(e.extraSelections()) == 1 for e in lay4._blocks)
    lay4.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Escape,
                                 Qt.NoModifier))
    ok_ah9b = not cv._ocr_active()
    record("AH9 层内 Ctrl+A 全选 / Esc 关闭", ok_ah9a and ok_ah9b,
           f"ctrl_a={ok_ah9a} esc={ok_ah9b}")

    # AH10 画布光标：初始与悬停都是箭头，绘制按下时十字，松开回箭头
    ok_ah10a = cv.cursor().shape() == Qt.ArrowCursor
    cv._tool = "arrow"
    cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, QPoint(300, 300)))
    ok_ah10b = cv.cursor().shape() == Qt.ArrowCursor
    cv.mousePressEvent(mouse_event(QEvent.Type.MouseButtonPress, cv,
                                   QPoint(100, 100)))
    ok_ah10c = cv.cursor().shape() == Qt.CrossCursor and cv._mode == "drawing"
    cv.mouseReleaseEvent(mouse_event(QEvent.Type.MouseButtonRelease, cv,
                                     QPoint(400, 300)))
    ok_ah10d = cv.cursor().shape() == Qt.ArrowCursor
    record("AH10 画布：绘制时“+”，不画图箭头",
           ok_ah10a and ok_ah10b and ok_ah10c and ok_ah10d,
           f"init={ok_ah10a} hover={ok_ah10b} drawing={ok_ah10c} released={ok_ah10d}")

    # AH11 选择工具悬停空区域也用箭头（不再显示十字）
    cv._tool = "select"
    cv.mouseMoveEvent(mouse_event(QEvent.Type.MouseMove, cv, QPoint(500, 500)))
    ok_ah11 = cv.cursor().shape() == Qt.ArrowCursor
    record("AH11 选择工具空区域箭头", ok_ah11, f"cursor={cv.cursor().shape()}")

    # AH12 遮罩：绘图工具悬停箭头、按下十字、松开箭头；无选区框选仍十字
    ov = Overlay(base, dpr=1.0)
    ov.resize(400, 300)
    ov._ready = True
    ov.sel = QRect(30, 30, 260, 200)
    ov._mode = "editing"
    ov._confirm_mode = False
    ov._set_tool("arrow")
    ok_ah12a = ov.cursor().shape() == Qt.ArrowCursor
    ov.mousePressEvent(raw_mouse(QEvent.Type.MouseButtonPress, ov,
                                 QPointF(80, 80)))
    ok_ah12b = ov.cursor().shape() == Qt.CrossCursor and ov._mode == "drawing"
    ov.mouseReleaseEvent(raw_mouse(QEvent.Type.MouseButtonRelease, ov,
                                   QPointF(200, 160)))
    ok_ah12c = ov.cursor().shape() == Qt.ArrowCursor
    ov._set_tool("select")
    ok_ah12d = ov.cursor().shape() == Qt.SizeAllCursor  # 有选区的选择态
    record("AH12 遮罩：绘图箭头/绘制十字/松开箭头/框选仍十字",
           ok_ah12a and ok_ah12b and ok_ah12c and ok_ah12d,
           f"set={ok_ah12a} draw={ok_ah12b} rel={ok_ah12c} select={ok_ah12d}")

    # AH13 提示文案更新为跨行说法
    from i18n import t as _t
    import snapeditor as se_mod
    src = inspect.getsource(se_mod.OcrLayer.copy_selection)
    ok_ah13 = "可跨行" in src and "某一行" not in src
    record("AH13 复制提示文案更新（可跨行）", ok_ah13,
           f"hint={_t('请先用鼠标拖选文字（可跨行），或点「复制全部」')!r}")

    # AH14 README 同步 v36
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ah14 = "v36" in readme and "跨行" in readme
    record("AH14 README 同步 v36", ok_ah14,
           f"v36={'v36' in readme} cross={'跨行' in readme}")

    ed.close()


# ---------------------------------------------------------------------------
# Stage AI — v37 画笔箭头与曲线衔接处不再露白缝
# ---------------------------------------------------------------------------
def test_v37_pen_arrow_joint() -> None:
    print("\n--- Stage AI: v37 画笔端点箭头与曲线无缝衔接 ---")
    import math
    from pathlib import Path

    from PySide6.QtCore import QPointF
    from PySide6.QtGui import QColor, QImage, QPainter

    import snapeditor as se

    W = 16
    # 一段紧迫弧：切线方向与末端局部走向差得多，最容易在衔接处露缝
    pts = [QPointF(150 + 38 * math.cos(math.radians(d)),
                   150 - 38 * math.sin(math.radians(d)))
           for d in range(150, 16, -3)]

    def render(draw, bite=None, barb=None, width=W):
        old_bite, old_barb = se.PEN_ARROW_BITE, se.PEN_ARROW_BARB
        if bite is not None:
            se.PEN_ARROW_BITE = bite
        if barb is not None:
            se.PEN_ARROW_BARB = barb
        img = QImage(300, 300, QImage.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        draw(p, pts, QColor("#e01b1b"), width, "solid", False, True)
        p.end()
        se.PEN_ARROW_BITE, se.PEN_ARROW_BARB = old_bite, old_barb
        return img

    def red_mask(img):
        return [[img.pixelColor(x, y).red() > 150
                 and img.pixelColor(x, y).green() < 120 for x in range(img.width())]
                for y in range(img.height())]

    # AI1 探入比例是合法比例值，且足以让末端越过底边
    ok_ai1 = 0.15 <= se.PEN_ARROW_BITE <= 0.6 and 0 < se.PEN_ARROW_BARB < 1.5
    record("AI1 箭头衔接参数在合理区间", ok_ai1,
           f"bite={se.PEN_ARROW_BITE} barb={se.PEN_ARROW_BARB}")

    # AI2 笔画末端落在箭头三角形内部（越过底边），这是「不可能露缝」的几何保证
    cap = {}
    orig_smooth, orig_head = se._smooth_polyline, se._arrow_head

    def fake_smooth(a0, mid, a1, radius=None):
        path = orig_smooth(a0, mid, a1, radius)
        cap["end"] = path.pointAtPercent(1.0)
        return path

    def fake_head(p, tx, ty, ux, uy, color, width, head=None, barb=0.0):
        cap["head"] = (tx, ty, ux, uy, head or 0.0, barb)
        return orig_head(p, tx, ty, ux, uy, color, width, head, barb)

    se._smooth_polyline, se._arrow_head = fake_smooth, fake_head
    try:
        render(se._draw_pen_arrows)
    finally:
        se._smooth_polyline, se._arrow_head = orig_smooth, orig_head

    ok_ai2 = False
    detail = "未捕获"
    if "end" in cap and "head" in cap:
        tx, ty, ux, uy, head, barb = cap["head"]
        end = cap["end"]
        # 沿箭头轴线看：末端到箭尖的距离必须小于箭头长度（= 已进入三角形）
        back = -((end.x() - tx) * ux + (end.y() - ty) * uy)
        tip_dist = math.hypot(end.x() - tx, end.y() - ty)
        wing = max(head * 0.42, W * 0.62)
        # 该位置三角形半宽：箭尖处为 0，底边处为 wing
        lateral = wing * max(0.0, min(1.0, back / head)) if head else 0.0
        ok_ai2 = 0 < tip_dist < head and lateral > W * 0.3
        detail = (f"末端距箭尖={tip_dist:.1f} < 箭头长={head:.1f} "
                  f"该处三角半宽={lateral:.1f} > 线宽半={W/2:.1f}")
    record("AI2 笔画末端探入箭头三角形内部", ok_ai2, detail)

    # AI3 画笔箭头不用燕尾（接缝靠探入解决；粗笔画上燕尾会在外侧多出台阶）
    se._arrow_head = fake_head
    try:
        cap.clear()
        render(se._draw_pen_arrows)
    finally:
        se._arrow_head = orig_head
    pen_barb = cap.get("head", (0, 0, 0, 0, 0, 0))[5]
    ok_ai3 = pen_barb == 0.0
    record("AI3 画笔箭头不加燕尾（避免粗笔画外侧凸起）", ok_ai3,
           f"pen barb={pen_barb}")

    # AI4 燕尾深度受 0.3×箭头长度上限约束：极短箭头不会变成一团
    got = se.effective_barb(10, 12.0, 10 * se.PEN_ARROW_BARB)
    want = 12.0 * 0.30
    ok_ai4 = abs(got - want) < 1e-6 and se.effective_barb(10, 48.0, 8.0) == 8.0
    record("AI4 燕尾深度受箭头长度上限约束", ok_ai4,
           f"短箭头={got:.2f}（上限 {want:.2f}）长箭头={se.effective_barb(10, 48.0, 8.0):.2f}")

    # AI5 关闭平滑档：起点有箭头时笔画不再从箭尖冒出去（旧版从 points[0] 起笔）
    old_off = se._pen_smooth
    se._pen_smooth = "off"
    try:
        flat = [QPointF(x, 100) for x in range(60, 161, 2)]
        img3 = QImage(200, 160, QImage.Format_RGB32)
        img3.fill(QColor("#ffffff"))
        pp = QPainter(img3)
        pp.setRenderHint(QPainter.Antialiasing, True)
        se._draw_pen_arrows(pp, flat, QColor("#e01b1b"), 12, "solid", True, False)
        pp.end()
    finally:
        se._pen_smooth = old_off
    m3 = red_mask(img3)
    left = min(x for y in range(img3.height()) for x in range(img3.width()) if m3[y][x])
    ok_ai5 = left >= 58
    record("AI5 关闭平滑档起点笔画不再冒出箭尖", ok_ai5,
           f"最左红像素 x={left}（箭尖 x=60）")

    # AI6 接缝核心区（半径 0.6×线宽）内不得有白色像素：旧版在急弯处会露出白缝
    bite0 = render(se._draw_pen_arrows, bite=0.0)
    bite1 = render(se._draw_pen_arrows, bite=0.35)
    head = max(12.0, W * 3.0)
    cum = se._path_arclengths(pts)
    ue = se._pen_tangent(pts, cum, False, min(max(head, 12.0), cum[-1] * 0.5))
    tip = pts[-1]

    def joint_white(img, bite):
        cx = tip.x() - ue[0] * head * (1 - bite)
        cy = tip.y() - ue[1] * head * (1 - bite)
        r = W * 0.6
        n = 0
        for y in range(int(cy - r) - 1, int(cy + r) + 2):
            for x in range(int(cx - r) - 1, int(cx + r) + 2):
                if (x - cx) ** 2 + (y - cy) ** 2 > r * r:
                    continue
                c = img.pixelColor(x, y)
                if not (c.red() > 150 and c.green() < 120):
                    n += 1
        return n

    w_old = joint_white(bite0, 0.0)
    w_new = joint_white(bite1, 0.35)
    ok_ai6 = w_new == 0 and w_new <= w_old
    record("AI6 接缝核心区没有白色像素", ok_ai6,
           f"接缝白像素 旧(停在底边)={w_old} 新(探入)={w_new}")

    # AI7 直线 / 箭头工具同样带燕尾（单独拉的箭头贴到笔画上也不露缝）
    def line_area(barb_ratio):
        old = se.PEN_ARROW_BARB
        se.PEN_ARROW_BARB = barb_ratio
        img = QImage(240, 120, QImage.Format_RGB32)
        img.fill(QColor("#ffffff"))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing, True)
        se._draw_line_arrows(p, QPointF(40, 60), QPointF(200, 60),
                             QColor("#e01b1b"), 10, "solid", False, True)
        p.end()
        se.PEN_ARROW_BARB = old
        m = red_mask(img)
        return sum(sum(r) for r in m)

    a0, a1 = line_area(0.0001), line_area(se.PEN_ARROW_BARB)
    ok_ai7 = a1 > a0
    record("AI7 直线/箭头工具也带燕尾", ok_ai7, f"无={a0}px 有={a1}px")

    # AI8 README 同步 v37
    readme = Path("README.md").read_text(encoding="utf-8")
    ok_ai8 = "v37" in readme and "箭头" in readme
    record("AI8 README 同步 v37", ok_ai8,
           f"v37={'v37' in readme} arrow={'箭头' in readme}")


# ---------------------------------------------------------------------------
def test_v38_layout_redesign() -> None:
    """Stage AJ：方案 E 界面改造（迷你悬浮条 / 命令面板 / 底部 Dock / 暖橙遮罩）。"""
    import re as _re
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    import i18n
    import ui_theme
    from PySide6.QtCore import QPoint, QRect, Qt
    from PySide6.QtGui import QColor, QFont, QImage, QPainter
    from PySide6.QtWidgets import QApplication

    import snap_editor
    from hotkeys import Hotkey
    from snapeditor import BORDER_SOFT, Overlay
    from snapui import CommandPanel, MainWindow, make_icon

    print("\n--- Stage AJ: 方案 E 界面改造 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    tmp = TemporaryDirectory(prefix="snaptool-aj-")
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()

    # AJ1 v39：普通窗口、不再贴底悬浮
    # v47：移除「打开保存目录 / 默认截图模式 / 命令行参数」三行
    # v53.2：授权与升级并入「关于」；VA55.0 新增「打开图片」，主面板共 13 行
    # v52：主窗口改为顶部 Tab + QStackedWidget，第 0 页截图、第 1 页录屏
    ok_aj1 = (
        not bool(mw.windowFlags() & Qt.FramelessWindowHint)
        and not bool(mw.windowFlags() & Qt.WindowStaysOnTopHint)
        and mw.centralWidget() is mw._tab_widget
        and mw._stack.widget(0) is mw._panel
        and mw._stack.widget(1) is mw._record_panel
        and mw.current_tab() == "shot"
        and mw._panel.isVisible()
        and len(mw._panel._rows) == 13
    )
    record("AJ1 主窗口=两列命令面板(普通窗口)", ok_aj1,
           f"central={type(mw.centralWidget()).__name__} rows={len(mw._panel._rows)}")

    panel = mw._panel

    # AJ2 面板里的三种截图 + 长截图 + 贴图，点击各发对应信号
    fired: list = []
    mw.capture_requested.connect(lambda m: fired.append(("cap", m)))
    mw.long_capture_requested.connect(lambda: fired.append(("long", "")))
    mw.pin_clipboard_requested.connect(lambda: fired.append(("pin", "")))
    for key in ("mode_rect", "mode_window", "mode_fullscreen",
                "long_capture", "pin_clipboard"):
        panel._rows[key].click()
    expect = [("cap", "rect"), ("cap", "window"), ("cap", "fullscreen"),
              ("long", ""), ("pin", "")]
    record("AJ2 面板五条截图/贴图行各发对应信号", fired == expect, f"fired={fired}")

    # AJ3 v47：点模式行左侧只截图、不改默认；点右侧窄条才设默认
    seen_modes: list = []
    mw.mode_changed.connect(lambda m: seen_modes.append(m))
    panel._rows["mode_fullscreen"].click()
    left_ok = (mw._mode == "rect" and not seen_modes
               and not panel._rows["mode_fullscreen"]._highlight)
    panel._pickers["fullscreen"].click()
    ok_aj3 = (left_ok and mw._mode == "fullscreen"
              and seen_modes[-1] == "fullscreen"
              and panel._rows["mode_fullscreen"]._highlight
              and not panel._rows["mode_rect"]._highlight)
    record("AJ3 左侧只截图 / 右侧窄条只改默认", ok_aj3,
           f"left_ok={left_ok} mode={mw._mode} seen={seen_modes[-1:]}")

    # AJ4 面板四组标题 + 关于仍在帮助组 + 退出独立在顶部
    groups = (panel._lbl_now.text(), panel._lbl_edit.text(),
              panel._lbl_hotkey.text(), panel._lbl_mode.text())
    ok_aj4 = (
        groups == ("截图", "编辑与输出", "设置", "帮助")
        and panel._rows["about"].title_label.text() == "关于"
        and panel._btn_quit.objectName() == "quitTop"
        and panel._b_long.objectName() == "long"
    )
    record("AJ4 四组标题 / 关于原位 / 退出在顶部", ok_aj4,
           f"groups={groups} about={panel._rows['about'].title_label.text()}")

    # AJ4b 顶部退出按钮直接发退出；关窗口只是收进托盘
    quit_hits: list = []
    min_hits: list = []
    mw.quit_requested.connect(lambda: quit_hits.append(1))
    mw.minimize_requested.connect(lambda: min_hits.append(1))
    panel._btn_quit.click()
    ev = __import__("PySide6.QtGui", fromlist=["QCloseEvent"]).QCloseEvent()
    mw.closeEvent(ev)
    record("AJ4b 退出按钮发退出；关窗口回托盘不退出",
           bool(quit_hits) and bool(min_hits) and ev.isAccepted() is False,
           f"quit={quit_hits} minimize={min_hits} accepted={ev.isAccepted()}")

    # AJ5 面板各行接到正确信号（关于直接开对话框，退出在标题栏）
    # v47：「打开保存目录」「命令行参数」两行已从面板移除，改走托盘菜单
    hits: list = []
    mw.ocr_capture_requested.connect(lambda: hits.append("ocr"))
    mw.pin_clipboard_requested.connect(lambda: hits.append("pin"))
    mw.open_dir_requested.connect(lambda: hits.append("dir"))
    mw.hotkey_requested.connect(lambda: hits.append("hotkey"))
    mw.pin_hotkey_requested.connect(lambda: hits.append("pinhk"))
    mw.language_requested.connect(lambda: hits.append("lang"))
    mw.help_requested.connect(lambda k: hits.append("help:" + k))
    for key in ("ocr", "pin_clipboard", "hotkey", "pin_hotkey",
                "language", "help_help"):
        panel._rows[key].click()
    ok_aj5 = hits == ["ocr", "pin", "hotkey", "pinhk", "lang", "help:help"]
    record("AJ5 面板行 -> 对应命令信号", ok_aj5, f"hits={hits}")

    # AJ6 画笔平滑度行循环切换（默认方式改由窄条点选，_cycle_mode 仅兼容保留）
    smooth: list = []
    mw.pen_smooth_changed.connect(lambda v: smooth.append(v))
    mw.set_pen_smooth("medium")
    panel._cycle_smooth()
    panel._cycle_smooth()
    modes_cycle: list = []
    mw.mode_changed.connect(lambda v: modes_cycle.append(v))
    mw.set_mode("rect")
    panel._cycle_mode()
    ok_aj6 = (smooth == ["high", "off"] and mw._pen_smooth == "off"
              and modes_cycle[-1] == "window")
    record("AJ6 平滑度行可循环切换", ok_aj6,
           f"smooth={smooth} mode={modes_cycle[-1:]}")

    # AJ7 英文化后主窗口无中文残留
    i18n.LANG.set_preference("en", persist=False)
    app.processEvents()
    texts = [mw.windowTitle(), panel._title.text(), panel._sub.text(),
             panel._badge.text(), panel._btn_quit.text(),
             panel._lbl_now.text(), panel._lbl_edit.text(),
             panel._lbl_hotkey.text(), panel._lbl_mode.text()]
    for row in panel._rows.values():
        texts += [row.title_label.text(), row.desc_label.text(), row.key_label.text()]
    texts.append(panel._lbl_pick.text())
    texts += [p.text() for p in panel._pickers.values()]
    cjk = [x for x in texts if _re.search(r"[\u4e00-\u9fff]", x)]
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    record("AJ7 英文化后主窗口无中文残留", not cjk, f"残留={cjk[:3]}")

    # AJ8 主窗口默认在屏幕中央（不再贴底）
    mw.show()
    app.processEvents()
    avail = QApplication.primaryScreen().availableGeometry()
    cx = mw.x() + mw.width() // 2
    cy = mw.y() + mw.height() // 2
    dx = abs(cx - (avail.left() + avail.width() // 2))
    dy = abs(cy - (avail.top() + avail.height() // 2))
    record("AJ8 主窗口默认屏幕居中", dx <= 8 and dy <= 8, f"dx={dx} dy={dy}")

    # AJ9 遮罩顶部模式条：三个模式可点，就地切换
    img = QImage(900, 560, QImage.Format_RGB32)
    img.fill(QColor("#f4f1ec"))
    ov = Overlay(img, 1.0)
    ov.resize(900, 560)
    ov.set_capture_mode("rect", lambda p: (QRect(0, 0, 200, 100), "w", 1))
    ov.show()
    app.processEvents()
    strip_visible = ov.mode_strip.isVisible()
    ov.mode_strip._btns["window"].click()
    app.processEvents()
    win_mode = ov.capture_mode == "window"
    ov.mode_strip._btns["fullscreen"].click()
    app.processEvents()
    full_mode = (ov.capture_mode == "fullscreen" and ov.sel is not None
                 and ov.sel.width() == 900)
    ov.mode_strip._btns["rect"].click()
    app.processEvents()
    back_rect = ov.capture_mode == "rect" and ov.sel is None
    ok_aj9 = strip_visible and win_mode and full_mode and back_rect
    record("AJ9 遮罩模式条可就地切换三种模式", ok_aj9,
           f"visible={strip_visible} win={win_mode} full={full_mode} rect={back_rect}")

    # AJ10 确认条顺序（v43）：确定 -> 复制 -> 钉图 -> X取消，取字去掉，确定是深色主按钮
    ov._apply_selection(QRect(120, 120, 560, 300), near=QPoint(200, 180))
    app.processEvents()
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    conf = ov.toolbar._actions["确定"]
    ok_aj10 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and not ov.toolbar._actions["取字"].isVisible()
        and conf.text() == "确定"
        and conf.width() > conf.height()
        and conf.property("kind") == "primary"
    )
    record("AJ10 确认条顺序与深色主按钮", ok_aj10, f"order={order} w={conf.width()}")

    # AJ11 确认条「确定」中心对准鼠标（v43）：AJ10 传的 near=(200,180)
    tb = ov.toolbar.geometry()
    left_aj = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = tb.left() + left_aj + conf.sizeHint().width() / 2
    ok_aj11 = conf_cx == 200 and tb.top() == 194
    record("AJ11 确定按钮对准鼠标", ok_aj11,
           f"bar=({tb.left()},{tb.top()}) 确定中心x={conf_cx:.0f} 期望x=200 y=194")

    # AJ12 选区描边是暖橙色（不是旧的蓝色）
    shot = ov.grab().toImage()
    ys = ov.sel.top()
    hits = []
    for x in range(ov.sel.left() + 10, ov.sel.left() + 120):
        for y in (ys - 1, ys, ys + 1):
            c = shot.pixelColor(x, y)
            hits.append((c.red(), c.green(), c.blue()))
    orange = [c for c in hits if c[0] >= 245 and 140 <= c[1] <= 235 and 90 <= c[2] <= 210]
    blue = [c for c in hits if c[2] > 200 and c[0] < 120]
    ok_aj12 = bool(orange) and not blue
    record("AJ12 选区描边=暖橙色", ok_aj12,
           f"orange={len(orange)} blue={len(blue)} 期望≈{BORDER_SOFT.name()}")

    # AJ13 编辑器：无标题栏 + 隐藏菜单栏 + 底部 Dock + 顶部工具行
    ed = snap_editor.EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    dock = ed.canvas.toolbar
    dg = dock.geometry()
    ok_aj13 = (
        bool(ed.windowFlags() & Qt.FramelessWindowHint)
        and not ed.menuBar().isVisible()
        and ed.topbar.height() == 54
        and dock._phase == "dock"
        and dg.top() > ed.canvas.height() // 2
        and abs((dg.left() + dg.width() // 2) - ed.canvas.width() // 2) <= 12
    )
    record("AJ13 编辑器无标题栏 / 顶部行 / 底部 Dock", ok_aj13,
           f"phase={dock._phase} dock_y={dg.top()} canvas_h={ed.canvas.height()}")

    # AJ14 Dock 顺序：选择 + 11 工具 + 撤销（bool 组在多边形与裁剪之间）
    order2 = []
    for i in range(dock._lay.count()):
        w = dock._lay.itemAt(i).widget()
        for k, b in dock._buttons.items():
            if b is w:
                order2.append(k)
        if w is dock._bool_btn:
            order2.append("bool")
        for k, b in dock._actions.items():
            if b is w:
                order2.append(k)
    ok_aj14 = (
        order2[:13] == ["select", "rect", "ellipse", "polygon", "bool",
                        "clip", "matte", "heal", "arrow", "line", "pen",
                        "mosaic", "text"]
        and order2[13:] == ["撤销"]
        and dock._buttons["select"].isChecked()
    )
    record("AJ14 Dock = 选择+bool组+11工具+撤销", ok_aj14, f"order={order2}")

    # AJ15 顶部按钮取代 ☰；重复命令已从菜单移除；变换/放缩平铺成独立按钮（v45）
    top_keys = set(ed._top_buttons)
    file_texts = " ".join(a.text() for a in ed._menus["file"].actions())
    edit_texts = " ".join(a.text() for a in ed._menus["edit"].actions())
    gone = ("关闭编辑器" not in file_texts and "撤销" not in edit_texts
            and "样式面板" not in edit_texts)
    view_actions = [ed._actions[f"view{i}"] for i in range(4)]
    has_view = all(a.shortcut() and a.text() for a in view_actions)
    has_window = all(hasattr(ed, k) for k in ("btn_min", "btn_max", "btn_close"))
    ok_aj15 = (
        not ed.btn_menu.isVisible()
        and {"copy", "save", "pin", "ocr"} <= top_keys
        and "saveas" not in top_keys          # v40：另存为已与保存合并
        and {"cw", "ccw", "flip_h", "flip_v",
             "zoom_in", "zoom_out", "zoom_actual", "zoom_fit"} <= top_keys
        and ed._top_buttons["cw"].objectName() == "top_cw"
        and ed._top_buttons["zoom_fit"].objectName() == "top_zoom_fit"
        and gone and has_view and has_window
    )
    record("AJ15 顶部按钮 / 精简菜单 / 变换与放缩平铺 / 窗口控制", ok_aj15,
           f"top={sorted(top_keys)} gone={gone} view={has_view} win={has_window}")

    # AJ16 菜单栏隐藏后快捷键仍然生效（action 已挂到窗口）
    shortcuts = [a for a in ed.actions() if not a.shortcut().isEmpty()]
    ok_aj16 = len(shortcuts) >= 8 and any(
        a.shortcut().toString() == "Ctrl+R" for a in shortcuts
    )
    record("AJ16 快捷键挂在窗口上仍可用", ok_aj16, f"actions={len(shortcuts)}")

    # AJ17 三个窗口都引用同一套主题
    ok_aj17 = all(
        "from ui_theme import" in Path(f).read_text(encoding="utf-8")
        for f in ("snapui.py", "snap_editor.py", "snapeditor.py")
    )
    record("AJ17 主窗口/面板/编辑器共用 ui_theme", ok_aj17,
           f"orange={ui_theme.ORANGE} cream={ui_theme.CREAM}")

    for w in (ov, ed, mw):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v39_menu_buttons_and_panel_window() -> None:
    """Stage AK：v39 主窗口面板化 / 顶部按钮 / 精简菜单 / 最大化 / 旋转柄光标。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtCore import Qt
    from PySide6.QtGui import QCloseEvent, QImage
    from PySide6.QtWidgets import QApplication

    from hotkeys import Hotkey
    from snap_editor import EditorWindow
    from snapeditor import Overlay, StylePanel, rotate_cursor
    from snapui import MainWindow, make_icon

    print("\n--- Stage AK: v39 界面调整 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-ak-")
    src_ui = Path("snapui.py").read_text(encoding="utf-8")
    src_ed = Path("snap_editor.py").read_text(encoding="utf-8")
    src_sd = Path("snapeditor.py").read_text(encoding="utf-8")

    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()

    # AK1 v52：主窗口是 Tab 容器，两页分别是截图面板与录屏面板；悬浮条代码彻底移除
    ok_ak1 = (
        mw.centralWidget() is mw._tab_widget
        and mw._stack.widget(0) is mw._panel
        and mw._stack.widget(1) is mw._record_panel
        and mw._panel.isVisible()
        and not bool(mw.windowFlags() & Qt.FramelessWindowHint)
        and not bool(mw.windowFlags() & Qt.WindowStaysOnTopHint)
        and "def _build_bar" not in src_ui
    )
    record("AK1 主窗口=命令面板、悬浮条移除", ok_ak1,
           f"central={type(mw.centralWidget()).__name__} frameless={bool(mw.windowFlags() & Qt.FramelessWindowHint)}")

    # AK2 关于留在帮助组原位；退出独立在面板顶部
    quit_hits: list = []
    about_hits: list = []
    mw.quit_requested.connect(lambda: quit_hits.append(1))
    mw.about_requested.connect(lambda: about_hits.append(1))
    mw._panel._btn_quit.click()
    mw._panel._rows["about"].click()
    ok_ak2 = (
        mw._panel._rows["about"].text() == "关于"
        and mw._panel._btn_quit.objectName() == "quitTop"
        and quit_hits == [1] and about_hits == [1]
        and mw._panel._btn_quit.parent() is mw._panel.card
    )
    record("AK2 关于原位 / 退出顶部按钮", ok_ak2,
           f"quit={quit_hits} about={about_hits}")

    # AK3 关窗口只收托盘，不退出
    hits_min: list = []
    mw.minimize_requested.connect(lambda: hits_min.append(1))
    ev = QCloseEvent()
    mw.closeEvent(ev)
    record("AK3 关窗口回托盘不退出",
           not ev.isAccepted() and hits_min == [1],
           f"accepted={ev.isAccepted()} min={hits_min}")
    mw.hide()

    # AK4 编辑器顶部一排按钮，☰ 不再显示
    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    top_keys = set(ed._top_buttons)
    ok_ak4 = (
        not ed.btn_menu.isVisible()
        and {"copy", "save", "pin", "ocr"} <= top_keys
        and "def _build_hamburger" in src_ed   # 兼容占位仍在，但界面无 ☰
    )
    record("AK4 顶部按钮取代汉堡菜单", ok_ak4, f"top={sorted(top_keys)}")

    # AK5 红框 5 项不在可见菜单；变换 / 放缩改为顶部独立按钮（v45）
    file_texts = " ".join(a.text() for a in ed._menus["file"].actions())
    edit_texts = " ".join(a.text() for a in ed._menus["edit"].actions())
    gone = all(k not in file_texts + edit_texts for k in
               ("关闭编辑器", "撤销", "样式面板", "旋转选中形状", "端点箭头"))
    view_acts = [ed._actions[f"view{i}"] for i in range(4)]
    tr_acts = ed._menus["transform"].actions()
    ok_ak5 = (
        gone and len(view_acts) == 4 and len(tr_acts) == 4
        and all(a.text() and not a.shortcut().isEmpty() for a in view_acts)
        and all(not b.text() and not b.icon().isNull()
                for b in ed._top_buttons.values())
        and not hasattr(ed, "zoom_pill") and not hasattr(ed, "btn_transform")
    )
    record("AK5 精简菜单 + 变换/放缩平铺按钮（无下拉）", ok_ak5,
           f"gone={gone} view={len(view_acts)} transform={len(tr_acts)}")

    # AK6 顶部最小化/最大化/关闭 + 双击标题栏 + 右下拖拽角
    ed._toggle_maximized()
    app.processEvents()
    mx1 = ed.isMaximized()
    icon1 = ed.btn_max.text()
    ed._toggle_maximized()
    app.processEvents()
    ok_ak6 = (
        mx1 and not ed.isMaximized() and icon1 == "❐"
        and ed.btn_min.objectName() == "winMin"
        and ed.btn_close.objectName() == "winClose"
        and ed._grip is not None
        and bool(ed.topbar._window is ed)
    )
    record("AK6 最大化/还原 + 窗口按钮 + 拖拽角", ok_ak6,
           f"max={mx1} icon={icon1} grip={ed._grip is not None}")

    # AK7 样式面板不再显示旋转角度；旋转柄用环形箭头光标
    sp = StylePanel(None, show_pen_arrows=True)
    cur = rotate_cursor()
    ok_ak7 = (
        not hasattr(sp, "_angle_label")
        and not hasattr(sp, "_angle_box")
        and not hasattr(sp, "_angle_slider")
        and "_angle_box = QWidget()" not in src_sd
        and cur.shape() != Qt.CrossCursor
        and "cur = rotate_cursor()" in src_sd
        and "self.setCursor(rotate_cursor())" in src_ed
    )
    record("AK7 样式面板无旋转角度工具条 + 旋转柄旋转光标", ok_ak7,
           f"has_angle_ui={hasattr(sp, '_angle_box')} cursor={cur.shape()}")

    for w in (ed, mw):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v40_icon_bar_round_text_and_table_copy() -> None:
    """Stage AL：v40 顶部纯图标按钮 / 单 X / 文字圆角 / OCR 表格 TSV。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from hotkeys import Hotkey
    from snap_editor import EditorWindow
    from snapeditor import (
        TEXT_BG_RADIUS, Shape, _ocr_copy_text, _ocr_table_layout,
        draw_shape,
    )
    from snapui import MainWindow, make_icon

    print("\n--- Stage AL: v40 四项界面/功能调整 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-al-")
    src_ed = Path("snap_editor.py").read_text(encoding="utf-8")
    src_sd = Path("snapeditor.py").read_text(encoding="utf-8")

    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()

    # AL1 顶部按钮与 Dock 同款：38×38 纯图标、无文字、居中靠 stretch
    keys = set(ed._top_buttons)
    ok_al1 = (
        keys == {"open", "copy", "save", "pin", "ocr", "cw", "ccw",
                 "flip_h", "flip_v", "zoom_in", "zoom_out", "zoom_actual",
                 "zoom_fit"}
        and all(not b.text() and not b.icon().isNull()
                and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
        and "saveas" not in src_ed.split("def _build_topbar")[1].split("def resizeEvent")[0]
    )
    record("AL1 顶部按钮=纯图标 Dock 风格（另存为已移除）", ok_al1,
           f"keys={sorted(keys)}")

    # AL1b 图标真的有内容（不是空 QIcon —— 名称拼错时 isNull 仍为 False）
    def _icon_ink(btn) -> int:
        pm = btn.grab().toImage()
        return sum(1 for yy in range(pm.height()) for xx in range(pm.width())
                   if pm.pixelColor(xx, yy).alpha() > 0
                   and pm.pixelColor(xx, yy).red() < 200)

    inks = {k: _icon_ink(b) for k, b in ed._top_buttons.items()}
    # 镜像图标最细（虚线轴 + 两枚三角）。v45 修好配色前它在金底上只有 13 个
    # 可见像素（三角被写死成近白），现在约 59；阈值放宽到 45 仍能抓住空图标。
    ok_al1b = all(v >= 45 for v in inks.values())
    record("AL1b 顶部每个图标都有可见笔画", ok_al1b, f"ink={inks}")

    # AL2 关闭按钮只有一个 X（文字 ✕，不再叠加 close 图标）
    ok_al2 = (
        ed.btn_close.text() == "✕"
        and ed.btn_close.icon().isNull()
        and 'PillButton("✕", None' in src_ed
    )
    record("AL2 关闭按钮只有一个 X", ok_al2,
           f"text={ed.btn_close.text()!r} iconNull={ed.btn_close.icon().isNull()}")

    # AL3 文字标注背景 / 边框圆角（两处 drawRoundedRect 都用 TEXT_BG_RADIUS）
    body = src_sd.split("if not box.isNull() and (want_bg or want_border):", 1)[1].split("if rotated_text:", 1)[0]
    ok_al3 = (
        TEXT_BG_RADIUS >= 8
        and body.count(f"drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)") == 2
        and "drawRoundedRect(box, 3, 3)" not in src_sd
    )
    record("AL3 文字背景与边框加大圆角", ok_al3,
           f"radius={TEXT_BG_RADIUS} hits={body.count('drawRoundedRect(box, TEXT_BG_RADIUS, TEXT_BG_RADIUS)')}")

    # AL4 OCR 表格 → TSV：两行两列，Tab 分列、换行分行
    table_lines = [
        {"text": "姓名", "box": [10, 10, 60, 30]},
        {"text": "年龄", "box": [110, 10, 160, 30]},
        {"text": "张三", "box": [10, 40, 60, 60]},
        {"text": "18", "box": [110, 40, 160, 60]},
    ]
    layout = _ocr_table_layout(table_lines)
    tsv = _ocr_copy_text(table_lines)
    ok_al4 = (
        layout is not None
        and tsv == "姓名\t年龄\n张三\t18"
    )
    record("AL4 OCR 表格复制为 TSV", ok_al4, f"tsv={tsv!r}")

    # AL5 非表格（每行一格）仍按阅读顺序、不出现 Tab
    plain_lines = [
        {"text": "第一行文字", "box": [10, 10, 120, 30]},
        {"text": "第二行文字", "box": [10, 40, 120, 60]},
    ]
    plain = _ocr_copy_text(plain_lines)
    ok_al5 = plain == "第一行文字\n第二行文字" and "\t" not in plain
    record("AL5 普通文字不误判为表格", ok_al5, f"plain={plain!r}")

    # AL6 表格选区复制：把选中块按 (行,列) 填回网格，未选留空
    layer = ed.canvas.ocr_layer
    layer.set_lines(table_lines, __import__("PySide6.QtCore", fromlist=["QRect"]).QRect(0, 0, 200, 80), 1.0, "test")
    app.processEvents()
    assert len(layer._blocks) == 4
    # 选中「张三」整块 + 「18」整块
    for e in (layer._blocks[2], layer._blocks[3]):
        cur = e.textCursor()
        cur.select(__import__("PySide6.QtGui", fromlist=["QTextCursor"]).QTextCursor.Document)
        e.setTextCursor(cur)
        from PySide6.QtWidgets import QTextEdit
        sel = __import__("PySide6.QtWidgets", fromlist=["QTextEdit"]).QTextEdit.ExtraSelection()
        sel.cursor = cur
        e.setExtraSelections([sel])
    sel_text = layer._selection_text()
    ok_al6 = sel_text == "\t\n张三\t18"
    record("AL6 表格选区复制保持列对齐", ok_al6, f"sel={sel_text!r}")

    # AL7 顶部图标按钮尺寸与 Dock 一致（38×38、icon 19×19）
    dock = ed.canvas.toolbar
    dock_any = dock._buttons["select"]
    ok_al7 = (
        dock_any.width() == 38 and dock_any.height() == 38
        and ed._top_buttons["copy"].iconSize().width() == dock_any.iconSize().width()
    )
    record("AL7 顶部图标与 Dock 尺寸一致", ok_al7,
           f"top={ed._top_buttons['copy'].iconSize().width()} dock={dock_any.iconSize().width()}")

    for w in (ed,):
        w.hide()
        w.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v41_top_style_dropdown_icons_and_wrapped_cells() -> None:
    """Stage AM：v41 顶部按钮风格 / 下拉图标 / 箭头清晰 / 圆角 / 单元格多行。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QImage, QColor, QPixmap, QPainter
    from PySide6.QtWidgets import QApplication

    from snap_editor import EditorWindow
    from snapeditor import (
        TEXT_BG_RADIUS, _draw_icon, _ICON_SIZE, _group_ocr_rows,
        _ocr_copy_text, _ocr_table_layout, toolbar_icon,
    )

    print("\n--- Stage AM: v41 按钮风格 / 下拉图标 / OCR 多行单元格 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = TemporaryDirectory(prefix="snaptool-am-")
    img = QImage(500, 320, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    src_e = Path("snap_editor.py").read_text(encoding="utf-8")

    # AM1 复制按钮黑底白图标、无文字；顶部按钮装进与 Dock 同款圆角容器
    cp = ed._top_buttons["copy"]
    td = ed._top_dock
    bottom_dock = ed.canvas.toolbar
    ok_am1 = (
        cp.text() == ""
        and "#1c1c1e" in cp.styleSheet()
        and all(not b.text() and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
        # v42：顶部按钮挂在与底部 Dock 相同的圆角容器里（同 objectName / 同 QSS / 同高）
        and td.objectName() == "dock"
        and td.styleSheet() == bottom_dock.styleSheet()
        and td.height() == bottom_dock.height() == 52
        and all(b.parent() is td for b in ed._top_buttons.values())
    )
    record("AM1 复制黑底纯图标 / 顶部按钮装进 Dock 同款容器", ok_am1,
           f"topDock=({td.objectName()},{td.height()}) dock={bottom_dock.height()} copyStyle={cp.styleSheet()[:40]!r}")

    # AM2 底部 Dock 不再有钉在桌面 / 复制（顶部已有，避免重复）
    dock = ed.canvas.toolbar
    order = []
    for i in range(dock._lay.count()):
        w = dock._lay.itemAt(i).widget()
        for k, b in list(dock._buttons.items()) + list(dock._actions.items()):
            if b is w:
                order.append(k)
    ok_am2 = (
        "钉在桌面" not in order and "复制" not in order
        and order[-1] == "撤销"
        and dock._actions["钉在桌面"].isHidden()
        and dock._actions["复制"].isHidden()
    )
    record("AM2 底部 Dock 去掉重复钉图/复制", ok_am2, f"order_tail={order[-3:]}")

    # AM3 变换 / 缩放两组下拉命令都带按钮图标
    icons_ok = []
    for grp, names in (("transform", ("顺旋", "逆旋", "左右", "上下")),
                       ("view", ("放大", "缩小", "实际大小", "适应窗口"))):
        for i in range(4):
            a = ed._actions[f"{grp}{i}"]
            icons_ok.append(
                not a.icon().isNull()
                and a.icon().pixmap(_ICON_SIZE, _ICON_SIZE).width() > 0
            )
    ok_am3 = all(icons_ok) and "QAction(toolbar_icon(icon_name)" in src_e
    record("AM3 下拉命令全部带图标", ok_am3, f"icons={icons_ok}")

    # AM4 箭头图标头部用当前墨色绘制（浅底可见），与直线有差异
    def icon_img(name):
        pm = QPixmap(_ICON_SIZE, _ICON_SIZE)
        pm.fill(QColor(0, 0, 0, 0))
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        _draw_icon(name, p)
        p.end()
        return pm.toImage()

    arrow, line = icon_img("arrow"), icon_img("line")
    diff = sum(1 for y in range(_ICON_SIZE) for x in range(_ICON_SIZE)
               if arrow.pixelColor(x, y).rgba() != line.pixelColor(x, y).rgba())
    ok_am4 = diff > 20 and "p.setBrush(QBrush(QColor(_ICON_INK)))" in Path(
        "snapeditor.py").read_text(encoding="utf-8")
    record("AM4 箭头图标清晰（头部与主色一致）", ok_am4, f"diff={diff}")

    # AM5 文字背景圆角继续加大（>= 12）
    ok_am5 = TEXT_BG_RADIUS >= 12
    record("AM5 文字背景圆角加大", ok_am5, f"radius={TEXT_BG_RADIUS}")

    # AM6 单元格内两行文字合并成一个单元格（不再是两行）、按 y 顺序
    wrap_lines = [
        # 第一行：中/右两列各跨两行，左侧标签垂直居中——真实表格的典型排版
        {"text": "后端开发、Java/Web开发、测试开发、移", "box": [160, 68, 420, 85]},
        {"text": "网络工程师、网络规划与设计、系统运", "box": [456, 69, 700, 84]},
        {"text": "主流对口岗位", "box": [16, 79, 105, 98]},
        {"text": "动开发、嵌入式、数据/AI应用", "box": [157, 92, 351, 110]},
        {"text": "维、网络运维、网络安全、技术支持", "box": [456, 92, 685, 108]},
        # 第二行：普通单行（表格判定要求至少两行）
        {"text": "典型雇主", "box": [16, 140, 105, 158]},
        {"text": "互联网公司", "box": [157, 140, 351, 158]},
        {"text": "运营商", "box": [456, 140, 685, 158]},
    ]
    groups = _group_ocr_rows(wrap_lines)
    layout = _ocr_table_layout(wrap_lines)
    tsv = _ocr_copy_text(wrap_lines)
    ok_am6 = (
        len(groups) == 2
        and layout is not None and len(layout[0]) == 2
        and layout[0][0][0] == "主流对口岗位"
        and layout[0][0][1] == "后端开发、Java/Web开发、测试开发、移动开发、嵌入式、数据/AI应用"
        and layout[0][0][2].startswith("网络工程师、网络规划与设计、系统运维")
        and len(tsv.splitlines()) == 2 and all(r.count("\t") == 2 for r in tsv.splitlines())
    )
    record("AM6 单元格内多行文字合并为单格", ok_am6, f"rows={len(groups)} tsv={tsv!r}")

    # AM7 真实多列表格结构不被破坏（3 行 3 列）
    table = [
        {"text": "A1", "box": [10, 10, 60, 28]},
        {"text": "B1", "box": [110, 10, 160, 28]},
        {"text": "C1", "box": [210, 10, 260, 28]},
        {"text": "A2", "box": [10, 50, 60, 68]},
        {"text": "B2", "box": [110, 50, 160, 68]},
        {"text": "C2", "box": [210, 50, 260, 68]},
    ]
    lay = _ocr_table_layout(table)
    ok_am7 = lay is not None and len(lay[0]) == 2 and len(lay[0][0]) == 3
    record("AM7 多行多列表格结构正确", ok_am7,
           f"grid={lay[0] if lay else None}")

    ed.hide()
    ed.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v42_confirm_at_cursor_and_top_dock() -> None:
    """Stage AN：v42 确认条浮在鼠标位置 + 顶部按钮装进 Dock 同款容器。"""
    import sys
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from snap_editor import EditorWindow
    from snapeditor import Overlay

    print("\n--- Stage AN: v42 确认条鼠标定位 / 顶部 Dock 容器 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    base = QImage(800, 600, QImage.Format_RGB32)
    base.fill(QColor("#ffffff"))

    # AN1 选择结束时传入鼠标位置 near → v43「确定」中心对准鼠标 x、条在鼠标下方
    ov = Overlay(base, dpr=1.0)
    ov.resize(800, 600)
    ov._apply_selection(QRect(50, 40, 200, 150), near=QPoint(240, 180))
    g = ov.toolbar.geometry()
    conf = ov.toolbar._actions["确定"]
    left = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = g.x() + left + conf.sizeHint().width() / 2
    ok_an1 = (
        ov._confirm_mode is True
        and ov._confirm_pos == QPoint(240, 180)
        and conf_cx == 240 and g.y() == 194
    )
    record("AN1 选择完成确定按钮对准鼠标", ok_an1,
           f"geom=({g.x()},{g.y()}) 确定中心x={conf_cx:.0f} anchor={ov._confirm_pos}")

    # AN2 后续无参重定位不漂移（仍在鼠标锚点处）
    ov.sel = QRect(300, 300, 200, 150)   # 模拟选区被移动
    ov._place_toolbar()
    g2 = ov.toolbar.geometry()
    ok_an2 = (g2 == g)
    record("AN2 确认条不随选区/鼠标漂移", ok_an2,
           f"before=({g.x()},{g.y()}) after=({g2.x()},{g2.y()})")

    # AN3 鼠标在屏幕右下角 → 贴边收缩，整条完整可见、不镜像到对角
    ov2 = Overlay(base, dpr=1.0)
    ov2.resize(800, 600)
    ov2._apply_selection(QRect(600, 500, 150, 80), near=QPoint(790, 590))
    g3 = ov2.toolbar.geometry()
    ok_an3 = (
        0 <= g3.x() and 0 <= g3.y()
        and g3.x() + g3.width() <= 800
        and g3.y() + g3.height() <= 600
        and g3.x() > 400 and g3.y() > 300      # 没有被翻到左上角
    )
    record("AN3 鼠标靠右下角时贴边收缩不镜像", ok_an3,
           f"geom=({g3.x()},{g3.y()},{g3.width()},{g3.height()})")

    # AN4 无鼠标锚点（窗口/全屏截图）→ 退回选区下方定位
    ov3 = Overlay(base, dpr=1.0)
    ov3.resize(800, 600)
    ov3._confirm_mode = True
    ov3.toolbar.set_phase("confirm")   # 与真实 set_confirm_mode 流程一致
    ov3._confirm_pos = None
    ov3.sel = QRect(50, 40, 200, 150)
    ov3._place_toolbar()
    g4 = ov3.toolbar.geometry()
    ok_an4 = (
        ov3._confirm_pos is None
        and g4.x() == 50 and g4.y() == ov3.sel.bottom() + 14
    )
    record("AN4 无鼠标锚点退回选区下方", ok_an4,
           f"geom=({g4.x()},{g4.y()}) 期望(50,{ov3.sel.bottom()+14})")

    # AN5 teardown 清理鼠标锚点
    ov._teardown()
    ok_an5 = ov._confirm_pos is None and ov._confirm_mode is False
    record("AN5 关闭确认态清理鼠标锚点", ok_an5,
           f"pos={ov._confirm_pos} mode={ov._confirm_mode}")

    # AN6 顶部动作按钮装进与底部 Dock 完全相同风格的圆角容器
    img2 = QImage(500, 320, QImage.Format_RGB32)
    img2.fill(QColor("#ffffff"))
    ed = EditorWindow(img2, [], None)
    ed.show()
    app.processEvents()
    td = ed._top_dock
    bd = ed.canvas.toolbar
    ok_an6 = (
        td.objectName() == "dock"
        and td.styleSheet() == bd.styleSheet()
        and td.height() == bd.height() == 52
        and td.width() > 0
        and len(ed._top_buttons) == 13
        and all(b.parent() is td and b.width() == 38 and b.height() == 38
                for b in ed._top_buttons.values())
    )
    record("AN6 顶部按钮装进 Dock 同款圆角容器", ok_an6,
           f"topDock=({td.objectName()},{td.width()}x{td.height()}) bottomDock={bd.height()}")

    ed.hide()
    ed.deleteLater()
    for w in (ov, ov2, ov3):
        w.hide()
        w.deleteLater()
    app.processEvents()


def test_v43_confirm_order_and_ok_under_cursor() -> None:
    """Stage AO：v43 确认条「确定/复制/钉在桌面/取消」+ 确定按钮对准鼠标。"""
    import sys
    from PySide6.QtCore import QPoint, QRect
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtWidgets import QApplication

    from snapeditor import Overlay

    print("\n--- Stage AO: v43 确认条顺序 / 确定对准鼠标 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    base = QImage(900, 600, QImage.Format_RGB32)
    base.fill(QColor("#ffffff"))

    ov = Overlay(base, dpr=1.0)
    ov.resize(900, 600)
    ov._apply_selection(QRect(150, 120, 500, 300), near=QPoint(430, 260))
    app.processEvents()

    # AO1 按钮顺序 = 确定/复制/钉在桌面/✕，取字不再出现
    lay = ov.toolbar._lay
    order = []
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        for k, b in ov.toolbar._actions.items():
            if b is w:
                order.append(k)
    ok_ao1 = (
        order == ["确定", "复制", "钉在桌面", "✕"]
        and not ov.toolbar._actions["取字"].isVisible()
    )
    record("AO1 确认条顺序确定/复制/钉图/取消且无取字", ok_ao1,
           f"order={order} 取字vis={ov.toolbar._actions['取字'].isVisible()}")

    # AO2 「确定」是带文字的深色主按钮，且排在最左
    conf = ov.toolbar._actions["确定"]
    ok_ao2 = (
        order[0] == "确定"
        and conf.text() == "确定"
        and conf.property("kind") == "primary"
        and conf.width() > conf.height()
    )
    record("AO2 确定是带文字深色主按钮且排最左", ok_ao2,
           f"first={order[0]} text={conf.text()!r} kind={conf.property('kind')}")

    # AO3 确定按钮水平中心对准鼠标 x，整条在鼠标下方 14px
    g = ov.toolbar.geometry()
    left = ov.toolbar.layout().getContentsMargins()[0]
    conf_cx = g.x() + left + conf.sizeHint().width() / 2
    ok_ao3 = conf_cx == 430 and g.y() == 274
    record("AO3 确定按钮中心对准鼠标且条在鼠标下方", ok_ao3,
           f"bar=({g.x()},{g.y()}) 确定中心x={conf_cx:.0f} 期望(430,274)")

    # AO4 再次无参重定位不漂移
    ov.sel = QRect(400, 400, 200, 120)
    ov._place_toolbar()
    g2 = ov.toolbar.geometry()
    ok_ao4 = (g2 == g)
    record("AO4 确认条不随选区漂移", ok_ao4,
           f"before=({g.x()},{g.y()}) after=({g2.x()},{g2.y()})")

    # AO5 鼠标贴右下角 → 收缩可见、不翻到左上
    ov2 = Overlay(base, dpr=1.0)
    ov2.resize(900, 600)
    ov2._apply_selection(QRect(700, 480, 180, 100), near=QPoint(895, 595))
    g3 = ov2.toolbar.geometry()
    ok_ao5 = (
        0 <= g3.x() and 0 <= g3.y()
        and g3.x() + g3.width() <= 900
        and g3.y() + g3.height() <= 600
        and g3.x() > 450 and g3.y() > 300
    )
    record("AO5 鼠标贴右下角时贴边收缩不镜像", ok_ao5,
           f"geom=({g3.x()},{g3.y()},{g3.width()},{g3.height()})")

    ov.hide(); ov.deleteLater()
    ov2.hide(); ov2.deleteLater()
    app.processEvents()


def test_v44_no_angle_toolbar_and_pro_marks() -> None:
    """Stage AP：v44 旋转角度工具条彻底移除 + 4 项高级功能金色 PRO 标识。"""
    import sys
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QPoint, QRect

    from snapeditor import StylePanel, Shape, Overlay
    from snap_editor import EditorWindow
    from snapui import MainWindow, make_icon
    from hotkeys import Hotkey

    print("\n--- Stage AP: v44 移除角度工具条 / PRO 高级功能标识 ---")
    app = QApplication.instance() or QApplication(sys.argv)

    # AP1 样式面板不再有任何角度控件（根因：_angle_box 无 parent → 独立系统窗）
    sp = StylePanel(None, show_pen_arrows=True)
    angle_attrs = [a for a in dir(sp) if "angle" in a.lower()]
    src_sd = Path(__file__).with_name("snapeditor.py").read_text(encoding="utf-8")
    ok_ap1 = (
        not angle_attrs
        and "_angle_box = QWidget()" not in src_sd
    )
    record("AP1 样式面板无角度控件（无独立小窗）", ok_ap1,
           f"angle_attrs={angle_attrs}")

    # AP2 旋转功能本身仍可用（菜单 90° 步进 + 旋转柄命中）
    img = QImage(400, 300, QImage.Format_RGB32)
    img.fill(QColor("white"))
    ed = EditorWindow(img, [], None)
    cv = ed.canvas
    sh = Shape(kind="rect", rect=QRect(60, 60, 100, 60))
    cv.shapes.append(sh)
    cv._selected = sh
    cv._on_select_changed()
    stepped = cv.rotate_selected(90)
    hit_handle = cv._hit_rotate_handle(cv._rotate_handle_pos())
    ok_ap2 = stepped and abs(sh.angle - 90.0) < 0.01 and hit_handle
    record("AP2 旋转功能仍可用（无角度条也能转）", ok_ap2,
           f"angle={sh.angle} handle={hit_handle}")

    # AP3 编辑器顶栏：钉在桌面 / 取字是金色 PRO；复制黑底、保存普通
    pin = ed._top_buttons["pin"]
    ocr = ed._top_buttons["ocr"]
    copy = ed._top_buttons["copy"]
    save = ed._top_buttons["save"]
    ok_ap3 = (
        pin.property("pro") is True and "#e8a33d" in pin.styleSheet()
        and ocr.property("pro") is True and "#e8a33d" in ocr.styleSheet()
        and not copy.property("pro") and "#1c1c1e" in copy.styleSheet()
        and not save.property("pro")
    )
    record("AP3 顶栏钉图/取字金色PRO，复制黑底不变", ok_ap3,
           f"pin={pin.property('pro')} ocr={ocr.property('pro')}")

    # AP4 图像变换下拉：左右/上下镜像 PRO；顺旋/逆旋保持基础
    tf = [ed._actions[f"transform{i}"] for i in range(4)]
    ok_ap4 = (
        tf[0].property("pro") is not True and tf[1].property("pro") is not True
        and tf[2].property("pro") is True and tf[3].property("pro") is True
        and "PRO" in tf[2].text() and "PRO" in tf[3].text()
        and "PRO" not in tf[0].text() and "PRO" not in tf[1].text()
    )
    record("AP4 镜像2项PRO，顺旋逆旋仍基础", ok_ap4,
           f"texts={[a.text() for a in tf]}")

    # AP5 遮罩工具条：4 项高级功能按钮 kind=pro，复制仍 primary
    tb = Overlay(img, dpr=1.0).toolbar
    pro_keys = ("左右", "上下", "长截图", "取字", "钉在桌面")
    ok_ap5 = (
        all(tb._actions[k].property("kind") == "pro" for k in pro_keys)
        and tb._actions["复制"].property("kind") != "pro"
        and "QPushButton[kind=\"pro\"]" in src_sd
    )
    record("AP5 遮罩工具条5项PRO，复制非PRO", ok_ap5,
           f"pro_kinds={[tb._actions[k].property('kind') for k in pro_keys]} "
           f"copy={tb._actions['复制'].property('kind')!r}")

    # AP6 主窗口命令面板：长截图/OCR/贴出剪贴板 3 行 PRO，其他行普通
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tempfile.gettempdir()))
    p = mw._panel
    ok_ap6 = (
        p._rows["long_capture"].is_pro()
        and p._rows["ocr"].is_pro()
        and p._rows["pin_clipboard"].is_pro()
        and not p._rows["about"].is_pro()
    )
    record("AP6 命令面板3行PRO，其它行普通", ok_ap6,
           f"long={p._rows['long_capture'].is_pro()} about={p._rows['about'].is_pro()}")

    for w in (ed, mw, sp):
        w.hide(); w.deleteLater()
    app.processEvents()


def test_v45_flat_top_buttons_and_zoom_fit() -> None:
    """Stage AQ：v45 顶部「图像变换 / 缩放」下拉改成同款独立按钮 + 修好适应窗口。"""
    import sys
    from pathlib import Path

    from PySide6.QtWidgets import QApplication, QWidget
    from PySide6.QtGui import QImage, QColor
    from PySide6.QtCore import QEvent

    from snap_editor import EditorWindow

    print("\n--- Stage AQ: v45 顶部按钮平铺 / 适应窗口重绘 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_ed = Path(__file__).with_name("snap_editor.py").read_text(encoding="utf-8")
    src_sd = Path(__file__).with_name("snapeditor.py").read_text(encoding="utf-8")

    img = QImage(1800, 1100, QImage.Format_RGB32)
    img.fill(QColor("#ffffff"))
    ed = EditorWindow(img, [], None)
    ed.resize(1140, 760)
    ed.show()
    app.processEvents()

    # AQ1 布局顺序：三组共 13 个按钮（VA55.0 最前加「打开」），组间 2 条分隔线
    lay = ed._top_dock.layout()
    order, seps = [], 0
    for i in range(lay.count()):
        w = lay.itemAt(i).widget()
        if w is None:
            continue
        hit = [k for k, b in ed._top_buttons.items() if b is w]
        if hit:
            order.append(hit[0])
        else:
            seps += 1
    expect = ["open", "copy", "save", "pin", "ocr", "cw", "ccw",
              "flip_h", "flip_v", "zoom_in", "zoom_out", "zoom_actual", "zoom_fit"]
    ok_aq1 = order == expect and seps == 2
    record("AQ1 顶部13个按钮按三组平铺 + 2条分隔线", ok_aq1,
           f"order={order} seps={seps}")

    # AQ2 全部同款 38×38 纯图标；下拉按钮与两个下拉菜单方法已删除
    ok_aq2 = (
        all(b.width() == 38 and b.height() == 38 and not b.text()
            and not b.icon().isNull() and b.parent() is ed._top_dock
            for b in ed._top_buttons.values())
        and not hasattr(ed, "btn_transform") and not hasattr(ed, "zoom_pill")
        and "def _show_transform_menu" not in src_ed
        and "def _show_view_menu" not in src_ed
    )
    record("AQ2 12按钮大小/风格一致，下拉已移除", ok_aq2,
           f"sizes={sorted({(b.width(), b.height()) for b in ed._top_buttons.values()})}")

    # AQ3 左右/上下镜像金色 PRO；顺旋/逆旋/放缩四键保持基础
    pro = {k: ed._top_buttons[k].property("pro") for k in expect}
    ok_aq3 = (
        pro == {"open": False, "copy": False, "save": False, "pin": True,
                "ocr": True, "cw": False, "ccw": False, "flip_h": True,
                "flip_v": True, "zoom_in": False, "zoom_out": False,
                "zoom_actual": False, "zoom_fit": False}
        and "#e8a33d" in ed._top_buttons["flip_h"].styleSheet()
        and "#e8a33d" in ed._top_buttons["flip_v"].styleSheet()
    )
    record("AQ3 镜像2键金色PRO，旋转/放缩非PRO", ok_aq3, f"pro={pro}")

    # AQ4 「适应窗口」命令真的触发重绘（v45 前算完新比例不 update，画面不动）
    cv = ed.canvas
    counter = {"n": 0}

    class _Watch(QWidget):
        def eventFilter(self, obj, ev):  # noqa: N802
            if ev.type() == QEvent.Paint:
                counter["n"] += 1
            return False

    watch = _Watch()
    cv.installEventFilter(watch)
    cv.zoom_in()
    app.processEvents()
    counter["n"] = 0
    ed._top_buttons["zoom_fit"].click()
    app.processEvents()
    ok_aq4 = counter["n"] > 0 and abs(cv.view_scale - cv._fit_scale) < 1e-6
    record("AQ4 适应窗口命令触发重绘且回到整图装下", ok_aq4,
           f"paints={counter['n']} scale={cv.view_scale:.3f} fit={cv._fit_scale:.3f}")

    # AQ5 先「实际大小 1:1」再「适应窗口」也能收回来（整图完整可见、不溢出）
    cv.zoom_actual()
    app.processEvents()
    big = cv.view_scale
    ed._top_buttons["zoom_fit"].click()
    app.processEvents()
    fits = (
        cv.view_scale < big
        and cv.off_x >= 0 and cv.off_y >= 0
        and cv.off_x + cv.base.width() * cv.view_scale <= cv.width() + 1
        and cv.off_y + cv.base.height() * cv.view_scale <= cv.height() + 1
    )
    record("AQ5 实际大小后适应窗口整图完整可见", fits,
           f"actual={big:.2f} fit={cv.view_scale:.2f} off=({cv.off_x:.0f},{cv.off_y:.0f})")

    # AQ6 镜像图标三角跟随墨色（旧代码写死近白 → 金底上只剩一条虚线）
    def _ink(btn) -> int:
        pm = btn.grab().toImage()
        return sum(1 for y in range(pm.height()) for x in range(pm.width())
                   if pm.pixelColor(x, y).alpha() > 0
                   and pm.pixelColor(x, y).red() < 200)

    ink_h, ink_v = _ink(ed._top_buttons["flip_h"]), _ink(ed._top_buttons["flip_v"])
    ok_aq6 = ink_h >= 45 and ink_v >= 45 and "QColor(245, 247, 250, alpha)" not in src_sd
    record("AQ6 镜像图标在金底上可见（墨色跟随）", ok_aq6,
           f"ink=({ink_h},{ink_v})")

    ed.hide()
    ed.deleteLater()
    app.processEvents()


def test_v46_scroll_stitch_robustness() -> None:
    """Stage AR  v46：网页长截图抗中断。

    用户反馈「截网页还是会经常中断」。根因（用仿真定位）：
      · 模板取自帧中部（第 86~206 行），要重叠 >= 206 行才可能匹配 —— 520px
        高的窗口单帧最多滚约 314px，而浏览器一滚常是 300~400px，一过线必失配；
      · new_start（重叠行数）被当成「新增行数」用，「重叠很少＝滚过头」于是被
        误判成「几乎没动」，连续 3 帧就假报「到底」；
      · 失配后继续往下滚，漏掉的内容越滚越远，永远补不回；
      · 网页 sticky 顶栏压在模板上，导致整段对不上。
    """
    import numpy as np
    from PIL import Image

    import snapback as sb

    app = QApplication.instance()

    rng = np.random.default_rng(11)
    # 尺寸按真实窗口取（约 900×520 的客户区），小窗口下模板会矮到几行、
    # 列带也窄，属于另一种边界，不是这次要覆盖的场景。
    H, W, PAGE = 520, 900, 2600
    base = rng.integers(0, 255, (PAGE, W)).astype(np.float32)
    page = (base * 0.5 + np.roll(base, 1, axis=1) * 0.25
            + np.roll(base, -1, axis=1) * 0.25)
    for y in range(0, PAGE, 70):
        page[y + 6:y + 30, 60:W - 60] *= 0.25
    page = np.clip(page, 0, 255).astype(np.uint8)

    def run(*, step_px: int = 80, swallow=(), popup=(), fixed_header: int = 0,
            per_frame: int = 0):
        """用假抓屏 / 假滚轮驱动真实 stitch_scroll，回读拼接质量。"""
        state = {"pos": 0, "n": 0}

        def fake_grab(_rect):
            state["n"] += 1
            f = page[state["pos"]: state["pos"] + H].copy()
            if fixed_header:
                f[:fixed_header] = page[:fixed_header]
            if state["n"] in popup:
                f[:] = 30
            return Image.fromarray(np.stack([f] * 3, -1))

        def fake_wheel(n):
            if state["n"] in swallow:      # 滚轮被吞：焦点进了 iframe 之类
                return
            # per_frame 模拟 scroll-snap：无论滚几格都吸附整整一屏
            delta = per_frame or abs(n) * step_px
            state["pos"] = min(PAGE - H, state["pos"] + delta)

        names = ("grab_region", "_send_mouse_wheel", "get_cursor_pos",
                 "set_cursor_pos", "find_floating_overlays", "is_key_pressed")
        orig = {n: getattr(sb, n) for n in names}
        sb.grab_region, sb._send_mouse_wheel = fake_grab, fake_wheel
        sb.get_cursor_pos = lambda: (0, 0)
        sb.set_cursor_pos = lambda x, y: None
        sb.find_floating_overlays = lambda r: []
        sb.is_key_pressed = lambda vk: False
        try:
            img, st = sb.stitch_scroll(
                sb.ScreenRect(0, 0, W, H), settle_seconds=0, retry_settle=0,
                hide_overlays=False, bottom_guard=0, max_frames=120,
            )
        finally:
            for n, v in orig.items():
                setattr(sb, n, v)
        arr = np.array(img)
        if fixed_header:                   # 长图顶部保留一次 sticky 顶栏
            arr = arr[fixed_header:]
        ref = page[fixed_header: fixed_header + arr.shape[0]]
        n = min(arr.shape[0], ref.shape[0])
        diff = float(np.abs(arr[:n].astype(int)
                            - np.stack([ref[:n]] * 3, -1).astype(int)).mean())
        return arr.shape[0], st, diff

    # AR1 逐行差改 75 分位：平坦页面上 1~2 行错位也能分出来
    page3 = np.stack([page] * 3, -1)
    acc1, fr1 = page3[:600].copy(), page3[380:780].copy()
    d_ok = sb.overlap_row_diff(acc1, fr1, 380)
    d_off = sb.overlap_row_diff(acc1, fr1, 378)
    top1, _ = sb.find_vertical_overlap(acc1, fr1, search_rows=700)
    ok_ar1 = d_ok <= 0.5 and d_off > d_ok and top1 == 380
    record("AR1 逐行差用 p75，2 行错位可辨且定位精确", ok_ar1,
           f"diff(380)={d_ok:.2f} diff(378)={d_off:.2f} top={top1}")

    # AR2 多模板带：单帧滚 500px（重叠只剩 100 行）仍能定位；旧参数必失手
    acc2, fr2 = page3[:700].copy(), page3[600:1120].copy()
    rows2 = min(72, max(40, H // 10))
    offs2 = [0, int(0.12 * (H - rows2)), int(0.25 * (H - rows2))]
    top2, sc2 = sb.find_vertical_overlap(
        acc2, fr2, search_rows=700, template_rows=rows2,
        template_offset=0, template_offsets=offs2,
    )
    top_old, _sc_old = sb.find_vertical_overlap(
        acc2, fr2, search_rows=700, template_rows=100, template_offset=67,
    )
    ok_ar2 = top2 == 600 and sc2 > 0.9 and top_old != 600
    record("AR2 多模板带可容忍半屏以上滚动（旧单模板失效）", ok_ar2,
           f"新 top={top2} score={sc2:.3f}；旧 top={top_old}")

    # AR3 每帧滚整整一屏（零重叠）不再假报「到底」，整页还原
    h3, st3, diff3 = run(per_frame=H)         # 每帧吸附整整一屏：零重叠
    ok_ar3 = h3 == PAGE and diff3 < 0.5 and st3["stop_reason"] == "reached-bottom"
    record("AR3 整屏步进（零重叠）不中断且整页还原", ok_ar3,
           f"高={h3}/{PAGE} 差={diff3:.3f} 结束={st3['stop_reason']} "
           f"降级={st3['degraded']}")

    # AR4 大步长（接近一整屏）也能连续拼接
    h4, st4, diff4 = run(step_px=100)         # 每帧 300px，重叠只剩 220
    ok_ar4 = h4 == PAGE and diff4 < 0.5
    record("AR4 大步长连续拼接无错位", ok_ar4,
           f"高={h4}/{PAGE} 差={diff4:.3f} 过头={st4['overshoots']}")

    # AR5 滚轮被吞几帧后恢复：不判到底、不加降级
    h5, st5, diff5 = run(step_px=80, swallow={5, 6, 7})
    ok_ar5 = h5 == PAGE and diff5 < 0.5 and st5["degraded"] == 0
    record("AR5 滚轮连续被吞后自动恢复", ok_ar5,
           f"高={h5}/{PAGE} 差={diff5:.3f} 重试={st5['retries']} 降级={st5['degraded']}")

    # AR6 中途整屏弹窗：原地重抓而不是继续往下滚，长图不缺内容
    h6, st6, diff6 = run(step_px=80, popup={6})
    ok_ar6 = h6 == PAGE and diff6 < 0.5 and st6["degraded"] == 0
    record("AR6 中途整屏弹窗后不丢内容", ok_ar6,
           f"高={h6}/{PAGE} 差={diff6:.3f} 重试={st6['retries']}")

    # AR7 固定顶栏检测：只量真正不动的行，页面没滚动时不误判
    prev7, cur7 = page[:400].copy(), page[100:500].copy()
    cur7[:80] = prev7[:80]
    fixed7 = sb.detect_top_fixed(prev7, cur7)
    still7 = sb.detect_top_fixed(prev7, prev7.copy())
    h8, st8, diff8 = run(step_px=80, fixed_header=80)
    ok_ar7 = (
        fixed7 == 80 and still7 == 0
        # 长图 = 顶栏一次(80) + 内容(PAGE-80)；比对时已去掉顶栏那 80 行
        and st8["fixed_top"] == 80 and h8 == PAGE - 80 and diff8 < 0.5
    )
    record("AR7 固定顶栏高度检测 + 只保留一次", ok_ar7,
           f"detect={fixed7} still={still7} 内容={h8}/{PAGE - 80} 差={diff8:.3f}")

    # AR8 源码标记，防止后续改回旧实现
    from pathlib import Path as _Path
    src_sb = _Path("snapback.py").read_text(encoding="utf-8")
    ok_ar8 = (
        "np.percentile(rows, 75)" in src_sb
        and "template_offsets" in src_sb
        and "detect_top_fixed" in src_sb
        and 'stats["degraded"]' in src_sb
        and "new_start > content_h + 2" in src_sb
    )
    record("AR8 抗中断实现标记齐全", ok_ar8, f"marks={ok_ar8}")


def test_v47_default_split_rows() -> None:
    """Stage AS：v47 命令面板「左启动 / 右定默认」拆分（设计稿 J）。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtCore import QPoint, Qt
    from PySide6.QtWidgets import QApplication

    import i18n
    from hotkeys import CAPTURE_MODES, Hotkey
    from snapui import MainWindow, make_icon
    from ui_theme import PICK_W

    print("\n--- Stage AS: v47 默认方式拆分行 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_ui = Path(__file__).with_name("snapui.py").read_text(encoding="utf-8")

    tmp = TemporaryDirectory(prefix="snaptool-as-")
    mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
    mw.show()
    app.processEvents()
    panel = mw._panel

    # AS1 三种方式各切成左右两块：整行仍是按钮，行尾多出 78px 窄条
    ok_as1 = (
        set(panel._pickers) == set(CAPTURE_MODES)
        and all(pk.width() == PICK_W and pk.height() == 44
                and pk.parent() is panel._rows[f"mode_{m}"]
                for m, pk in panel._pickers.items())
        # 窄条贴在行尾：右侧只留 12px 内边距
        and all(pk.geometry().right() == panel._rows[f"mode_{m}"].width() - 13
                for m, pk in panel._pickers.items())
    )
    record("AS1 三行各拆成整行 + 78px 行尾窄条", ok_as1,
           f"宽={[pk.width() for pk in panel._pickers.values()]}")

    # AS2 左半边只截图（不改默认），右半边只定默认（不截图）
    caps: list = []
    modes: list = []
    mw.capture_requested.connect(lambda m: caps.append(m))
    mw.mode_changed.connect(lambda m: modes.append(m))
    panel._rows["mode_window"].click()
    left_only = caps == ["window"] and not modes and mw._mode == "rect"
    panel._pickers["window"].click()
    right_only = caps == ["window"] and modes == ["window"] and mw._mode == "window"
    record("AS2 左侧立刻截图 / 右侧只设默认", left_only and right_only,
           f"caps={caps} modes={modes} mode={mw._mode}")

    # AS3 同一时刻只有一行高亮 + 只有它那条窄条是选中态
    hl = [m for m in CAPTURE_MODES if panel._rows[f"mode_{m}"]._highlight]
    sel = [m for m, pk in panel._pickers.items() if pk.is_selected()]
    panel._pickers["fullscreen"].click()
    app.processEvents()
    hl2 = [m for m in CAPTURE_MODES if panel._rows[f"mode_{m}"]._highlight]
    sel2 = [m for m, pk in panel._pickers.items() if pk.is_selected()]
    ok_as3 = (hl == ["window"] and sel == ["window"]
              and hl2 == ["fullscreen"] and sel2 == ["fullscreen"])
    record("AS3 高亮与选中态独占且一起移动", ok_as3,
           f"{hl}/{sel} -> {hl2}/{sel2}")

    # AS4 左列 7 行（VA55.0 加「打开图片」）、右列 6 行；滚动长截图不分栏，右侧只留箭头
    left_keys = ("mode_rect", "mode_window", "mode_fullscreen", "long_capture",
                 "open_image", "ocr", "pin_clipboard")
    right_keys = ("hotkey", "pin_hotkey", "language", "pen_smooth",
                  "help_help", "about")
    gone = [k for k in ("dir", "default_mode", "help_cli", "upgrade")
            if k in panel._rows]
    long_row = panel._rows["long_capture"]
    ok_as4 = (
        all(k in panel._rows for k in left_keys + right_keys)
        and len(panel._rows) == 13 and not gone
        and long_row.picker() is None
        and not long_row.key_label.isHidden()
        and not long_row.key_label.pixmap().isNull()
    )
    record("AS4 左7右6行、删掉3行、长截图只留箭头", ok_as4,
           f"rows={len(panel._rows)} gone={gone} arrow={not long_row.key_label.pixmap().isNull()}")

    # AS5 「默认方式」列标题正对下方窄条（中心对齐）
    lbl = panel._lbl_pick
    dxs = []
    for m, pk in panel._pickers.items():
        cx_pk = pk.mapTo(mw, QPoint(0, 0)).x() + pk.width() / 2
        cx_lb = lbl.mapTo(mw, QPoint(0, 0)).x() + lbl.width() / 2
        dxs.append(abs(cx_pk - cx_lb))
    ok_as5 = max(dxs) <= 2 and lbl.width() == PICK_W and lbl.text() == "默认方式"
    record("AS5 「默认方式」列标题与窄条对齐", ok_as5,
           f"偏差={max(dxs):.1f} 标题={lbl.text()!r}")

    # AS6 换语言不撑破：面板宽度夹在 600~700，说明文字用省略号而不是硬切
    widths = {}
    for code in ("zh_CN", "en", "ja", "de"):
        i18n.LANG.set_preference(code, persist=False)
        app.processEvents()
        panel.retranslate_ui()          # 显式刷新，不依赖信号时序
        app.processEvents()
        widths[code] = panel.card.minimumWidth()
    i18n.LANG.set_preference("zh_CN", persist=False)
    app.processEvents()
    panel.retranslate_ui()
    from ui_theme import ElideLabel
    src_ui_theme = Path(__file__).with_name("ui_theme.py").read_text(encoding="utf-8")
    ok_as6 = (
        all(560 <= w <= 700 for w in widths.values())   # 有下限也有上限，不撑破屏幕
        and isinstance(panel._rows["long_capture"].desc_label, ElideLabel)
        and "ElideRight" in src_ui_theme
    )
    record("AS6 多语言面板宽度受控 + 说明文字省略", ok_as6, f"宽度={widths}")

    # AS7 面板里不再有“默认截图模式”“打开保存目录”“命令行参数”三行
    dead_text = ("默认截图模式", "打开保存目录", "命令行参数")
    titles = [r.title_label.text() for r in panel._rows.values()]
    ok_as7 = (not [x for x in titles if x in dead_text]
              and not {"dir", "default_mode", "help_cli"} & set(panel._rows))
    record("AS7 面板不再出现被移除的三行", ok_as7,
           f"残留标题={[x for x in titles if x in dead_text]}")

    mw.close()
    mw.deleteLater()
    app.processEvents()
    tmp.cleanup()


def test_v48_about_cleanup() -> None:
    """Stage AT  「关于」去掉技术栈 / 第三方许可，改由随包文本文件承载。"""
    from pathlib import Path

    import i18n
    from i18n_docs import about_html

    # AT1 关于正文（8 语言）不再出现技术栈与许可证字样
    banned = (
        "技术栈", "技術棧", "技術:", "기술:", "Built with", "Technologies :",
        "Technik:", "Tecnología:",
        "第三方组件许可", "Third-party license", "第三方ライセンス",
        "서드파티 라이선스", "Licences tierces", "Drittanbieter-Lizenzen",
        "Licencias de terceros",
        "LGPL", "Apache-2.0", "ONNX Runtime", "PySide6",
    )
    bad = []
    for code in i18n.LANGS:
        html = about_html(code)
        hit = [w for w in banned if w in html]
        if hit:
            bad.append(f"{code}:{hit[:2]}")
    record("AT1 关于 8 语言不再含技术栈/许可", not bad, f"命中={bad[:2]}")

    # AT2 许可声明改由随包文本文件承载，关键组件与条款齐全
    lic = Path(__file__).with_name("THIRD-PARTY-LICENSES.txt")
    txt = lic.read_text(encoding="utf-8") if lic.is_file() else ""
    need = ("Python 3.13", "PySide6", "LGPL-3.0", "RapidOCR", "OpenCV",
            "Apache-2.0", "ONNX Runtime", "MIT", "_internal/")
    missing = [w for w in need if w not in txt]
    ok_at2 = lic.is_file() and len(txt) > 1200 and not missing
    # LGPL 合规要点：说明动态链接、可自行替换库文件
    ok_at2 = ok_at2 and ("可自行替换" in txt or "replace" in txt)
    record("AT2 随包许可文件齐全（含 LGPL 可替换说明）", ok_at2,
           f"缺失={missing} 字节={len(txt)}")

    # AT3 打包配置把它收进发行版，并在发行目录根部再放一份
    spec = Path(__file__).with_name("SnapTool.spec").read_text(encoding="utf-8")
    ok_at3 = ("('THIRD-PARTY-LICENSES.txt', '.')" in spec
              and "DISTPATH" in spec
              and "THIRD-PARTY-LICENSES.txt', _dst" in spec)
    record("AT3 打包配置随包分发许可文件", ok_at3,
           f"datas={'THIRD-PARTY-LICENSES.txt' in spec}")


def test_v51_long_capture_restore_scroll() -> None:
    """Stage AU  恢复 v48 滚动 + 去掉确定按钮 + 提示结束方式 + 保留标注。"""
    from pathlib import Path

    import numpy as np
    import snapback as sb
    from PIL import Image

    import snap as snapmod

    app = QApplication.instance() or QApplication(sys.argv)

    # AU1 控制条无确定按钮，提示写明三种结束方式
    bar = snapmod.BusyBar()
    no_btn = (not hasattr(bar, "finish_btn")
              and not hasattr(bar, "finish_clicked"))
    hint = bar.hint.text()
    hint_ok = ("右键" in hint and "Esc" in hint and "滚到底" in hint)
    record("AU1 控制条无确定键且提示三种结束方式", no_btn and hint_ok,
           f"no_btn={no_btn} hint={hint}")

    # AU2 恢复 v48：拼接时每帧锁定光标、结束写回起点
    names = ("grab_region", "find_vertical_overlap", "_send_mouse_wheel",
             "get_cursor_pos", "set_cursor_pos")
    orig = {n: getattr(sb, n) for n in names}
    calls: dict = {"wheels": 0, "cursor": 0, "pos": []}
    try:
        frame = np.full((60, 60, 3), 120, dtype=np.uint8)
        sb.grab_region = lambda _r: Image.fromarray(frame)
        sb.find_vertical_overlap = lambda a, b, **kw: (0, 0.99)
        sb._send_mouse_wheel = lambda n: calls.__setitem__(
            "wheels", calls["wheels"] + 1)
        sb.get_cursor_pos = lambda: (9999, 9999)
        def fake_set(x, y):
            calls["cursor"] += 1
            calls["pos"].append((x, y))
        sb.set_cursor_pos = fake_set
        _, st = sb.stitch_scroll(
            sb.ScreenRect(100, 200, 600, 400), settle_seconds=0,
            max_frames=3, hide_overlays=False, bottom_guard=0,
        )
        # 每帧滚轮前锁到选区右侧滚动条 (x≈690)；结束写回起点 (9999,9999)
        locked = [p for p in calls["pos"] if p != (9999, 9999)]
        ok_au2 = (calls["wheels"] >= 1 and len(locked) >= calls["wheels"]
                  and st["cursor_restored"]
                  and calls["pos"][-1] == (9999, 9999)
                  and all(680 <= p[0] <= 695 for p in locked))
    finally:
        for n, v in orig.items():
            setattr(sb, n, v)
    record("AU2 恢复每帧锁定光标到滚动条、结束写回起点", ok_au2,
           f"wheels={calls['wheels']} locked={len(locked)} "
           f"first={calls['pos'][:2]} last={calls['pos'][-1:]}")

    # AU3 源码接线：v49/v50 的"不抢光标 + 跟鼠标走"痕迹全部清除
    src_snap = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    src_back = Path(__file__).with_name("snapback.py").read_text(encoding="utf-8")
    ok_au3 = (
        "self._open_editor(qimg, [])" in src_snap        # 保留标注
        and "PreviewWindow(qimg" not in src_snap
        and "place_bar_outside(" in src_snap
        and "place_bar_near_cursor" not in src_snap
        and "bar_exclude_rect" not in src_snap
        and "finish_clicked" not in src_snap
        and "finish_btn" not in src_snap
        and "set_cursor_pos(cx, cy)" in src_back          # 恢复滚动核心
        and "set_cursor_pos(*saved_cursor)" in src_back
        and "cursor_parked" not in src_back
        and "def cursor_in_exclude(" not in src_back
    )
    record("AU3 恢复 v48 滚动核心、清除跟鼠标走痕迹、保留标注", ok_au3,
           f"scroll_core={'set_cursor_pos(cx, cy)' in src_back} "
           f"editor={'self._open_editor(qimg, [])' in src_snap}")

    # AU4 右键 / Esc 结束仍有效（ScrollControl 语义不变）
    st = {"r": False, "pos": (9999, 9999)}
    sb.get_cursor_pos = lambda: st["pos"]
    orig_left = sb.is_key_pressed
    sb.is_key_pressed = lambda vk: bool(st["r"]) and vk == sb.VK_RBUTTON
    try:
        c = sb.ScrollControl()
        c.poll()
        st["r"] = True
        c.poll()
        ok_au4 = c.should_stop() and c.stop_reason == "user-right-click"
    finally:
        sb.is_key_pressed = orig_left
    record("AU4 右键结束仍有效", ok_au4, f"reason={c.stop_reason}")


def test_v511_version_in_about() -> None:
    """Stage AV  「关于」窗口显示软件版本号（8 语言）。"""
    from i18n import LANGS, placeholders
    from i18n_docs import about_html
    from snapui import ABOUT_HTML, APP_VERSION

    record("AV1 版本号常量为 VA56.0-AI", APP_VERSION == "VA56.0-AI", APP_VERSION)
    record("AV2 简中关于正文含版本号",
           f"版本：{APP_VERSION}" in ABOUT_HTML, APP_VERSION)

    bad = [code for code in LANGS if APP_VERSION not in about_html(code)]
    record("AV3 八语言关于正文均含版本号", not bad, f"缺失={bad}")

    row = __import__("i18n_data")._ROWS.get("版本：{version}", ())
    same = len(row) == len(LANGS) and len({frozenset(placeholders(x)) for x in row}) == 1
    record("AV4 版本号标签 8 语言占位符一致", same, f"占位符行数={len(row)}")


def test_v521_recording_settings() -> None:
    """Stage AW：V52.1 录屏热键可改 / GIF 导出 / 取消弹窗 / 头部隐藏。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    import recording_settings as rs
    from hotkeys import Hotkey, HotkeyDialog
    from recording_ui import RecordPanel
    from snapui import MainWindow, make_icon

    print("\n--- Stage AW: V52.1 录屏设置升级 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-aw-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        # AW1 录屏热键默认 F9、可持久化、非法值回退
        hk = rs.load_rec_hotkey()
        ok_aw1 = (hk.mods == 0 and hk.vk == 0x78 and hk.label() == "F9")
        custom = Hotkey(0x0002, 0x52)  # Ctrl+R
        rs.save_rec_hotkey(custom)
        ok_aw1 = ok_aw1 and rs.load_rec_hotkey() == custom
        record("AW1 录屏热键默认 F9 且可持久化", ok_aw1,
               f"default={hk.label()} saved={rs.load_rec_hotkey().label()}")

        # AW2 Export format 默认 MP4、GIF 可持久化、非法值回退
        fmt = rs.load_export_format()
        rs.save_export_format("GIF")
        ok_aw2 = (fmt == "MP4" and rs.load_export_format() == "GIF")
        record("AW2 导出格式默认 MP4 且 GIF 可持久化", ok_aw2,
               f"default={fmt} saved={rs.load_export_format()}")

        # AW3 改键对话框允许 F1~F12 单键（录屏热键 F9 场景）
        dlg = HotkeyDialog(Hotkey(0, 0x78), None, allow_bare=True)
        ok_aw3 = dlg._valid(Hotkey(0, 0x78)) and dlg._valid(Hotkey(0, 0x70))
        dlg2 = HotkeyDialog(Hotkey(0, 0x78), None)
        ok_aw3 = ok_aw3 and not dlg2._valid(Hotkey(0, 0x78))
        record("AW3 改键框 allow_bare 才允许 F 单键", ok_aw3,
               f"bare={dlg._valid(Hotkey(0,0x78))} strict={dlg2._valid(Hotkey(0,0x78))}")

        # AW4 GIF 转换函数存在且可被导入（真实转码另做端到端验证）
        from recorder.video import convert_mp4_to_gif
        ok_aw4 = callable(convert_mp4_to_gif)
        record("AW4 GIF 转换函数可用", ok_aw4, f"callable={ok_aw4}")

        # AW5 录屏面板有导出格式行、热键行可点发信号、头部隐藏
        rp = RecordPanel()
        hits: list = []
        rp.hotkey_requested.connect(lambda: hits.append("hk"))
        rp._rows["hotkey"].click()
        ok_aw5 = (
            hasattr(rp, "_row_format")
            and rp._row_format.current_text() in ("MP4", "GIF")
            and bool(hits)
            and rp._title.isHidden()
        )
        record("AW5 录屏面板新行与头部隐藏", ok_aw5,
               f"fmt={rp._row_format.current_text() if hasattr(rp,'_row_format') else None} hits={hits}")

        # AW6 主窗口截图页头部隐藏但控件保留（兼容自测/托盘）
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(tmp.name))
        ok_aw6 = (
            mw._panel._logo.isHidden()
            and mw._panel._title.isHidden()
            and mw._panel._btn_quit.isHidden()
            and hasattr(mw, "record_hotkey_requested")
        )
        record("AW6 两页头部隐藏且控件保留", ok_aw6,
               f"logo_hidden={mw._panel._logo.isHidden()} has_sig={hasattr(mw,'record_hotkey_requested')}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v522_shot_start_and_dir_dialog() -> None:
    """Stage AX：V52.2 截图页「开始截图」按钮 + 保存位置对话框防卡死。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication
    from hotkeys import Hotkey
    from snapui import MainWindow, make_icon

    print("\n--- Stage AX: V52.2 开始截图按钮 / 保存位置防卡死 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-ax-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        mw = MainWindow(make_icon(), Hotkey(), "window", Path(tmp.name))
        btn = getattr(mw._panel, "_btn_start_shot", None)

        # AX1 截图页底部按钮存在、文案带热键、高度与录屏按钮一致
        ok_ax1 = (
            btn is not None
            and not btn.isHidden()
            and "开始截图" in btn.text()
            and Hotkey().label() in btn.text()
            and btn.height() == mw._record_panel._btn_start.height()
        )
        record("AX1 截图页底部「开始截图」按钮就绪", ok_ax1,
               f"text={btn.text() if btn else None}")

        # AX2 点击按当前默认方式发截图信号
        hits: list[str] = []
        mw.capture_requested.connect(lambda m: hits.append(m))
        btn.click()
        ok_ax2 = hits == ["window"]
        record("AX2 开始截图按默认方式触发", ok_ax2, f"hits={hits}")

        # AX3 截图热键变化后按钮文案同步
        hk = Hotkey(0x0002, 0x52)  # Ctrl + R
        mw.set_hotkey(hk)
        ok_ax3 = hk.label() in btn.text()
        record("AX3 截图热键改动同步按钮文案", ok_ax3, f"text={btn.text()}")

        # AX4 保存位置对话框有目录容错与异常兜底（V52.3 起原生优先、MTA 回退）
        src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
        start = src.find("def _choose_record_dir")
        end = src.find("\n    def ", start + 10)
        body = src[start:end] if start >= 0 else ""
        ok_ax4 = (
            "ShowDirsOnly" in body
            and "os.path.isdir" in body
            and "except Exception" in body
            and 'None, t("选择录屏保存位置")' in body
        )
        record("AX4 保存位置对话框有容错与异常兜底", ok_ax4,
               f"body_len={len(body)}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v523_help_browser_and_native_dialog() -> None:
    """Stage AY：V52.3 说明改用浏览器打开 + 保存位置优先原生对话框。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QApplication

    import i18n_docs
    from snapui import MainWindow  # noqa: F401 —— 确保 UI 模块可导入

    print("\n--- Stage AY: V52.3 浏览器帮助 / 原生保存位置 ---")
    app = QApplication.instance() or QApplication(sys.argv)
    tmp = tempfile.TemporaryDirectory(prefix="snaptool-ay-")
    old_home = os.environ.get("SNAPTOOL_HOME")
    os.environ["SNAPTOOL_HOME"] = tmp.name
    try:
        # AY1 浏览器版帮助 HTML 结构完整
        html = i18n_docs.help_page_html("help")
        ok_ay1 = (
            'charset="utf-8"' in html
            and "viewport" in html
            and "<title>" in html
            and "<h2>" in html
            and html.count("<h2>") >= 11
        )
        record("AY1 浏览器版帮助含 charset/title/正文", ok_ay1,
               f"len={len(html)} h2={html.count('<h2>')}")

        # AY2 7 种非简中语言都能生成浏览器版
        bad = [c for c in ("zh_TW", "en", "ja", "ko", "fr", "de", "es")
               if "<title>" not in i18n_docs.help_page_html("help", c)]
        record("AY2 七语言帮助均可生成浏览器版", not bad, f"缺失={bad}")

        # AY3 落盘为 UTF-8 且内容完整（模拟 _open_help_in_browser 写文件）
        path = Path(tmp.name) / "help" / "help.html"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(html, encoding="utf-8")
        text = path.read_text(encoding="utf-8")
        ok_ay3 = ('charset="utf-8"' in text and "<h2>" in text and text == html)
        record("AY3 帮助 HTML 落盘 UTF-8 可读", ok_ay3,
               f"bytes={path.stat().st_size}")

        # AY4 使用说明走浏览器、不再弹内置窗口
        src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
        ok_ay4 = (
            "def _open_help_in_browser" in src
            and "QDesktopServices.openUrl" in src
            and "self._open_help_in_browser(topic" in src
            and "self._help_window = HelpWindow()" not in src
        )
        record("AY4 使用说明改用浏览器打开", ok_ay4, f"ok={ok_ay4}")

        # AY5 保存位置改为 COM 原生 IFileOpenDialog（V52.4），Qt 只做兜底
        start = src.find("def _choose_record_dir")
        end = src.find("\n    def ", start + 10)
        body = src[start:end] if start >= 0 else ""
        ok_ay5 = (
            "from folder_picker import pick_folder" in body
            and 'pick_folder(t("选择录屏保存位置")' in body
            and "DontUseNativeDialog" in body          # 仅兜底分支
            and "os.path.isdir" in body
        )
        record("AY5 保存位置优先原生 COM 对话框", ok_ay5,
               f"body_len={len(body)}")
    finally:
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v524_native_folder_picker() -> None:
    """Stage AZ：V52.4 保存位置改用 COM IFileOpenDialog 现代选择文件夹窗口。"""
    from pathlib import Path

    import folder_picker

    print("\n--- Stage AZ: V52.4 原生选择文件夹（IFileOpenDialog） ---")

    # AZ1 模块导出 pick_folder / available
    ok_az1 = (
        callable(getattr(folder_picker, "pick_folder", None))
        and callable(getattr(folder_picker, "available", None))
    )
    record("AZ1 folder_picker 提供 pick_folder/available", ok_az1, "ok" if ok_az1 else "缺失")

    # AZ2 关键常量与 CLSID 正确（FOS_PICKFOLDERS 才只选文件夹）
    ok_az2 = (
        folder_picker.FOS_PICKFOLDERS == 0x20
        and folder_picker.FOS_FORCEFILESYSTEM == 0x40
        and folder_picker.SIGDN_FILESYSPATH == 0x80058000
        and folder_picker._CLSID_FILE_OPEN_DIALOG.upper()
        == "{DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7}"
        and folder_picker._IID_FILE_OPEN_DIALOG.upper()
        == "{D57C7288-D4AD-4768-BE02-9D969532D960}"
    )
    record("AZ2 FOS_PICKFOLDERS 与 CLSID/IID 正确", ok_az2, "ok" if ok_az2 else "常量不符")

    # AZ3 原生对话框对象可创建（只创建不弹窗）
    ok_az3 = folder_picker.available()
    record("AZ3 原生 IFileOpenDialog 可创建", ok_az3, "available" if ok_az3 else "不可用")

    # AZ4 纯 ctypes 实现，不引入 comtypes / pywin32 依赖
    mod_src = Path(__file__).with_name("folder_picker.py").read_text(encoding="utf-8")
    ok_az4 = (
        "import comtypes" not in mod_src
        and "import win32com" not in mod_src
        and "ctypes" in mod_src
        and "FOS_PICKFOLDERS" in mod_src
        and "RPC_E_CHANGED_MODE" in mod_src
    )
    record("AZ4 纯 ctypes 实现且带 MTA 兜底", ok_az4, f"len={len(mod_src)}")

    # AZ5 主程序接入原生选择器，旧探针移除
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok_az5 = (
        "_native_shell_dialog_safe" not in snap_src
        and "from folder_picker import pick_folder" in snap_src
        and "main_window.isVisible()" in snap_src
    )
    record("AZ5 主程序接入原生选择器并移除旧探针", ok_az5, "ok" if ok_az5 else "未接入")


def test_v525_cursor_and_open_folder() -> None:
    """Stage BA：V52.5 鼠标指针真正画进视频 + 录屏页「打开文件夹」。"""
    from pathlib import Path

    import numpy as np
    from PySide6.QtWidgets import QApplication

    import cursor_overlay
    import i18n
    import i18n_docs
    from recording_ui import RecordPanel

    print("\n--- Stage BA: V52.5 鼠标指针 / 打开文件夹 ---")

    # BA1 录制核心接收 show_cursor 并逐帧叠加
    v_src = (Path(__file__).with_name("recorder") / "video.py").read_text(encoding="utf-8")
    ok_ba1 = (
        "show_cursor: bool = False" in v_src
        and "from cursor_overlay import overlay_cursor" in v_src
        and "if self.show_cursor:" in v_src
        and "overlay_cursor(" in v_src
    )
    record("BA1 录制核心支持 show_cursor 并叠加", ok_ba1, f"len={len(v_src)}")

    # BA2 面板开关真的传给了录制核心
    f_src = Path(__file__).with_name("recording_flow.py").read_text(encoding="utf-8")
    ok_ba2 = 'show_cursor=bool(settings.get("cursor", False))' in f_src
    record("BA2 面板鼠标开关传入录制线程", ok_ba2, "ok" if ok_ba2 else "未传参")

    # BA3 注入假光标验证 RGBA 合成（不依赖真实鼠标位置）
    original = cursor_overlay.load_cursor
    total = 0
    try:
        patch = np.zeros((4, 4, 4), dtype=np.uint8)
        patch[:, :, :3] = 255
        patch[:, :, 3] = 255
        cursor_overlay.load_cursor = lambda: (10, 10, 0, 0, patch)
        frame = np.zeros((40, 40, 3), dtype=np.uint8)
        out = cursor_overlay.overlay_cursor(frame, 0, 0, 40, 40)
        total = int(out.sum())
        ok_ba3 = out is frame and total > 0 and int(out[10:14, 10:14].sum()) > 0
    finally:
        cursor_overlay.load_cursor = original
    record("BA3 光标像素合成到视频帧", ok_ba3, f"sum={total}")

    # BA4 录屏页有「打开文件夹」入口，主程序接了信号
    app = QApplication.instance() or QApplication(sys.argv)
    panel = RecordPanel()
    ui_src = Path(__file__).with_name("recording_ui.py").read_text(encoding="utf-8")
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok_ba4 = (
        "dir_open_requested = Signal()" in ui_src
        and "open_dir" in panel._rows
        and "dir_open_requested.connect(self._open_record_dir)" in snap_src
        and "def _open_record_dir" in snap_src
        and "QDesktopServices.openUrl" in snap_src
    )
    record("BA4 打开文件夹入口已接入", ok_ba4, f"rows={len(panel._rows)}")

    # BA5 八语言帮助都提到「打开文件夹」
    keywords = {
        "zh_CN": "打开文件夹", "zh_TW": "開啟資料夾", "en": "Open Folder",
        "ja": "フォルダーを開く", "ko": "폴더 열기", "fr": "Ouvrir le dossier",
        "de": "Ordner öffnen", "es": "Abrir carpeta",
    }
    bad = [code for code, word in keywords.items()
           if word not in i18n_docs.help_html(code)]
    record("BA5 八语言帮助含打开文件夹说明", not bad, f"缺失={bad}")


def test_v526_clipboard_copy() -> None:
    """Stage BB：V52.6 截图复制明确清掉旧文本、写入图片并校验。"""
    from pathlib import Path

    import clipboard_image
    import i18n_data
    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication

    print("\n--- Stage BB: V52.6 剪贴板复制 ---")

    # BB1 统一走原生写图模块：清空旧内容 + 校验 + 回退
    src = Path(__file__).with_name("clipboard_image.py").read_text(encoding="utf-8")
    ok_bb1 = (
        "EmptyClipboard()" in src
        and "SetClipboardData(fmt, hmem)" in src
        and "GetClipboardData(CF_DIBV5)" in src
        and "def put_image" in src
        and "clip.setImage(img)" in src
    )
    record("BB1 写图模块含清旧内容/校验/回退", ok_bb1, f"len={len(src)}")

    # BB2 QImage → DIB 头正确（32bpp、自下而上、长度对齐）
    img = QImage(6, 4, QImage.Format_ARGB32)
    img.fill(QColor(0, 0, 0, 0))
    img.setPixelColor(0, 0, QColor(10, 20, 30, 255))
    img.setPixelColor(0, 3, QColor(40, 50, 60, 255))
    dib = clipboard_image._dib_from_qimage(img)
    hdr = clipboard_image._BITMAPINFOHEADER.from_buffer_copy(dib[:40])
    ok_bb2 = (
        hdr.biWidth == 6 and hdr.biHeight == 4
        and hdr.biBitCount == 32 and hdr.biCompression == 0
        and len(dib) == 40 + 6 * 4 * 4
    )
    record("BB2 DIB 头与像素长度正确", ok_bb2,
           f"w={hdr.biWidth} h={hdr.biHeight} bpp={hdr.biBitCount} len={len(dib)}")

    # BB3 DIB 像素自下而上，BGRA 字节序正确
    first = bytes(dib[40:44])
    ok_bb3 = first == bytes((60, 50, 40, 255))
    record("BB3 DIB 像素自下而上且 BGRA 正确", ok_bb3, f"first={list(first)}")

    # BB4 原生路径失败时回退 Qt，且旧文本被清掉、图片可读回
    app = QApplication.instance() or QApplication(sys.argv)
    clip = app.clipboard()
    old_put, old_has = clipboard_image._native_put, clipboard_image._native_has_image
    ok_put, text_after = False, ""
    try:
        clipboard_image._native_put = lambda _dib, _dibv5=None, _png=None: False
        clipboard_image._native_has_image = lambda: False
        clip.setText("旧文本")
        ok_put = clipboard_image.put_image(img)
        text_after, img_after = clip.text(), clip.image()
        ok_bb4 = (
            ok_put and text_after == ""
            and img_after.size() == img.size()
            and img_after.pixelColor(0, 0) == img.pixelColor(0, 0)
        )
    finally:
        clipboard_image._native_put = old_put
        clipboard_image._native_has_image = old_has
        clip.clear()
    record("BB4 复制图片后旧文本被清除", ok_bb4,
           f"ok={ok_put} text={text_after!r}")

    # BB5 主程序 / 贴图窗口不再直接 setImage，全部走统一入口
    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    pin_src = Path(__file__).with_name("pinwindow.py").read_text(encoding="utf-8")
    ok_bb5 = (
        "from clipboard_image import put_image as clipboard_put_image" in snap_src
        and "QApplication.clipboard().setImage" not in snap_src
        and "QApplication.clipboard().setImage" not in pin_src
        and snap_src.count("clipboard_put_image(") >= 3
        and "clipboard_put_image(self._base)" in pin_src
    )
    record("BB5 所有图片复制入口统一", ok_bb5,
           f"snap调用={snap_src.count('clipboard_put_image(')}")

    # BB6 复制失败不再静默：明确提示 + 警告图标
    ok_bb6 = (
        't("复制失败，请重试")' in snap_src
        and "QSystemTrayIcon.Warning" in snap_src
    )
    record("BB6 复制失败有明确提示", ok_bb6)

    # BB7 八语言都有失败提示词条
    row = i18n_data._ROWS.get("复制失败，请重试", ())
    record("BB7 八语言失败提示词条齐全", len(row) == 8 and all(row), f"n={len(row)}")

    # BB8 VA54.3 抠图透明：DIBV5 头带 alpha 掩码，透明像素 alpha 原样保留
    dibv5 = clipboard_image._dibv5_from_qimage(img)
    hv5 = clipboard_image._BITMAPV5HEADER.from_buffer_copy(dibv5[:124])
    ok_bb8 = (
        hv5.biSize == 124
        and hv5.biBitCount == 32
        and hv5.biCompression == clipboard_image.BI_BITFIELDS
        and hv5.bV5RedMask == 0x00FF0000
        and hv5.bV5GreenMask == 0x0000FF00
        and hv5.bV5BlueMask == 0x000000FF
        and hv5.bV5AlphaMask == 0xFF000000
        and len(dibv5) == 124 + 6 * 4 * 4
    )
    record("BB8 DIBV5 带 alpha 掩码（透明不再变黑）", ok_bb8,
           f"size={hv5.biSize} alphaMask=0x{hv5.bV5AlphaMask:08X} len={len(dibv5)}")

    # BB9 DIBV5 像素里的 alpha 字节没被改成 255（透明点仍是 0）
    # img 只有 (0,0) 和 (0,3) 是不透明，其余全透明；DIBV5 自下而上，
    # 第一行像素对应图像 y=3 行，(0,3) 是 (40,50,60,255) BGRA
    first_px = bytes(dibv5[124:128])
    transparent_px = bytes(dibv5[128:132])
    ok_bb9 = (first_px == bytes((60, 50, 40, 255))
              and transparent_px[3] == 0)
    record("BB9 DIBV5 透明像素 alpha 保留为 0", ok_bb9,
           f"first={list(first_px)} transparent={list(transparent_px)}")

    # BB10 PNG 格式带真透明，且 put_image 会同时写三种格式
    png = clipboard_image._png_from_qimage(img)
    png_ok = (png is not None and png[:8] == b"\x89PNG\r\n\x1a\n")
    call_ok = ("_dibv5_from_qimage" in src
               and "_png_from_qimage" in src
               and "_native_put(dib, dibv5, png)" in src)
    record("BB10 PNG 透明格式与三格式同时写入", png_ok and call_ok,
           f"png={len(png) if png else 0} call={call_ok}")

    # BB8 八语言帮助都说明「复制图片会清掉旧文本」
    import i18n
    import i18n_docs
    bad = [code for code in i18n_data.LANGS
           if i18n.LANG.translate("剪贴板复制说明", lang=code) not in i18n_docs.help_html(code)]
    record("BB8 八语言帮助含剪贴板说明", not bad, f"缺失={bad}")


def test_v526_clipboard_native_ptr() -> None:
    """Stage BC：原生写图的 Win64 句柄必须显式声明为指针，否则剪贴板写不进去。"""
    from pathlib import Path

    src = Path(__file__).with_name("clipboard_image.py").read_text(encoding="utf-8")
    print("\n--- Stage BC: V52.6 剪贴板 Win64 句柄修复 ---")

    # BC1 返回句柄的 Win32 API 必须声明为 c_void_p（64 位不被截断）
    ok_bc1 = (
        "k32.GlobalAlloc.restype = ctypes.c_void_p" in src
        and "k32.GlobalLock.restype = ctypes.c_void_p" in src
        and "u32.SetClipboardData.restype = ctypes.c_void_p" in src
        and "u32.GetClipboardData.restype = ctypes.c_void_p" in src
        and "k32.GlobalFree.restype = ctypes.c_void_p" in src
    )
    record("BC1 句柄类 API 声明为 c_void_p", ok_bc1)

    # BC2 所有用到的 API 都声明了 argtypes（避免默认 32 位传参）
    api_names = ["OpenClipboard", "CloseClipboard", "EmptyClipboard",
                 "SetClipboardData", "GetClipboardData", "EnumClipboardFormats",
                 "GlobalAlloc", "GlobalLock", "GlobalUnlock", "GlobalFree"]
    ok_bc2 = all(name + ".argtypes" in src for name in api_names)
    record("BC2 所有 Win32 API 声明 argtypes", ok_bc2,
           f"缺失={[n for n in api_names if n + '.argtypes' not in src]}")

    # BC3 _native_put / _native_has_image 使用配置好的句柄而非临时 windll
    ok_bc3 = (
        "user32, kernel32 = _user32, _kernel32" in src
        and "user32 = _user32" in src
        and "_user32, _kernel32 = _setup_win32()" in src
        and "ctypes.windll.user32" not in src.split("def _native_put")[1]
    )
    record("BC3 原生函数复用已配置句柄", ok_bc3)

    # BC4 写图成功后校验：既有位图，又无文本格式残留
    ok_bc4 = (
        "def _native_text_formats()" in src
        and "if not _native_text_formats():" in src
        and "_native_put(dib, dibv5, png) and _native_has_image()" in src
    )
    record("BC4 写图后校验位图且无文本残留", ok_bc4)


def test_v53_license() -> None:
    """Stage BD：V53 离线授权（机器码 / 激活码 / 邀请码 / 闸门）。"""
    import json
    import tempfile
    from pathlib import Path

    import license_core as L
    import lic_ui

    print("\n--- Stage BD: V53 离线授权 ---")

    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        # 用固定机器码做确定性测试，避免依赖真机硬件
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(None)

        # BD1 机器码格式化
        mc = L.machine_code()
        ok_bd1 = mc == "0123-4567-89AB-CDEF"
        record("BD1 机器码格式化正确", ok_bd1, mc)

        # BD2 激活码绑定机器 + 正确兑换
        code = L.make_activation_code(mc)
        kind, data = L.parse_code(code)
        ok_bd2 = kind == "PERM" and data.get("machine") == "0123456789abcdef"
        record("BD2 激活码绑定本机机器", ok_bd2, code)

        ok, reason = L.activate(code)
        ok_bd3 = ok and reason == "ok" and L.is_pro() and L.license_status() == "permanent"
        record("BD3 兑换后授权生效", ok_bd3, f"{ok}/{reason}")

        # BD4 机器码不符被拒
        wrong = L.make_activation_code("ffffffffffffffff")
        ok_bd4 = L.activate(wrong)[1] == "machine_mismatch"
        record("BD4 异机激活码被拒", ok_bd4)

        # BD5 篡改 license.dat 后授权失效
        p = L.license_path()
        d = json.loads(p.read_text(encoding="utf-8"))
        d["type"] = "PERM2"
        p.write_text(json.dumps(d), encoding="utf-8")
        ok_bd5 = not L.is_pro()
        record("BD5 篡改授权文件后失效", ok_bd5)

        # BD6 邀请码：未过期可兑换，过期被拒
        inv_ok = L.make_invite_code("20991231235959")
        ok, reason = L.activate(inv_ok)
        ok_bd6a = ok and L.is_pro()
        inv_exp = L.make_invite_code("20261128235959")
        ok2, reason2 = L.activate(inv_exp)
        ok_bd6 = ok_bd6a and not ok2 and reason2 == "invite_expired"
        record("BD6 邀请码未过期可兑/过期拒绝", ok_bd6, f"{reason}/{reason2}")

        # BD7 导入篡改的 license.dat 应被拒（签名不符）
        bad_file = Path(td) / "bad_license.dat"
        bad_file.write_text(json.dumps({
            "v": 1, "type": "PERM", "machine": "0123456789abcdef",
            "time": "x", "source": "code", "sig": "0000",
        }), encoding="utf-8")
        ok_bd7 = L.import_license_file(str(bad_file))[1] == "invalid_code"
        record("BD7 篡改文件导入被拒", ok_bd7)

        # BD8 未授权时每日免费 n 次，用完弹窗拦截；已授权放行
        L.set_pro_override(False)
        import lic_gate
        lic_gate._dialog = None
        limit = L.DAILY_FREE_USES
        allowed = [lic_gate.require_pro() for _ in range(limit)]
        ok_bd8 = all(allowed) and lic_gate.require_pro() is False
        record("BD8 未授权每日免费 n 次后拦截", ok_bd8, f"n={limit}")
        L.set_pro_override(True)
        ok_bd8b = lic_gate.require_pro() is True
        record("BD8b 已授权闸门放行", ok_bd8b)
        lic_gate._dialog = None

        # BD9 升级窗口两态可构造
        dlg = lic_ui.UpgradeDialog()
        ok_bd9 = "升级" in dlg.windowTitle() and dlg._input is not None
        record("BD9 升级窗口可构造", ok_bd9)

        # BD10 授权入口已并入「关于」（V53.2）
        ui_src = Path(Path(__file__).with_name("snapui.py")).read_text(
            encoding="utf-8")
        ok_bd10 = ('"upgrade", "key", "授权与升级"' not in ui_src
                   and '"about", "smile", "关于"' in ui_src
                   and "版本信息 · 授权与升级 · 联系邮箱" in ui_src)
        record("BD10 授权入口并入关于行", ok_bd10)
    finally:
        L.set_pro_override(True)  # 还原，后续测试照常
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_v531_invite_and_daily_free() -> None:
    """Stage BE：V53.1 邀请码截止 2027 + 录屏进高级功能 + 每日免费次数。"""
    import json
    import tempfile
    from datetime import datetime, timedelta
    from pathlib import Path

    import i18n_data as D
    import lic_gate
    import lic_ui
    import license_core as L

    print("\n--- Stage BE: V53.1 邀请码 / 每日免费 / 录屏 ---")

    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(None)

        # BE1 默认截止时间（当前时间30天后，动态计算，不写死日期）
        from datetime import datetime as _dt, timedelta as _td
        _now_bj = _dt.utcnow() + _td(hours=8)
        _expect = (_now_bj.replace(hour=0, minute=0, second=0, microsecond=0)
                   + _td(days=30)).strftime("%Y%m%d%H%M%S")
        ok_be1 = L.INVITE_DEADLINE == _expect
        record("BE1 邀请码默认截止为当前时间30天后", ok_be1,
               f"{L.INVITE_DEADLINE} vs {_expect}")

        # BE2 默认邀请码可解析且未过期
        code = L.make_invite_code()
        kind, data = L.parse_code(code)
        ok_be2 = (kind == "INV"
                  and data.get("deadline") == L.INVITE_DEADLINE
                  and not L._deadline_passed(data["deadline"]))
        record("BE2 默认邀请码有效未过期", ok_be2, code)

        # BE3 每日免费次数：全局共享，用完拦截
        L.set_pro_override(False)
        lic_gate._dialog = None
        n = L.DAILY_FREE_USES
        seq = [lic_gate.require_pro() for _ in range(n + 1)]
        ok_be3 = all(seq[:n]) and seq[n] is False
        record("BE3 每日 n 次后拦截", ok_be3, f"n={n}")

        # BE4 跨日清零
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        p = L.usage_path()
        rec = {"date": yesterday, "count": n,
               "sig": L._sign("USAGE." + yesterday + "|" + str(n))}
        p.write_text(json.dumps(rec), encoding="utf-8")
        lic_gate._dialog = None
        ok_be4 = lic_gate.require_pro() is True
        record("BE4 跨日自动清零", ok_be4)

        # BE5 篡改 usage.json 视为无效，重新放行
        today = datetime.now().strftime("%Y-%m-%d")
        p.write_text(json.dumps({
            "date": today, "count": n, "sig": "0" * 16}), encoding="utf-8")
        lic_gate._dialog = None
        ok_be5 = lic_gate.require_pro() is True
        record("BE5 篡改计数文件不生效", ok_be5)

        # BE6 已授权不消耗次数
        p.unlink(missing_ok=True)
        L.set_pro_override(True)
        before = L.daily_free_left()
        ok_call = True
        for _ in range(n + 2):
            ok_call = lic_gate.require_pro() and ok_call
        after = L.daily_free_left()
        ok_be6 = ok_call and before == after == n
        record("BE6 已授权跳过计数", ok_be6, f"{before}->{after}")

        # BE7 录屏已接入闸门 + PRO_FEATURES 含录屏
        snap_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        start_record = snap_src.split(
            "    def start_record(self, mode=None)", 1)[1].split(
            "\n    def ", 1)[0]
        ok_be7 = ("require_pro(" in start_record
                  and "录屏" in lic_ui.PRO_FEATURES)
        record("BE7 录屏已列入高级功能闸门", ok_be7)

        # BE8 8 语言文案同步
        bad = [k for k, row in D._ROWS.items()
               if len(row) != 8 or not all(row)]
        helper = D._ROWS.get("授权说明", ())
        marks = ("录屏", "錄影", "recording", "録画", "녹화",
                 "enregistrement", "aufnahme", "grabación")
        ok_be8 = (not bad
                  and all(any(m in s.lower() for m in marks) for s in helper)
                  and all("{n}" in s for s in
                          D._ROWS.get("今日还可免费使用 {n} 次", ())))
        record("BE8 八语言文案含录屏与免费次数", ok_be8,
               f"异常词条={bad[:3]}")
    finally:
        L.set_pro_override(True)
        lic_gate._dialog = None
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def test_machine_code_stability() -> None:
    """Stage BH：机器码不随外接盘插拔漂移（V53.1 修复）。"""
    import hashlib
    import tempfile

    import license_core as L

    print("\n--- Stage BH: 机器码稳定性（插拔外接盘不漂移）---")

    old_ids = L._hardware_ids
    old_digests = L._MACHINE_DIGESTS
    old_digest = L._MACHINE_DIGEST
    L._MACHINE_DIGEST = None
    board = "/6NS3062/CN1296358Q00BB/"
    usb_serial = "201703310007F"
    ssd_serial = "S41NNW0K816378H"
    try:
        def fake(board_value: str, disks: list[str]) -> dict:
            return {
                "board": board_value,
                "uuid": "4C4C4544-0048-3410-8048-B6C04F4B4E31",
                "cpuid": "BFEBFBFF000906EA",
                "guid": "5f2e3a1c-1234-4abc-9def-0123456789ab",
                "disks": list(disks),
            }

        # 插着外接盘：旧版取 First 1 会拿到 USB 盘；拔掉后拿到内置 SSD
        with_usb = fake(board, [usb_serial, ssd_serial])
        without_usb = fake(board, [ssd_serial])

        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        m_usb = L.machine_digest()

        L._hardware_ids = lambda: without_usb
        L._MACHINE_DIGESTS = None
        m_ssd = L.machine_digest()

        ok_bh1 = m_usb == m_ssd and bool(m_usb)
        record("BH1 插拔外接盘后主机器码不变", ok_bh1, f"{m_usb} / {m_ssd}")

        # BH2 旧算法（主板 + 第一块盘）算出的两个码都必须在候选里
        def dg(s: str) -> str:
            return hashlib.sha256(s.encode()).hexdigest()[:16]

        old_usb = dg(f"B={board};D={usb_serial}")
        old_ssd = dg(f"B={board};D={ssd_serial}")
        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        cands = L.machine_digests()
        ok_bh2 = old_usb in cands and old_ssd in cands
        record("BH2 旧算法码仍在候选列表（老用户不失效）", ok_bh2,
               f"{len(cands)} 个候选")

        # BH3 主板序列号是 OEM 占位值时，主码仍稳定且非空
        L._hardware_ids = lambda: fake("To be filled by O.E.M.", [usb_serial, ssd_serial])
        L._MACHINE_DIGESTS = None
        m_bad_1 = L.machine_digest()
        L._hardware_ids = lambda: fake("To be filled by O.E.M.", [ssd_serial])
        L._MACHINE_DIGESTS = None
        m_bad_2 = L.machine_digest()
        ok_bh3 = m_bad_1 == m_bad_2 and bool(m_bad_1)
        record("BH3 主板序列号无效时主码仍稳定", ok_bh3, f"{m_bad_1} / {m_bad_2}")

        # BH4 machine_matches 接受任一候选、拒绝无关摘要
        L._hardware_ids = lambda: with_usb
        L._MACHINE_DIGESTS = None
        ok_bh4 = (L.machine_matches(old_ssd)
                  and not L.machine_matches("0123456789abcdef"))
        record("BH4 machine_matches 接受候选、拒绝无关码", ok_bh4, old_ssd)

        # BH5 已激活时展示码沿用 license.dat 里的绑定码
        old_home = os.environ.get("SNAPTOOL_HOME")
        td = tempfile.mkdtemp()
        os.environ["SNAPTOOL_HOME"] = td
        try:
            L._hardware_ids = lambda: with_usb
            L._MACHINE_DIGESTS = None
            L.save_license({
                "v": L.LICENSE_VERSION, "type": "PERM", "machine": old_ssd,
                "time": "2026-12-07 00:00:00", "source": "code",
            })
            shown = L.display_machine_code().replace("-", "").lower()
            ok_bh5 = shown == old_ssd
            record("BH5 已激活时展示码沿用绑定码", ok_bh5, shown)
        finally:
            if old_home is None:
                os.environ.pop("SNAPTOOL_HOME", None)
            else:
                os.environ["SNAPTOOL_HOME"] = old_home
    finally:
        L._hardware_ids = old_ids
        L._MACHINE_DIGESTS = old_digests
        L._MACHINE_DIGEST = old_digest


def test_invite_tool_date_picker() -> None:
    """Stage BG：签发工具邀请码第三步——日期选择器 + 高级手输。"""
    from datetime import datetime, timedelta

    import license_core as L
    from license_tool_gui import IssueTool, _fmt_deadline, _shift_months

    print("\n--- Stage BG: 签发工具邀请码日期选择 ---")
    tool = IssueTool()
    try:
        # BG1 选择器默认显示 INVITE_DEADLINE
        shown = tool._inv_date.dateTime().toString("yyyyMMddHHmmss")
        bg1 = shown == L.INVITE_DEADLINE
        record("BG1 选择器默认显示邀请码截止时间", bg1,
               f"{shown} / {L.INVITE_DEADLINE}")

        # BG2 快捷按钮 +30 天生效（允许 2 分钟误差）
        tool._set_invite_offset(days=30)
        got = tool._inv_date.dateTime().toString("yyyyMMddHHmmss")
        expect = (datetime.now() + timedelta(days=30)).strftime("%Y%m%d%H%M%S")
        diff = abs((datetime.strptime(got, "%Y%m%d%H%M%S")
                    - datetime.strptime(expect, "%Y%m%d%H%M%S")).total_seconds())
        bg2 = diff <= 120 and not tool._inv_manual.text()
        record("BG2 +30 天快捷按钮生效并清空手输", bg2,
               f"{got} vs {expect}, 差 {int(diff)}s")

        # BG3 高级手输优先；过期日期红字警告但仍可生成
        past = "20200101000000"
        tool._inv_manual.setText(past)
        deadline, err = tool._inv_deadline()
        tool._update_inv_hint()
        bg3a = (deadline == past and not err
                and tool._inv_msg.objectName() == "bad"
                and "已过期" in tool._inv_msg.text())
        tool._gen_invite()
        code = tool._inv_out.text()
        kind, data = L.parse_code(code)
        bg3 = (bg3a and kind == "INV" and data.get("deadline") == past
               and tool._inv_msg.objectName() == "bad")
        record("BG3 手输优先且过期红字警告仍可生成", bg3,
               f"提示={tool._inv_msg.text()}")

        # BG4 非法手输被拒，不生成邀请码
        tool._inv_manual.setText("20201301000000")
        tool._gen_invite()
        bg4 = not tool._inv_out.text() and tool._inv_msg.objectName() == "bad"
        record("BG4 非法手输被拒绝且不生成码", bg4, tool._inv_msg.text())
    finally:
        tool.hide()


def test_v532_about_license_tabs() -> None:
    """Stage BF：V53.2 关于窗口整合授权（状态条 + 双 Tab + 原地激活）。"""
    import os
    import tempfile
    from pathlib import Path

    from PySide6.QtWidgets import QTabWidget, QWidget

    import i18n_data as D
    import license_core as L
    import lic_ui
    from i18n import LANG
    from snapui import APP_VERSION, AboutDialog, shared_about_dialog

    print("\n--- Stage BF: V53.2 关于窗口整合授权 ---")
    old_home = os.environ.get("SNAPTOOL_HOME")
    td = tempfile.mkdtemp()
    os.environ["SNAPTOOL_HOME"] = td
    try:
        L._MACHINE_DIGEST = "0123456789abcdef"
        L.set_pro_override(False)

        dlg = AboutDialog(None, None)
        dlg.show()
        tabs = dlg.findChild(QTabWidget, "aboutTabs")

        # BF1 双 Tab 结构
        bf1 = (tabs is not None and tabs.count() == 2
               and tabs.tabText(0) == "软件信息"
               and tabs.tabText(1) == "授权与升级"
               and tabs.currentIndex() == 0)
        record("BF1 关于窗口含软件信息/授权与升级双 Tab", bf1,
               f"tabs={[tabs.tabText(i) for i in range(tabs.count())] if tabs else []}")

        # BF2 顶部状态条常显未激活 + 今日免费次数；按钮直达授权页
        st = dlg._status_text.text()
        bf2 = ("专业版未激活" in st and "今日还可免费使用 3 次" in st
               and dlg._status_btn.text() == "去升级"
               and dlg._status.isVisible())
        record("BF2 状态条常显未激活与免费次数", bf2, st)
        dlg._status_btn.click()
        bf2b = tabs.currentWidget() is dlg._license
        record("BF2b 去升级一键切到授权 Tab", bf2b)

        # BF3 授权页 9 项功能 + 三步流程
        panel = dlg._license
        bf3 = (len(lic_ui.PRO_FEATURES) == 9
               and len(panel._feat_labels) == 9
               and all("🔒" in x.text() for x in panel._feat_labels)
               and not panel._free_steps.isHidden()
               and panel._pro_step.isHidden()
               and panel._input is not None)
        record("BF3 授权页含 9 项功能与三步激活", bf3,
               f"功能数={len(panel._feat_labels)}")

        # BF4 激活后原地更新：状态条变绿、功能打勾、输入框换绑定机器码
        L.set_pro_override(True)
        dlg.refresh_license_state()
        pro_st = dlg._status_text.text()
        bf4 = ("已解锁专业版" in pro_st and "9 项高级功能全部可用" in pro_st
               and dlg._status_btn.text() == "授权详情"
               and all("✓" in x.text() for x in panel._feat_labels)
               and panel._free_steps.isHidden()
               and not panel._pro_step.isHidden()
               and "绑定机器码：0123-4567-89AB-CDEF" in panel._bound.text())
        record("BF4 激活后状态条与授权页原地更新", bf4, pro_st)
        dlg.hide()

        # BF5 面板激活成功发信号，外层状态条立即跟着变
        L.set_pro_override(False)
        dlg.refresh_license_state()
        fired = []
        panel.license_changed.connect(lambda: fired.append(1))
        L.set_pro_override(True)  # 模拟 activate() 已在 _finish 之外写入授权
        panel._finish(True, "ok")
        bf5 = bool(fired) and "已解锁专业版" in dlg._status_text.text()
        record("BF5 面板激活成功即刷新外层状态条", bf5,
               f"signal={len(fired)}")

        # BF6 入口统一：托盘/面板的授权入口复用同一个关于窗，不再弹独立升级窗
        import snap as snapmod
        holder = snapmod.App.__new__(snapmod.App)
        holder.main_window = QWidget()
        holder._about_box = None
        snapmod.App.show_upgrade(holder)
        box = holder._about_box
        bf6 = (isinstance(box, AboutDialog)
               and box is shared_about_dialog()
               and tabs_current(box) == 1
               and getattr(holder, "_upgrade_box", None) is None)
        record("BF6 授权入口统一走关于窗授权 Tab", bf6,
               f"同一实例={box is shared_about_dialog()}")
        snapmod.App.show_about(holder)
        bf6b = tabs_current(holder._about_box) == 0
        record("BF6b 关于入口仍默认落在软件信息 Tab", bf6b)
        holder._about_box.hide()

        # BF7 闸门超限后打开的是关于窗，不是旧独立弹窗
        gate_src = Path(Path(__file__).with_name("lic_gate.py")).read_text(
            encoding="utf-8")
        snap_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        show_upgrade_src = snap_src.split(
            "    def show_upgrade(self)", 1)[1].split("\n    def ", 1)[0]
        bf7 = ("shared_about_dialog" in gate_src
               and "show_license()" in gate_src
               and "UpgradeDialog" not in show_upgrade_src)
        record("BF7 闸门与授权入口不再弹独立升级窗", bf7)

        # BF8 新文案 8 语言齐全
        new_keys = (
            "软件信息", "去升级", "授权详情",
            "专业版包含 9 项高级功能", "专业版功能 · 已全部解锁",
            "已解锁专业版 · 永久授权 · 无需联网 · 9 项高级功能全部可用",
            "旋转 / 镜像", "透明色与填充透明度", "画布视图放缩",
            "绑定机器码：{code}",
            "基础功能一直免费 · 永久授权 · 一机一码 · 本机重装不限次数",
        )
        bad = [k for k in new_keys
               if len(D._ROWS.get(k, ())) != 8
               or not all(D._ROWS[k])]
        bf8 = not bad
        record("BF8 新增界面文案 8 语言齐全", bf8, f"缺失={bad}")

        # BF9 英文切换后 Tab / 状态条跟着变
        LANG.set_preference("en", persist=False)
        en_tabs = [box._tabs.tabText(i) for i in range(box._tabs.count())]
        L.set_pro_override(True)
        dlg.retranslate_ui()
        bf9 = ("Software Info" in en_tabs
               and "License details" in dlg._status_btn.text())
        record("BF9 切换英文后 Tab 与状态条同步刷新", bf9,
               f"tabs={en_tabs} btn={dlg._status_btn.text()}")
        LANG.set_preference("zh_CN", persist=False)

        # BF10 主面板 / 托盘都不再单列授权入口，只留「关于」
        ui_src = Path(Path(__file__).with_name("snapui.py")).read_text(
            encoding="utf-8")
        app_src = Path(Path(__file__).with_name("snap.py")).read_text(
            encoding="utf-8")
        sub = D._ROWS.get("版本信息 · 授权与升级 · 联系邮箱", ())
        bf10 = ('"upgrade", "key", "授权与升级"' not in ui_src
                and 'act_upgrade' not in app_src
                and '"_tray_actions["upgrade"]"' not in app_src
                and len(sub) == 8 and all(sub))
        record("BF10 面板与托盘仅保留关于入口", bf10,
               f"副标题语种={len(sub)}")

        # BF11 文本复制走 put_text（Win32 CF_UNICODETEXT 优先 + 校验回退）
        from clipboard_image import put_text as _put_text
        lic_src = Path(Path(__file__).with_name("lic_ui.py")).read_text(
            encoding="utf-8")
        tool_src = Path(Path(__file__).with_name("license_tool_gui.py")).read_text(
            encoding="utf-8")
        from PySide6.QtWidgets import QApplication
        mark = "SNAPTOOL-CLIP-BF11"
        ok_put = _put_text(mark)
        back = QApplication.clipboard().text()
        bf11 = ("def put_text" in Path(
                    Path(__file__).with_name("clipboard_image.py")).read_text(
                    encoding="utf-8")
                and "clipboard_image import put_text" in lic_src
                and "put_text(code)" in lic_src
                and "clipboard_image import put_text" in tool_src
                and ok_put and back == mark)
        record("BF11 文本复制统一走 put_text 且可回读", bf11,
               f"写入={ok_put} 回读一致={back == mark}")

        # BF12 v53.3 窗口录屏：set_record_mode(mode="window") 须进入 picking 态
        editor_src = Path(Path(__file__).with_name("snapeditor.py")).read_text(
            encoding="utf-8")
        snap_src2 = app_src
        from snapeditor import Overlay
        ov = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov.resize(200, 120)
        ov.set_record_mode(True, lambda p: QRect(10, 10, 80, 60), mode="window")
        ok_win = (ov.record_mode and ov.capture_mode == "window"
                  and ov._mode == "picking" and ov._window_picker is not None)
        # 模拟单击拾取路径的判定分支：record_mode 下点击悬停窗口直接发信号
        got: list[QRect] = []
        ov.record_selected.connect(lambda r: got.append(QRect(r)))
        ov._hover_rect = QRect(10, 10, 80, 60)
        # 直接复用 keyPressEvent 的回车路径验证拾取→录制信号
        from PySide6.QtGui import QKeyEvent
        from PySide6.QtCore import QEvent
        ev = QKeyEvent(QEvent.KeyPress, Qt.Key_Return, Qt.KeyboardModifier.NoModifier)
        ov.keyPressEvent(ev)
        ok_win = ok_win and len(got) == 1 and got[0] == QRect(10, 10, 80, 60)
        # 框选录屏仍保持拖动态
        ov2 = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov2.resize(200, 120)
        ov2.set_record_mode(True, lambda p: QRect(10, 10, 80, 60), mode="rect")
        ok_rect = (ov2.record_mode and ov2.capture_mode == "rect"
                   and ov2._mode == "idle")
        # 无 picker 的 window 录屏退回框选（兼容路径）
        ov3 = Overlay(QImage(200, 120, QImage.Format_RGB32), 1.0)
        ov3.resize(200, 120)
        ov3.set_record_mode(True, None, mode="window")
        ok_fb = (ov3.record_mode and ov3.capture_mode == "rect"
                 and ov3._mode == "idle")
        # snap.py 把录屏方式传进遮罩
        ok_pass = ("mode=mode" in snap_src2
                   and "set_record_mode(" in editor_src
                   and 'mode: str = "rect"' in editor_src)
        bf12 = ok_win and ok_rect and ok_fb and ok_pass
        record("BF12 窗口录屏进入拾取态且框选不受影响", bf12,
               f"窗口={ok_win} 框选={ok_rect} 退回={ok_fb} 传参={ok_pass}")

        # BF13 v53.4 导入 license.dat 改走 COM 原生选文件，Qt 只做非原生兜底
        fp_src = Path(Path(__file__).with_name("folder_picker.py")).read_text(
            encoding="utf-8")
        lic_src2 = Path(Path(__file__).with_name("lic_ui.py")).read_text(
            encoding="utf-8")
        import folder_picker as _fp
        ok_fp_file = (callable(getattr(_fp, "pick_file", None))
                      and "def pick_file" in fp_src
                      and "FOS_FILEMUSTEXIST" in fp_src
                      and "COMDLG_FILTERSPEC" in fp_src)
        # 导入按钮走 pick_file，Qt 兜底为实例对话框且显式禁用原生
        ok_lic = ("pick_file(" in lic_src2
                  and "DontUseNativeDialog" in lic_src2
                  and "QFileDialog(self" in lic_src2)
        ok_no_native = ("dlg.setOption(QFileDialog.DontUseNativeDialog, True)"
                        in lic_src2)
        ok_avail = _fp.available()
        bf13 = ok_fp_file and ok_lic and ok_no_native and ok_avail
        record("BF13 导入授权走 COM 选文件（Qt 仅非原生兜底）", bf13,
               f"pick_file={ok_fp_file} 接入={ok_lic} 禁用原生={ok_no_native} "
               f"COM可用={ok_avail}")

        # BF14 v53.5 「导入 license.dat 挂起」：主线程套间 + 取消语义 + 不冻界面
        # (1) MTA 兜底：工作线程用 OleInitialize，且 owner 必须传 0
        ok_worker = ("_ole32.OleInitialize(None)" in fp_src
                     and "_pick_blocking(title, initial, 0, folder, filters," in fp_src
                     and "_bring_to_front" in fp_src
                     and "SetForegroundWindow" in fp_src)
        # (2) 取消与失败分开：只有 ERROR_CANCELLED 返回 None，其它抛异常
        ok_cancel = ("HRESULT_CANCELLED" in fp_src
                     and "return None" in fp_src
                     and "raise FolderPickerUnavailable" in fp_src
                     and "文件对话框打开失败" in fp_src)
        # (3) MTA 兜底路径不再 busy-wait：改用 QEventLoop 抽事件
        ok_pump = ("QEventLoop" in fp_src
                   and "ExcludeUserInputEvents" in fp_src
                   and fp_src.count("while not done.wait(0.05)") == 1)
        # (4) 取消后不再弹第二个框：行为验证（patch 掉原生选择 → 空串）
        from lic_ui import LicensePanel
        panel = LicensePanel()
        panel.show()
        called = {"qt": 0}
        orig_pick = _fp.pick_file
        orig_qt = panel._pick_license_file_qt

        def _fake_pick(*_a, **_k):
            return None                     # 用户在原生框里点了取消

        def _boom():
            called["qt"] += 1
            return "SHOULD-NOT-BE-USED"

        _fp.pick_file = _fake_pick
        panel._pick_license_file_qt = _boom
        try:
            panel._import_file()
            ok_no_second = (called["qt"] == 0
                            and panel._result.text() == ""
                            and panel._import_b.isEnabled())
        finally:
            _fp.pick_file = orig_pick
            panel._pick_license_file_qt = orig_qt
            panel.deleteLater()
        # (5) 防重入：_picking 置位时再点直接返回
        ok_guard = ("self._picking = False" in lic_src2
                    and "if self._picking:" in lic_src2)
        bf14 = (ok_worker and ok_cancel and ok_pump
                and ok_no_second and ok_guard)
        record("BF14 选文件不再挂起（取消不重弹 · 等待不冻界面）", bf14,
               f"工作线程={ok_worker} 取消语义={ok_cancel} 抽事件={ok_pump} "
               f"不二次弹框={ok_no_second} 防重入={ok_guard}")
    finally:
        L.set_pro_override(True)
        if old_home is None:
            os.environ.pop("SNAPTOOL_HOME", None)
        else:
            os.environ["SNAPTOOL_HOME"] = old_home


def tabs_current(dialog) -> int:
    """取关于窗口当前 Tab 序号。"""
    from PySide6.QtWidgets import QTabWidget

    tabs = dialog.findChild(QTabWidget, "aboutTabs")
    return tabs.currentIndex() if tabs is not None else -1


def test_v54_shape_clip_matting() -> None:
    """Stage V54  多边形绘制 / 形状裁剪 / 本机智能抠图 / 授权闸门。"""
    import numpy as np
    from pathlib import Path
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect
    from PySide6.QtGui import QImage, QMouseEvent, QPainter
    from PySide6.QtWidgets import QPushButton
    from license_core import set_pro_override
    from lic_ui import PRO_FEATURES
    import snap_editor as SE
    from snap_editor import Canvas
    from snapeditor import (
        PRO_TOOLS, TOOLS, Shape, StylePanel, Toolbar, draw_shape, polygon_path,
    )
    from snapui import APP_VERSION
    from i18n_data import _ROWS
    import matting

    app = QApplication.instance() or QApplication([])
    set_pro_override(True)

    def alpha_at(img: QImage, x: int, y: int) -> int:
        arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(
            img.height(), img.bytesPerLine())
        return int(arr[y, x * 4 + 3])

    # V1 Shape 新增字段有默认值（老构造点兼容）
    s0 = Shape(kind="polygon")
    record("V1 多边形字段带默认值，兼容旧构造",
           s0.closed is True and s0.smooth_flags == [] and s0.curved_edges == {})

    # V2 工具落点：多边形紧跟椭圆，裁剪 / 抠图 / 修复画笔为高级工具
    v2 = ("polygon" in [k for k, _ in TOOLS]
          and [k for k, _ in PRO_TOOLS] == ["clip", "matte", "heal"])
    record("V2 多边形与三个高级工具已注册", v2,
           f"tools={[k for k,_ in TOOLS]} pro={[k for k,_ in PRO_TOOLS]}")

    # V3 绘制不抛异常；curved_edges 写入后路径含曲线段
    img = QImage(200, 200, QImage.Format_ARGB32)
    img.fill(0xffffffff)
    poly = Shape(kind="polygon", points=[
        QPoint(10, 10), QPoint(180, 20), QPoint(160, 170), QPoint(30, 160)])
    poly.curved_edges[0] = (QPointF(60, 0), QPointF(130, 5))
    try:
        p = QPainter(img)
        draw_shape(p, poly, img, 1.0)
        p.end()
        draw_ok = True
    except Exception as exc:  # noqa: BLE001
        draw_ok = False
        print("  多边形绘制异常:", exc)
    path = polygon_path(poly)
    has_curve = any("CurveTo" in str(path.elementAt(i).type)
                    for i in range(path.elementCount()))
    record("V3 多边形绘制成功且曲线段生效", draw_ok and has_curve,
           f"draw={draw_ok} curve={has_curve}")

    # V4 锚点拖动改坐标（真实鼠标事件）
    c = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
    c._set_tool("polygon")
    for pt in ((10, 10), (180, 20), (160, 170), (30, 160)):
        c._poly_click(QPoint(*pt))
    record("V4a 逐点绘制生成闭合多边形",
           c._draft is not None and len(c._draft.points) == 4)
    c._commit_polygon()
    c._set_tool("select")          # 退出粘滞绘制态，才能测锚点拖动
    s = c.shapes[0]
    before = QPoint(s.points[0])
    sp = c._to_screen(before)
    c.mousePressEvent(QMouseEvent(QEvent.MouseButtonPress, QPointF(sp),
                                  Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    mode_ok = c._mode == "poly_vertex"
    c.mouseMoveEvent(QMouseEvent(QEvent.MouseMove,
                                 QPointF(sp.x() + 24, sp.y() + 12),
                                 Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    c.mouseReleaseEvent(QMouseEvent(QEvent.MouseButtonRelease,
                                    QPointF(sp.x() + 24, sp.y() + 12),
                                    Qt.LeftButton, Qt.LeftButton, Qt.NoModifier))
    record("V4 拖动锚点改顶点坐标",
           mode_ok and s.points[0] != before,
           f"before={before} after={s.points[0]}")

    # V5 平滑 / 尖角切换
    c._selected = s
    c._poly_active_vertex = 0
    c.set_poly_smooth(0, True)
    smooth_ok = bool(s.smooth_flags[0]) and 0 in s.curved_edges
    c.set_poly_smooth(0, False)
    record("V5 平滑 / 尖角切换生效",
           smooth_ok and not s.smooth_flags[0] and 0 not in s.curved_edges)

    # V6 三种封闭区域裁剪 + 保留内部 / 外部相反 + 撤销恢复
    clip_results: list[tuple[str, bool, int, int, int, int]] = []
    for kind in ("rect", "ellipse", "polygon"):
        cc = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
        cc.base.fill(0xffffffff)
        shape = Shape(kind=kind, rect=QRect(40, 40, 120, 120))
        if kind == "polygon":
            shape.rect = None
            shape.points = [QPoint(40, 40), QPoint(160, 40),
                            QPoint(160, 160), QPoint(40, 160)]
        cc.shapes = [shape]
        cc._selected = shape
        ok_in = cc.apply_clip()
        a_in, a_out = alpha_at(cc.base, 100, 100), alpha_at(cc.base, 10, 10)
        cc.undo_clip()
        a_restore = alpha_at(cc.base, 10, 10)
        cc._selected = shape
        cc._clip_keep = False
        ok_out = cc.apply_clip()
        a_out_keep = alpha_at(cc.base, 10, 10)
        clip_results.append((kind, ok_in and ok_out, a_in, a_out,
                             a_restore, a_out_keep))
    v6 = all(ok and ai > 200 and ao < 10 and ar > 200 and ak > 200
             for _k, ok, ai, ao, ar, ak in clip_results)
    record("V6 矩形/椭圆/多边形裁剪：内外部相反且可撤销", v6,
           f"{clip_results}")

    # V7 本机抠图：背景透明、主体不透明
    src = QImage(200, 200, QImage.Format_ARGB32)
    src.fill(0xffe8e8e8)
    arr = np.frombuffer(src.bits(), dtype=np.uint8).reshape(200, 200, 4)
    arr[50:150, 50:150, :3] = (40, 200, 60)
    matted = matting.auto_matting(src)
    v7 = alpha_at(matted, 10, 10) < 20 and alpha_at(matted, 100, 100) > 200
    record("V7 GrabCut 本机抠图分出主体与透明背景", v7,
           f"bg={alpha_at(matted,10,10)} fg={alpha_at(matted,100,100)}")

    # V8 笔刷修正 + 无网络调用
    brushed = matting.brush_alpha(matted, 10, 10, 8, 255)
    matting_src = Path("matting.py").read_text(encoding="utf-8")
    v8 = (alpha_at(brushed, 10, 10) == 255
          and not any(w in matting_src for w in
                      ("urllib", "requests", "socket", "urlopen", "http.client")))
    record("V8 保留笔刷改 alpha 且抠图无网络调用", v8)

    # V9 授权闸门：未放行时入口不执行（mock 计数，不弹窗）
    gc = Canvas(QImage(100, 100, QImage.Format_ARGB32), [])
    gc.base.fill(0xffffffff)
    gshape = Shape(kind="rect", rect=QRect(20, 20, 60, 60))
    gc.shapes = [gshape]
    gc._selected = gshape
    orig_gate = SE.require_pro
    calls: list[int] = []
    SE.require_pro = lambda parent=None: (calls.append(1) or False)
    try:
        denied_clip = gc.apply_clip()
        denied_matte = gc.apply_matte()
    finally:
        SE.require_pro = orig_gate
    v9 = (not denied_clip and not denied_matte and len(calls) >= 2
          and not gc._op_stack and alpha_at(gc.base, 50, 50) == 255)
    record("V9 裁剪/抠图经 require_pro 闸门，拒绝时不改图", v9,
           f"gate调用={len(calls)}")

    # V10 Dock 顺序 + 高级按钮金色角标
    tb = Toolbar()
    tb.set_phase("dock")
    vis = [b for b in tb._visible if isinstance(b, QPushButton)]
    order = [k for k in ("polygon", "clip", "matte", "arrow")
             if tb._buttons[k] in vis]
    v10 = (order == ["polygon", "clip", "matte", "arrow"]
           and tb._buttons["clip"].property("kind") == "pro"
           and tb._buttons["matte"].property("kind") == "pro")
    record("V10 Dock 顺序与 PRO 图标正确", v10, f"order={order}")

    # V11 面板按工具显隐
    sp = StylePanel()
    sp.set_state(None, {}, tool="clip")
    clip_shown = (all(not w.isHidden() for w in sp._clip_only)
                  and all(w.isHidden() for w in sp._matte_only))
    sp.set_state(None, {}, tool="matte")
    matte_shown = (all(not w.isHidden() for w in sp._matte_only)
                   and all(w.isHidden() for w in sp._clip_only))
    record("V11 裁剪/抠图面板按工具切换", clip_shown and matte_shown,
           f"clip={clip_shown} matte={matte_shown}")

    # V12 8 语言新词条 + 9 项功能清单
    new_keys = (
        "多边形", "形状裁剪", "智能抠图", "节点类型（选中点 A）",
        "平滑", "尖角", "所有边转曲线", "还原为直线",
        "裁剪依据", "裁剪方式", "保留内部（剪掉外部）",
        "保留外部（剪掉内部）", "边缘羽化", "应用裁剪", "撤销裁剪",
        "一键自动抠图", "保留", "擦除", "笔刷大小", "边缘优化",
        "第一步 · 识别主体", "加入主体", "从主体剔除", "重新识别", "执行抠图",
        "已用本机 AI 识别主体并高亮边缘（离线）。用笔刷在图上标记：绿色补充进主体，红色从主体剔除，边画边更新。",
        "细化边缘", "去白边", "边缘平滑", "完成抠图",
        "抠图在本机完成，不联网、不上传图片。",
        "专业版包含 9 项高级功能",
        "已解锁专业版 · 永久授权 · 无需联网 · 9 项高级功能全部可用",
    )
    bad = [k for k in new_keys
           if len(_ROWS.get(k, ())) != 8 or not all(_ROWS[k])]
    v12 = not bad and len(PRO_FEATURES) == 9
    record("V12 新词条 8 语言齐全且功能清单为 9 项", v12,
           f"缺失={bad} 功能数={len(PRO_FEATURES)}")

    # V13 版本号
    record("V13 版本号为 VA56.0-AI", APP_VERSION == "VA56.0-AI", APP_VERSION)

    # V14 JPG 透明区填白（PNG 保留真透明）
    import tempfile
    from snap import save_qimage
    tmpdir = Path(tempfile.mkdtemp(prefix="snaptool-v54-"))
    jpg, png = tmpdir / "t.jpg", tmpdir / "t.png"
    try:
        save_qimage(matted, jpg)
        save_qimage(matted, png)
        r = QImage(str(jpg))
        q = QImage(str(png))
        v14 = (r.pixelColor(10, 10).red() > 240
               and alpha_at(q, 10, 10) < 20)
    finally:
        for f in (jpg, png):
            try:
                f.unlink()
            except OSError:
                pass
        try:
            tmpdir.rmdir()
        except OSError:
            pass
    record("V14 导出 JPG 填白、PNG 保留透明", v14)

    # V15 真实界面路径：画区域 → 点裁剪工具 → 点「应用裁剪」必须一次生效。
    # 回归点：旧实现切工具时清空 _selected，首次点击静默无效；从面板引导
    # 画完区域后工具仍停在矩形态，「应用裁剪」按钮消失。
    def _drag_clip_area(cv, p1, p2):
        q1 = cv._to_screen(p1)
        q2 = cv._to_screen(p2)

        def me(kind, q):
            return QMouseEvent(kind, QPointF(q.x(), q.y()), Qt.LeftButton,
                               Qt.LeftButton, Qt.NoModifier)

        cv.mousePressEvent(me(QEvent.MouseButtonPress, q1))
        cv.mouseMoveEvent(me(QEvent.MouseMove, q2))
        cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, q2))

    def _clip_canvas():
        cv = Canvas(QImage(200, 200, QImage.Format_RGB32), [])
        cv.base.fill(0xffffffff)
        cv.resize(800, 600)
        cv.show()
        app.processEvents()
        return cv

    flows: list[tuple[str, bool]] = []

    # A：先画矩形，再点 Dock 裁剪图标
    ca = _clip_canvas()
    ca.toolbar._on_tool("rect")
    _drag_clip_area(ca, QPoint(40, 40), QPoint(160, 160))
    kept = ca._selected is not None and ca._selected.kind == "rect"
    ca.toolbar._on_tool("clip")
    kept = kept and ca._selected is not None and ca._selected.kind == "rect"
    ca.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("先画后选", kept and alpha_at(ca.base, 100, 100) > 200
                  and alpha_at(ca.base, 10, 10) < 10 and not ca.shapes))

    # B：点裁剪工具 → 面板「矩形」引导 → 画完按钮须仍在
    cb = _clip_canvas()
    cb.toolbar._on_tool("clip")
    cb._apply_style({"clip_tool": "rect"})
    _drag_clip_area(cb, QPoint(40, 40), QPoint(160, 160))
    btn_b = cb._tool == "clip" and cb.style_panel._clip_apply_btn.isVisible()
    cb.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("引导矩形", btn_b and alpha_at(cb.base, 100, 100) > 200
                  and alpha_at(cb.base, 10, 10) < 10 and not cb.shapes))

    # C：面板「多边形」引导 → 逐点闭合 → 应用
    cc = _clip_canvas()
    cc.toolbar._on_tool("clip")
    cc._apply_style({"clip_tool": "polygon"})
    for pt in ((40, 40), (160, 40), (160, 160), (40, 160)):
        cc._poly_click(QPoint(*pt))
    cc._commit_polygon()
    btn_c = cc._tool == "clip" and cc.style_panel._clip_apply_btn.isVisible()
    cc.style_panel._clip_apply_btn.click()
    app.processEvents()
    flows.append(("引导多边形", btn_c and alpha_at(cc.base, 100, 100) > 200
                  and alpha_at(cc.base, 10, 10) < 10 and not cc.shapes))

    # D：撤销后底图与辅助形状一起恢复
    cb.undo_clip()
    app.processEvents()
    undo_ok = alpha_at(cb.base, 10, 10) > 200 and len(cb.shapes) == 1
    record("V15 真实界面一次点击裁剪生效、辅助形状不残留且可撤销",
           all(ok for _name, ok in flows) and undo_ok,
           f"{flows} 撤销={undo_ok}")

    # V16 VA54.1 选择主体式抠图：进入工具自动识别 + 边缘高亮 + 笔刷加选/减选
    def _mdrag(cv2, p1, p2):
        q1 = cv2._to_screen(p1)
        q2 = cv2._to_screen(p2)

        def me(kind, q):
            return QMouseEvent(kind, QPointF(q.x(), q.y()), Qt.LeftButton,
                               Qt.LeftButton, Qt.NoModifier)

        cv2.mousePressEvent(me(QEvent.MouseButtonPress, q1))
        cv2.mouseMoveEvent(me(QEvent.MouseMove, q2))
        cv2.mouseReleaseEvent(QMouseEvent(
            QEvent.MouseButtonRelease, QPointF(q2.x(), q2.y()),
            Qt.LeftButton, Qt.NoButton, Qt.NoModifier))

    def subject_canvas(sz=300):
        c = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
        c.base.fill(0xff303030)                      # 深灰背景
        arr = np.frombuffer(c.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        a = sz // 3
        arr[a:2 * a, a:2 * a, :3] = (245, 245, 245)  # 中央浅色方块主体
        c.resize(600, 600)
        c.show()
        app.processEvents()
        return c

    mc = subject_canvas()
    mc._set_tool("matte")               # 进入工具立即自动识别主体
    prev = mc._matte_preview
    det_ok = (prev is not None and mc._matte_overlay is not None
              and prev[150, 150] == 255 and prev[10, 10] == 0)
    # 绿色笔刷把背景角加入主体选区（松手自动重算）
    mc._matte_brush = "keep"
    _mdrag(mc, QPoint(20, 20), QPoint(28, 28))
    add_ok = mc._matte_add is not None and mc._matte_add[24, 24] == 255
    add_upd = mc._matte_preview is not None and mc._matte_preview[24, 24] == 255
    # 红色笔刷把主体中心从选区剔除（松手自动重算）
    mc._matte_brush = "erase"
    _mdrag(mc, QPoint(145, 145), QPoint(155, 155))
    rm_paint = mc._matte_rm is not None and mc._matte_rm[150, 150] == 255
    rm_upd = mc._matte_preview is not None and mc._matte_preview[150, 150] == 0
    record("V16 选择主体式抠图：自动识别+边缘高亮+笔刷加选减选自动更新",
           det_ok and add_ok and add_upd and rm_paint and rm_upd,
           f"识别={det_ok} 加选={add_ok} 加选重算={add_upd} "
           f"减选={rm_paint} 减选重算={rm_upd}")

    # V17 执行抠图：确认后才写 alpha，撤销可恢复，二阶段笔刷修正可用
    m2 = subject_canvas(200)
    m2._set_tool("matte")
    ok_run = m2.apply_matte()
    in_a = alpha_at(m2.base, 100, 100) > 200      # 主体保留
    out_a = alpha_at(m2.base, 15, 15) < 20        # 背景透明
    stage_ok = m2._matte_active and m2._matte_source is not None
    m2.undo()
    back = alpha_at(m2.base, 100, 100) == 255     # 撤销恢复原图
    m2._matte_brush = "erase"
    m2._matte_paint(QPoint(100, 100))             # 二阶段擦除笔刷
    erased = alpha_at(m2.base, 100, 100) < 20
    record("V17 确认抠图写alpha可撤销且二阶段笔刷修正",
           ok_run and in_a and out_a and stage_ok and back and erased,
           f"执行={ok_run} 内={in_a} 外={out_a} 阶段={stage_ok} "
           f"撤销={back} 擦除={erased}")

    # V18 完成抠图 / 切换工具时清空选区状态
    m3 = subject_canvas(150)
    m3._set_tool("matte")
    has = m3._matte_preview is not None
    m3._set_tool("select")
    cleared = m3._matte_preview is None and m3._matte_source is None
    m3._set_tool("matte")
    m3._matte_active = True             # 已确认抠图，处于二阶段
    fin = m3.finish_matte()
    fin_ok = (fin and not m3._matte_active
              and m3._matte_preview is None and m3._matte_source is None)
    record("V18 完成抠图/切换工具清空选区状态", has and cleared and fin_ok,
           f"识别={has} 切工具={cleared} 完成={fin_ok}")

    # V19 内置 u2netp 本机 AI 分割：模型可用且主体/背景判定正确
    import ai_matting
    ai_ok = ai_matting.available()
    ai_res = ai_matting.segment(mc.base) if ai_ok else None
    v19 = (ai_res is not None
           and ai_res[0].shape == (300, 300)
           and ai_res[1][150, 150] == 255 and ai_res[1][8, 8] == 0)
    record("V19 内置 u2netp AI 分割主体正确（离线）", v19,
           f"模型={ai_ok} path={ai_matting.model_path() if ai_ok else None}")

    # V20 AI 引擎下笔刷即时改选区（加选 / 减选都不需要重算）
    m4 = subject_canvas()
    m4._set_tool("matte")
    eng_ok = (m4._matte_engine == "ai" and m4._matte_soft is not None
              and m4._matte_preview[150, 150] == 255)
    m4._matte_brush = "keep"
    _mdrag(m4, QPoint(15, 15), QPoint(22, 22))
    add_now = (m4._matte_preview[18, 18] == 255
               and m4._matte_soft[18, 18] == 255)
    m4._matte_brush = "erase"
    _mdrag(m4, QPoint(148, 148), QPoint(152, 152))
    rm_now = (m4._matte_preview[150, 150] == 0
              and m4._matte_soft[150, 150] == 0)
    record("V20 AI 引擎笔刷即时改选区（加选/减选）",
           eng_ok and add_now and rm_now,
           f"引擎={m4._matte_engine} 加选={add_now} 减选={rm_now}")



def test_w_delete_boolean() -> None:
    """Stage W：删除选中标注 + 封闭图形布尔运算（并 / 差 / 交 / 异或）。"""
    import numpy as np
    from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QRectF, Qt
    from PySide6.QtGui import QColor, QImage, QKeyEvent, QMouseEvent
    from snapeditor import Shape, StylePanel, shape_outline_path
    from snap_editor import Canvas
    from i18n_data import _ROWS
    from i18n import t

    app = QApplication.instance() or QApplication([])

    def mk_canvas():
        cv = Canvas(QImage(300, 300, QImage.Format_ARGB32), [])
        cv.base.fill(0xffffffff)
        cv.resize(700, 600)
        cv.show()
        app.processEvents()
        return cv

    def rects(cv):
        a = Shape(kind="rect", rect=QRect(50, 50, 120, 120))
        b = Shape(kind="rect", rect=QRect(120, 120, 120, 120))
        cv.shapes = [a, b]
        return a, b

    # W1 path 字段与轮廓构造
    a1, b1 = rects(mk_canvas())
    path_a = shape_outline_path(a1)
    holder = Shape(kind="polygon", path=path_a)
    w1 = (Shape(kind="rect").path is None and not path_a.isEmpty()
          and not shape_outline_path(holder).isEmpty())
    record("W1 Shape.path 默认空且布尔轮廓可构造", w1)

    # W2 删除选中标注 + 撤销原位恢复
    cv = mk_canvas()
    a, b = rects(cv)
    cv._selected = a
    ok_del = cv.delete_selected()
    w2 = (ok_del and len(cv.shapes) == 1
          and cv.shapes[0].rect == QRect(120, 120, 120, 120)
          and cv._op_stack == ["delete"])
    cv.undo()
    w2 = w2 and len(cv.shapes) == 2 and (
        cv.shapes[0].rect == QRect(50, 50, 120, 120)
        and cv.shapes[1].rect == QRect(120, 120, 120, 120))
    record("W2 删除选中标注且撤销原位恢复", w2)

    # W3 Delete / Backspace 快捷键
    cv = mk_canvas()
    a, b = rects(cv)
    cv._selected = b
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Delete, Qt.NoModifier))
    d1 = len(cv.shapes) == 1
    cv._selected = cv.shapes[0]
    cv.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
    record("W3 Delete / Backspace 删除标注", d1 and not cv.shapes)

    # W4 Dock 布尔按钮组：置灰 / 点亮 / 向上弹出 / 执行 / 收起
    sp = StylePanel()
    sp.set_state(a, {}, tool="select", multi=[])
    del_vis = not sp._delete_btn.isHidden()
    panel_clean = not any(hasattr(sp, x) for x in (
        "_bool_section", "_bool_row", "_bool_toggle_btn", "_bool_btns"))
    tb = Canvas(QImage(300, 300, QImage.Format_ARGB32), [])
    tb.base.fill(0xffffffff)
    tb.resize(900, 640)
    tb.show()
    tb.toolbar.set_phase("dock")
    app.processEvents()
    dis = (not tb.toolbar._bool_btn.isEnabled()
           and "Ctrl" in tb.toolbar._bool_btn.toolTip())
    ta, tb2 = rects(tb)
    tb._multi = [ta, tb2]
    tb._refresh_style_panel()
    en = tb.toolbar._bool_btn.isEnabled()
    tb.toolbar._bool_btn.click()
    app.processEvents()
    fly = tb.toolbar._bool_fly
    fly_ok = (fly is not None and fly.isVisible()
              and len(fly._btns) == 4
              and tb.toolbar._bool_btn.isChecked()
              and fly.mapToGlobal(fly.rect().topLeft()).y()
              < tb.toolbar._bool_btn.mapToGlobal(
                  tb.toolbar._bool_btn.rect().bottomLeft()).y())
    got: dict = {}
    fly.op_requested.connect(lambda k: got.update(op=k))
    fly._btns["union"].click()
    app.processEvents()
    done = (got.get("op") == "union" and len(tb.shapes) == 1
            and tb.shapes[0].rings and len(tb.shapes[0].points) >= 6
            and not fly.isVisible()
            and not tb.toolbar._bool_btn.isChecked())
    tb.undo()
    restored = len(tb.shapes) == 2 and len(tb._multi) == 2
    w4 = del_vis and panel_clean and dis and en and fly_ok and done and restored
    record("W4 Dock 布尔按钮组置灰/点亮/弹出/执行/撤销", w4,
           f"删除按钮={del_vis} 面板无布尔={panel_clean} 置灰提示={dis} "
           f"点亮={en} 弹出={fly_ok} 执行收起={done} 撤销={restored}")

    # W5 四种运算结果范围 + 撤销恢复两个图形与选集
    cases = (
        ("union", QRectF(50, 50, 190, 190)),
        ("subtract", QRectF(50, 50, 120, 120)),
        ("intersect", QRectF(120, 120, 50, 50)),
        ("xor", QRectF(50, 50, 190, 190)),
    )
    brs: dict[str, bool] = {}
    for mode, expect in cases:
        cv = mk_canvas()
        a, b = rects(cv)
        cv._multi = [a, b]
        ok = cv.boolean_op(mode)
        out = cv.shapes[0] if cv.shapes else None
        bb = (shape_outline_path(out).boundingRect()
              if out is not None and out.points else QRectF())
        same = (abs(bb.x() - expect.x()) < 1 and abs(bb.y() - expect.y()) < 1
                and abs(bb.width() - expect.width()) < 1
                and abs(bb.height() - expect.height()) < 1)
        cv.undo()
        restored = (len(cv.shapes) == 2 and len(cv._multi) == 2
                    and cv.shapes[0].rect == QRect(50, 50, 120, 120)
                    and cv.shapes[1].rect == QRect(120, 120, 120, 120))
        brs[mode] = ok and same and restored
    record("W5 并/差/交/异或结果正确且可撤销", all(brs.values()), f"{brs}")

    # W6 真实 Ctrl 点选多选
    cv = mk_canvas()
    a, b = rects(cv)
    cv._set_tool("select")

    def ctrl_click(pt):
        q = cv._to_screen(pt)
        qf = QPointF(q.x(), q.y())
        cv.mousePressEvent(QMouseEvent(QEvent.Type.MouseButtonPress, qf,
                                       Qt.LeftButton, Qt.LeftButton,
                                       Qt.ControlModifier))
        cv.mouseReleaseEvent(QMouseEvent(QEvent.Type.MouseButtonRelease, qf,
                                         Qt.LeftButton, Qt.LeftButton,
                                         Qt.ControlModifier))

    ctrl_click(QPoint(100, 100))
    ctrl_click(QPoint(200, 200))
    w6 = len(cv._multi) == 2
    record("W6 Ctrl 点击可多选封闭图形", w6, f"多选={len(cv._multi)}")

    # W7 布尔结果可拖动、快照可还原
    cv = mk_canvas()
    a, b = rects(cv)
    cv._multi = [a, b]
    cv.boolean_op("union")
    out = cv.shapes[0]
    before = QRectF(shape_outline_path(out).boundingRect())
    snap = cv._shape_geometry(out)
    cv._translate_shape(out, QPoint(10, 20))
    moved = shape_outline_path(out).boundingRect()
    cv._restore_shape_geometry(out, snap)
    w7 = (abs(moved.x() - before.x() - 10) < 1
          and abs(shape_outline_path(out).boundingRect().x() - before.x()) < 1)
    record("W7 布尔结果可平移且快照还原", w7)

    # W8 无选集时不误操作
    cv = mk_canvas()
    a, b = rects(cv)
    w8 = (not cv.delete_selected() or cv.shapes) and not cv.boolean_op("union")
    record("W8 无选中/选集不足时操作不生效", w8)

    # W9 8 语言新词条
    keys = ("删除标注", "布尔运算", "并集", "差集", "交集", "异或",
            "按住 Ctrl 或 Shift 点击另一个封闭图形，可多选",
            "已选 {n} 个封闭图形")
    bad_keys = [k for k in keys
                if len(_ROWS.get(k, ())) != 8 or not all(_ROWS.get(k, ()))]
    record("W9 新词条 8 语言齐全", not bad_keys, f"缺失={bad_keys}")

    # W10 差集结果在画布上真的挖空（蓝色填充被减去，洞露出白底）
    cv = mk_canvas()
    a, b = rects(cv)
    a.fill_color = QColor("#ff0000ff")   # BGRA：蓝通道 = 255
    cv._multi = [a, b]
    cv.boolean_op("subtract")
    composed = cv.compose()
    arr = np.frombuffer(composed.bits(), dtype=np.uint8).reshape(300, 300, 4)
    # 蓝色填充 #ff0000ff 的 G/R 通道为 0，白底为 255——用 G 通道区分
    w10 = int(arr[145, 145, 1]) > 240 and int(arr[60, 60, 1]) < 20
    record("W10 差集结果挖空重叠区（填充不覆盖）", w10,
           f"洞G={arr[145,145,1]} 保留G={arr[60,60,1]}")

    # W11 矩形 / 椭圆四个角都能作为起笔点（反向拖动不塌缩）
    from PySide6.QtGui import QMouseEvent
    from snapeditor import (poly_ring_bounds, poly_next_vertex,
                            poly_prev_vertex, polygon_path as _ppath)

    def drag_draw(cv2, p0, p1, tool):
        cv2._set_tool(tool)

        def ev(typ, ip, buttons):
            sp = cv2._to_screen(QPoint(*ip))
            return QMouseEvent(typ, QPointF(sp), Qt.LeftButton, buttons,
                               Qt.NoModifier)

        cv2.mousePressEvent(ev(QEvent.Type.MouseButtonPress, p0, Qt.LeftButton))
        cv2.mouseMoveEvent(ev(QEvent.Type.MouseMove, p1, Qt.LeftButton))
        cv2.mouseReleaseEvent(ev(QEvent.Type.MouseButtonRelease, p1, Qt.NoButton))

    corners_ok = True
    for tool in ("rect", "ellipse"):
        for p0, p1 in (((200, 200), (80, 80)),    # 右下 → 左上
                       ((80, 200), (200, 80)),    # 左下 → 右上
                       ((200, 80), (80, 200))):   # 右上 → 左下
            cv2 = mk_canvas()
            drag_draw(cv2, p0, p1, tool)
            d = cv2.shapes[-1] if cv2.shapes else None
            r = d.rect if d is not None and d.rect else QRect()
            # 视图缩放换算有 ±1~2px 取整误差，允许容差
            good = (d is not None and d.rect is not None
                    and abs(r.x() - 80) <= 2 and abs(r.y() - 80) <= 2
                    and abs(r.width() - 120) <= 2
                    and abs(r.height() - 120) <= 2)
            corners_ok = corners_ok and good
            if not good:
                record(f"W11 {tool} 四角起笔", False, f"{p0}->{p1} rect={r}")
    record("W11 矩形/椭圆四个角都能作为起笔点", corners_ok)

    # W12 布尔结果可编辑：拆成多环顶点，锚点可拖、命中可用
    cv = mk_canvas()
    aa = Shape(kind="rect", rect=QRect(50, 50, 120, 120))
    bb_ = Shape(kind="rect", rect=QRect(80, 80, 60, 60))   # 完全在内 → 挖孔
    cv.shapes = [aa, bb_]
    cv._multi = [aa, bb_]
    cv.boolean_op("subtract")
    out = cv.shapes[0]
    rings_ok = (out.kind == "polygon" and out.path is None
                and len(out.rings) == 2 and len(out.points) >= 8
                and out.smooth_flags == [False] * len(out.points))
    rb = poly_ring_bounds(out)
    bounds_ok = (len(rb) == 2 and rb[0] == (0, out.rings[0])
                 and rb[1][0] == out.rings[0]
                 and sum(n for _, n in rb) == len(out.points))
    nxt = poly_next_vertex(out, out.rings[0] - 1)
    prv = poly_prev_vertex(out, out.rings[0])
    # 环内回绕：外环末点 → 0；孔环首点 → 孔环末点（各环独立闭合）
    wrap_ok = (nxt == 0 and prv == sum(out.rings) - 1
               and poly_prev_vertex(out, 0) == out.rings[0] - 1)
    p2 = _ppath(out)
    fill_ok = (p2.fillRule() == Qt.OddEvenFill and p2.elementCount() >= 8)
    # 差集结果轮廓（含挖孔）：孔内点不在轮廓里、实体点在轮廓里
    outline = shape_outline_path(out)
    hole_inside = not outline.contains(QPointF(100, 100))
    body_inside = outline.contains(QPointF(60, 60))
    # 锚点命中与拖动
    cv._selected = out
    vpos = out.points[0]
    hitv = cv._poly_hit_vertex(vpos)
    cv._poly_vertex = (out, 0)
    cv._mode = "poly_vertex"
    cv.mouseMoveEvent(QMouseEvent(
        QEvent.Type.MouseMove,
        QPointF(cv._to_screen(QPoint(vpos.x() + 5, vpos.y() + 7))),
        Qt.NoButton, Qt.LeftButton, Qt.NoModifier))
    dragged = out.points[0] == QPoint(vpos.x() + 5, vpos.y() + 7)
    cv._mode = "idle"
    cv._poly_vertex = None
    # 边命中（双击边转曲线）落在第一条边中点
    e0a = out.points[0]
    e0b = out.points[poly_next_vertex(out, 0)]
    emid = QPoint((e0a.x() + e0b.x()) // 2, (e0a.y() + e0b.y()) // 2)
    hite = cv._poly_hit_edge(emid)
    w12 = (rings_ok and bounds_ok and wrap_ok and fill_ok
           and hole_inside and body_inside and hitv is not None
           and dragged and hite is not None)
    record("W12 布尔结果拆多环锚点可编辑", w12,
           f"rings={out.rings} 环界={bounds_ok} 回绕={wrap_ok} "
           f"奇偶填充={fill_ok} 孔判定={hole_inside and body_inside} "
           f"锚点命中={hitv is not None} 拖动={dragged} 边命中={hite is not None}")

    # W13 布尔二次运算：可编辑结果仍能再参与并 / 差
    cv = mk_canvas()
    a, b = rects(cv)
    cv._multi = [a, b]
    cv.boolean_op("intersect")          # 结果 = (120,120,50,50)
    out = cv.shapes[0]
    c = Shape(kind="rect", rect=QRect(150, 150, 40, 40))   # 部分重叠
    cv.shapes.append(c)
    cv._multi = [out, c]
    ok2 = cv.boolean_op("union")        # 并集外接框 = (120,120,70,70)
    again = cv.shapes[-1]
    bb2 = shape_outline_path(again).boundingRect()
    w13 = (ok2 and len(cv.shapes) == 1 and again.rings
           and abs(bb2.x() - 120) < 1 and abs(bb2.y() - 120) < 1
           and abs(bb2.width() - 70) < 1 and abs(bb2.height() - 70) < 1)
    record("W13 布尔结果可再次参与布尔运算", w13,
           f"ok={ok2} rings={again.rings} bb={bb2}")


def test_v543_contact_email() -> None:
    """Stage V543：VA54.3 授权第 2 步改邮箱联系（无写死购买 URL）。"""
    from urllib.parse import unquote, unquote_to_bytes
    import lic_ui
    from license_core import CONTACT_EMAIL
    from snapui import CONTACT_EMAIL as UI_EMAIL
    from i18n_data import _ROWS

    # 1) 邮箱常量单一来源，snapui 与 lic_ui 共用同一份
    record("V543-1 snapui/lic_ui 共用同一邮箱常量",
           UI_EMAIL == CONTACT_EMAIL == "283096251@qq.com",
           f"ui={UI_EMAIL} core={CONTACT_EMAIL}")

    # 2) 不再有写死的 example.com 购买链接
    import inspect
    src = inspect.getsource(lic_ui)
    record("V543-2 源码不含 example.com 购买占位链接",
           "example.com" not in src and "BUY_URL" not in src)

    # 3) mailto 结构正确：主题/正文 GBK 编码、机器码在正文
    #    VA54.3 修正：中文改用 GBK，避免按 GBK 解码的客户端显示乱码
    url = lic_ui.contact_mailto("0123-4567-89AB-CDEF")
    dec = unquote(url, encoding="gbk")
    ok_url = (url.startswith("mailto:" + CONTACT_EMAIL + "?")
              and "subject=" in url and "body=" in url
              and "0123-4567-89AB-CDEF" in dec
              and "授权咨询" in dec
              and "请保留机器码" in dec)
    record("V543-3 mailto 含邮箱/主题/机器码", ok_url, url)

    # 4) 未传 code 时现场取机器码（非空、无异常）
    url2 = lic_ui.contact_mailto()
    record("V543-4 默认参数现场取机器码",
           url2.startswith("mailto:") and len(unquote(url2, encoding="gbk")) > 40,
           url2)

    # 7) 中文按 GBK 编码而非 UTF-8（按 GBK 解码得中文，按 UTF-8 解码会乱）
    raw = unquote_to_bytes(url)
    gbk_ok = "授权咨询" in raw.decode("gbk", "ignore")
    utf8_would_mangle = "授权咨询" not in raw.decode("utf-8", "ignore")
    record("V543-7 mailto 中文按 GBK 编码避免客户端乱码",
           gbk_ok and utf8_would_mangle,
           f"GBK解码得中文={gbk_ok} UTF8解码会乱={utf8_would_mangle}")

    # 5) 新标题词条 8 语言齐全，旧词条全清
    key = "2. 获取激活码"
    bad = [] if key in _ROWS and len(_ROWS[key]) == 8 else [key]
    old = [k for k in ("2. 打开购买页面下单", "前往购买页面",
                       "2. 联系作者 / 查看购买方式", "查看购买与联系方式")
           if k in _ROWS]
    record("V543-5 新标题 8 语言齐全且旧词条已移除",
           not bad and not old, f"缺失={bad} 残留旧={old}")

    # 6) 按钮文字直接取邮箱常量（无需翻译、单一来源）
    import inspect as _inspect
    lic_src = _inspect.getsource(lic_ui)
    btn_ok = ("QPushButton(CONTACT_EMAIL" in lic_src
              and "t(\"查看购买与联系方式\")" not in lic_src)
    record("V543-6 按钮文字直接显示邮箱常量", btn_ok)


def test_v543_save_and_transparency() -> None:
    """Stage V543b：VA54.3 保存改原生对话框 + 剪贴板透明修复。"""
    from pathlib import Path

    snap_src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    fp_src = Path(__file__).with_name("folder_picker.py").read_text(encoding="utf-8")
    print("\n--- Stage V543b: 保存不挂起 / 抠图透明粘贴 ---")

    # 1) folder_picker 新增 IFileSaveDialog 入口
    ok1 = (
        "def pick_save_file(" in fp_src
        and "_CLSID_FILE_SAVE_DIALOG" in fp_src
        and "_IID_FILE_SAVE_DIALOG" in fp_src
        and "FOS_OVERWRITEPROMPT" in fp_src
        and "saving=True" in fp_src
    )
    record("V543b-1 新增 IFileSaveDialog 原生保存入口", ok1)

    # 2) GUID 值正确（微软 .NET 源码里的权威值）
    ok2 = ("C0B4E2F3-BA21-4773-8DBA-335EC946EB8B" in fp_src
           and "84BCCD23-5FDE-4CDB-AEA4-AF64B83D78AB" in fp_src)
    record("V543b-2 保存对话框 GUID 正确", ok2)

    # 3) snap.py 三处保存统一走 ask_save_path，不再直接调 getSaveFileName
    direct = [ln.strip() for ln in snap_src.splitlines()
              if "QFileDialog.getSaveFileName(" in ln
              and not ln.strip().startswith("#")]
    ok3 = ("def ask_save_path(" in snap_src
           and "pick_save_file(title, str(default), owner, filters)" in snap_src
           and snap_src.count("path = ask_save_path(") == 3
           and len(direct) == 1)   # 仅 ask_save_path 回退里保留一处
    record("V543b-3 三处保存改走原生对话框", ok3,
           f"ask_save_path调用={snap_src.count('path = ask_save_path(')} 直接调用={len(direct)}")

    # 4) 回退分支保留（原生不可用时仍能保存）
    ok4 = ("except Exception:" in snap_src
           and "FolderPickerUnavailable" in snap_src)
    record("V543b-4 原生失败回退 Qt 对话框", ok4)

    # 5) 新增 PNG/JPEG 单语言词条齐全
    from i18n_data import _ROWS
    bad = [k for k in ("PNG 图片", "JPEG 图片")
           if k not in _ROWS or len(_ROWS[k]) != 8]
    record("V543b-5 PNG/JPEG 词条八语言齐全", not bad, f"缺失={bad}")


def test_v545_check_update() -> None:
    """Stage V545：「检查更新」只打开下载页，不联网比对、不替换文件。"""
    from PySide6.QtWidgets import QLabel, QPushButton

    import update_check as uc
    from i18n import t
    from i18n_data import _ROWS
    from snapui import AboutDialog

    print("\n--- Stage V545: 检查更新入口 ---")

    # 1) 默认跳 Gitee 发行版页（国内能开），且两个入口都是列表页、不是具体文件
    ok1 = (uc.DEFAULT_URL == uc.GITEE_RELEASES_URL
           and uc.GITEE_RELEASES_URL == "https://gitee.com/jamypan/snap-tool/releases"
           and uc.GITHUB_RELEASES_URL == "https://github.com/Jamypan/snap-tool/releases"
           and "/releases/download/" not in uc.DEFAULT_URL
           and "/releases/download/" not in uc.GITHUB_RELEASES_URL)
    record("V545-1 默认下载页为 Gitee 发行版列表页", ok1, uc.DEFAULT_URL)

    # 2) 未配置用默认值；settings.json 里配了合法 update_url 则优先
    custom = "https://pan.quark.cn/s/abc123"
    ok2a = uc.download_page_url({}) == uc.DEFAULT_URL
    ok2b = uc.download_page_url({"update_url": custom}) == custom
    record("V545-2 默认值 / 自定义 update_url 均生效", ok2a and ok2b,
           f"默认={ok2a} 覆盖={ok2b}")

    # 3) 非法地址一律回落，避免把用户带到非预期页面
    bad_cfgs = [
        {}, {"update_url": ""}, {"update_url": "   "},
        {"update_url": "javascript:alert(1)"}, {"update_url": "ftp://x"},
        {"update_url": 123}, {"update_url": None},
    ]
    ok3 = all(uc.download_page_url(c) == uc.DEFAULT_URL for c in bad_cfgs)
    record("V545-3 非法 update_url 回落到默认页", ok3)

    # 4) 关于窗口「软件信息」页有按钮和说明文字
    dlg = AboutDialog()
    btn = dlg.findChild(QPushButton, "aboutCheck")
    hint = dlg.findChild(QLabel, "updateHint")
    ok4 = (btn is not None and btn.text() == t("检查更新")
           and hint is not None and hint.text() == t("打开下载页查看最新版本，无需登录"))
    record("V545-4 关于窗口有「检查更新」按钮与提示", ok4,
           f"按钮={btn.text() if btn else None}")

    # 5) 点击后真的调用系统浏览器，且地址是默认下载页
    calls: list[str] = []

    class _FakeDesktop:
        @staticmethod
        def openUrl(url):  # noqa: N802
            calls.append(url.toString())
            return True

    real = uc.QDesktopServices
    uc.QDesktopServices = _FakeDesktop
    try:
        btn.click()
    finally:
        uc.QDesktopServices = real
    ok5 = calls == [uc.DEFAULT_URL]
    record("V545-5 点击后用系统浏览器打开下载页", ok5, str(calls))

    # 6) 新增三条文案 8 语言齐全（占位符一致性由 Stage O 全量校验）
    keys = ("检查更新", "打开下载页查看最新版本，无需登录",
            "无法自动打开浏览器，请手动访问：\n{url}")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)
    record("V545-6 检查更新文案八语言齐全", ok6)

    dlg.hide()
    dlg.deleteLater()


def test_v548_outline_guided_matting() -> None:
    """V548：描轮廓辅助识别——描一圈主体轮廓，AI/GrabCut 都算取贴合更紧者。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    from snapeditor import StylePanel
    import matting
    from i18n import t
    from i18n_data import _ROWS

    def make_canvas(sz=300):
        c = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
        c.base.fill(0xff303030)
        arr = np.frombuffer(c.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        a = sz // 3
        arr[a:2 * a, a:2 * a, :3] = (245, 245, 245)   # 中央浅色方块主体
        c.resize(600, 600)
        c.show()
        QApplication.processEvents()
        return c

    def drag_outline(c, pts):
        """点击式磁性套索：点一下定起点 → 移动轨迹自动吸附 → 点起点闭合。"""
        def me(kind, ip):
            s = c._to_screen(ip)
            btn = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
            return QMouseEvent(kind, QPointF(s.x(), s.y()), Qt.LeftButton,
                               btn, Qt.NoModifier)
        # 第一下点起点
        c.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
        c.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
        # 鼠标轨迹（不按键）自动吸附；末点回到起点附近
        for p in pts[1:]:
            c.mouseMoveEvent(me(QEvent.MouseMove, p))
        # 点起点闭合
        c.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
        c.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
        QApplication.processEvents()

    # 1) outline_to_mask：折线 → 闭合填充掩码；QPoint 与元组都支持
    m = matting.outline_to_mask(100, 100,
                                [(20, 20), (80, 20), (80, 80), (20, 80)])
    ok1 = m.shape == (100, 100) and m[50, 50] == 255 and m[5, 5] == 0
    m2 = matting.outline_to_mask(100, 100,
                                 [QPoint(20, 20), QPoint(80, 20), QPoint(80, 80)])
    ok1b = int(np.count_nonzero(m2)) > 0

    # 2) AI 贴合轮廓时选 AI，软边保留；AI 落在轮廓外时被裁掉并回落到 GrabCut
    img = make_canvas()
    ol = matting.outline_to_mask(300, 300,
                                 [(90, 90), (210, 90), (210, 210), (90, 210)])
    soft = np.zeros((300, 300), np.uint8)
    soft[100:200, 100:200] = 255
    r_ai = matting.guide_by_outline(img.base, ol, (soft, soft))
    ok2 = bool(r_ai and r_ai[3] == "ai" and r_ai[0][150, 150] == 255
               and r_ai[0][10, 10] == 0 and r_ai[1] is not None)
    bad = np.zeros((300, 300), np.uint8)
    bad[5:40, 5:40] = 255
    r_gc = matting.guide_by_outline(img.base, ol, (bad, bad))
    ok2b = bool(r_gc and r_gc[0][150, 150] == 255 and r_gc[0][20, 20] == 0)
    ok2c = bool(matting.guide_by_outline(img.base, ol, None) is not None)  # 无 AI 回退

    # 3) 轮廓过小 → None（不误触发）
    tiny = matting.outline_to_mask(300, 300,
                                   [(10, 10), (15, 10), (15, 15), (10, 15)])
    ok3 = matting.guide_by_outline(img.base, tiny, (soft, soft)) is None

    # 4) 画布完整交互：进抠图 → 点辅助按钮 → 描一圈 → 选区更新、退出描轮廓态
    cv = make_canvas()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_guide_begin()
    began = cv._matte_outline_pending and cv._mode == "matte_outline"
    drag_outline(cv, [QPoint(95, 95), QPoint(205, 95), QPoint(205, 205),
                      QPoint(95, 205), QPoint(95, 95)])
    done = (not cv._matte_outline_pending
            and cv._matte_preview is not None
            and cv._matte_preview[150, 150] == 255
            and cv._matte_preview[10, 10] == 0
            and cv._matte_overlay is not None)
    ok4 = bool(began and done)

    # 5) 面板按钮、提示、引擎标签与 8 语言文案
    sp = StylePanel()
    sp.set_matte_engine("grabcut")
    ok5 = bool(sp._matte_guide_btn.text() == t("磁性套索辅助识别")
               and sp._matte_guide_hint.text()
               and t("本次识别：") in sp._matte_engine_label.text())
    keys = ("磁性套索辅助识别",
            "自动识别不准时，点此按钮后在主体边缘点一下定起点，移动鼠标轮廓会自动吸附；点错了按退格键撤销，点回起点即完成识别。",
            "本次识别：", "本机 AI", "轮廓识别")
    ok5b = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)

    record("V548 磁性套索辅助识别（AI/GrabCut取优/无AI回退/画布交互/八语言）",
           all([ok1, ok1b, ok2, ok2b, ok2c, ok3, ok4, ok5, ok5b]),
           f"掩码={ok1}/{ok1b} AI选取={ok2} 错位置回落={ok2b} "
           f"无AI={ok2c} 小轮廓={ok3} 画布={ok4} 面板={ok5}/{ok5b}")


def test_v549_magnetic_lasso() -> None:
    """V549：磁性套索——采样点吸附真实边界，插值贴边，孔洞不被锁成主体。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    import matting

    sz = 300
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff303030)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    arr[100:200, 100:200, :3] = (245, 245, 245)

    # 1) 边缘图：边界强、内部弱
    edge = matting.build_edge_map(img)
    ok1 = bool(edge[150, 100] > 0.7 and edge[150, 150] < 0.1)

    # 2) 画偏 12px 的点被拉回边界附近
    sx, sy = matting.snap_to_edge(edge, 88, 150, radius=16)
    ok2 = bool(abs(sx - 100) <= 3 and abs(sy - 150) <= 3)

    # 3) 插值补点：沿边拖动生成多个贴边点
    seg = matting.magnetic_segment(edge, (92, 150), (208, 150), step=8, radius=10)
    ok3 = bool(len(seg) >= 10 and all(abs(p[1] - 150) <= 4 for p in seg))

    # 4) 画布交互：画在偏离 8px 的位置，吸附后轮廓贴近真实边界
    cv = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
    cv.base.fill(0xff303030)
    b = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    b[100:200, 100:200, :3] = (245, 245, 245)
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_guide_begin()

    from PySide6.QtGui import QKeyEvent

    def me(kind, ip):
        s = cv._to_screen(ip)
        btn = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
        return QMouseEvent(kind, QPointF(s.x(), s.y()), Qt.LeftButton,
                           btn, Qt.NoModifier)

    # 画在 92..208（真实边界 100..199）：点一下定起点，移动轨迹自动吸附
    pts = [QPoint(92, 92), QPoint(208, 92), QPoint(208, 208),
           QPoint(92, 208), QPoint(92, 92)]
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    for p in pts[1:]:
        last = cv._matte_outline_raw
        for i in range(1, 13):
            q = QPoint(int(last.x() + (p.x() - last.x()) * i / 12),
                       int(last.y() + (p.y() - last.y()) * i / 12))
            cv.mouseMoveEvent(me(QEvent.MouseMove, q))
    snapped = list(cv._matte_outline_pts)
    xs = [p.x() for p in snapped]
    ys = [p.y() for p in snapped]
    ok4 = bool(len(snapped) >= 20 and min(xs) >= 94 and max(xs) <= 205
               and min(ys) >= 94 and max(ys) <= 205)

    # 退格删点：删掉最近一个吸附点，点数减一
    before = len(cv._matte_outline_pts)
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Backspace, Qt.NoModifier))
    ok_backspace = len(cv._matte_outline_pts) == before - 1

    # 点起点闭合（新交互：松手不识别，点起点才识别）
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    QApplication.processEvents()
    ok4b = bool(not cv._matte_outline_pending
                and cv._matte_preview is not None
                and cv._matte_preview[150, 150] == 255
                and cv._matte_preview[10, 10] == 0)

    # Esc 取消：重新进入套索、描两点、按 Esc 后清空并退出描点态
    cv._matte_guide_begin()
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseMoveEvent(me(QEvent.MouseMove, QPoint(150, 92)))
    had = len(cv._matte_outline_pts) > 0
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    ok_esc = bool(had and not cv._matte_outline_pending
                  and cv._mode == "idle" and not cv._matte_outline_pts)

    # 5) 带孔主体：轮廓包住背景孔洞时，孔洞不得被强制判为主体
    ring = QImage(sz, sz, QImage.Format_ARGB32)
    ring.fill(0xff303030)
    ra = np.frombuffer(ring.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    ra[80:220, 80:220, :3] = (245, 245, 245)
    ra[130:170, 130:170, :3] = (48, 48, 48)
    ol = matting.outline_to_mask(sz, sz,
                                 [(70, 70), (230, 70), (230, 230), (70, 230)])
    rr = matting.guide_by_outline(ring, ol, None)
    ok5 = bool(rr and rr[0][100, 100] == 255 and rr[0][150, 150] == 0)

    record("V549 磁性套索（边界吸附/插值/画布贴边/退格删点/点击闭合/Esc取消/孔洞剔除）",
           all([ok1, ok2, ok3, ok4, ok_backspace, ok4b, ok_esc, ok5]),
           f"边缘图={ok1} 吸附={ok2} 插值={ok3} 贴边={ok4} "
           f"退格={ok_backspace} 闭合={ok4b} Esc={ok_esc} 孔洞={ok5}")


def test_v550_hybrid_edge_and_bool_range() -> None:
    """V550：磁性套索混合 AI 边缘 + 区域布尔（交集/并集）修正。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent, QKeyEvent
    from snap_editor import Canvas
    from snapeditor import StylePanel
    import matting
    from i18n import t
    from i18n_data import _ROWS

    sz = 300
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff303030)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    arr[100:200, 100:200, :3] = (245, 245, 245)

    # 1) 混合边缘：颜色边缘保底，AI 边缘叠加；AI 认错也不削弱真实颜色边界
    color = matting.build_edge_map(img)
    soft = np.zeros((sz, sz), np.uint8)
    soft[100:200, 100:200] = 255
    hybrid = matting.build_edge_map(img, ai_soft=soft)
    ok1a = bool(hybrid.shape == color.shape and float(hybrid.max()) <= 1.0
                and hybrid[150, 100] >= color[150, 100] - 1e-6)
    wrong = np.zeros((sz, sz), np.uint8)
    wrong[5:35, 5:35] = 255
    hybrid_wrong = matting.build_edge_map(img, ai_soft=wrong)
    ok1b = bool(hybrid_wrong[150, 100] >= color[150, 100] - 1e-6
                and hybrid_wrong[150, 150] < 0.1)
    # 纯色底图：颜色边缘全 0，只有 AI 边缘能给出轮廓（证明混合真的生效）
    flat = QImage(sz, sz, QImage.Format_ARGB32)
    flat.fill(0xff808080)
    flat_color = matting.build_edge_map(flat)
    flat_hybrid = matting.build_edge_map(flat, ai_soft=soft)
    ok1c = bool(float(flat_color.max()) < 1e-6
                and flat_hybrid[150, 100] > 0.1
                and flat_hybrid[150, 150] < 0.05)
    # OpenCV 多线程下 Sobel 结果可能有 1 ulp 抖动，用容差比较而不是逐位相等
    ok1d = bool(np.allclose(matting.build_edge_map(img),
                            matting.build_edge_map(img, ai_soft=None),
                            atol=1e-6))

    # 2) 布尔函数：交集只留重叠，并集合并两处；软边同步做布尔
    prev = np.zeros((sz, sz), np.uint8)
    prev[100:200, 100:200] = 255
    ol = matting.outline_to_mask(
        sz, sz, [(150, 150), (250, 150), (250, 250), (150, 250)])
    inter, inter_soft = matting.boolean_select(prev, ol, "intersect", soft=prev)
    uni, uni_soft = matting.boolean_select(prev, ol, "union", soft=prev)
    ok2a = bool(inter[175, 175] == 255 and inter[125, 125] == 0
                and inter[225, 225] == 0
                and inter_soft[175, 175] == 255 and inter_soft[125, 125] == 0)
    ok2b = bool(uni[125, 125] == 255 and uni[225, 225] == 255
                and uni[125, 225] == 0 and uni[175, 175] == 255)
    grad = np.zeros((sz, sz), np.uint8)
    grad[100:200, 100:200] = 128
    _, grad_inter = matting.boolean_select(prev, ol, "intersect", soft=grad)
    _, grad_uni = matting.boolean_select(prev, ol, "union", soft=grad)
    ok2c = bool(grad_inter[175, 175] == 128 and grad_inter[125, 125] == 0
                and grad_uni[225, 225] == 255 and grad_uni[125, 125] == 128)

    # 3) 画布：预设识别结果 → 点「取交集」→ 另画一圈 → 选区更新为交集
    cv = Canvas(QImage(sz, sz, QImage.Format_ARGB32), [])
    cv.base.fill(0xff303030)
    b = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    b[100:200, 100:200, :3] = (245, 245, 245)
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("matte")
    QApplication.processEvents()
    cv._matte_preview = prev.copy()
    cv._matte_soft = prev.copy()
    cv._matte_gc = None
    cv._matte_engine = "ai"
    cv._matte_overlay = None

    def me(kind, ip, btn=Qt.LeftButton):
        s = cv._to_screen(ip)
        bstate = Qt.LeftButton if kind == QEvent.MouseButtonPress else Qt.NoButton
        return QMouseEvent(kind, QPointF(s.x(), s.y()), btn, bstate, Qt.NoModifier)

    cv._matte_bool_begin("intersect")
    began = bool(cv._matte_outline_pending and cv._matte_bool_mode == "intersect")
    # 零边缘图：吸附保持用户画的 150..250 方框，便于断言
    cv._matte_edge_map = np.zeros((sz, sz), np.float32)
    pts = [QPoint(150, 150), QPoint(250, 150), QPoint(250, 250),
           QPoint(150, 250), QPoint(150, 150)]
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    for p in pts[1:]:
        cv.mouseMoveEvent(me(QEvent.MouseMove, p, Qt.NoButton))
    cv.mousePressEvent(me(QEvent.MouseButtonPress, pts[0]))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, pts[0]))
    QApplication.processEvents()
    ok3 = bool(began and not cv._matte_outline_pending
               and cv._matte_bool_mode == ""
               and cv._matte_preview[175, 175] == 255
               and cv._matte_preview[125, 125] == 0
               and cv._matte_preview[225, 225] == 0)

    # 4) Esc 取消布尔描点：退出套索态且不残留布尔模式
    cv._matte_bool_begin("union")
    cv._matte_edge_map = np.zeros((sz, sz), np.float32)
    cv.mousePressEvent(me(QEvent.MouseButtonPress, QPoint(150, 150)))
    had = len(cv._matte_outline_pts) > 0
    cv.keyPressEvent(QKeyEvent(QEvent.KeyPress, Qt.Key_Escape, Qt.NoModifier))
    ok4 = bool(had and not cv._matte_outline_pending
               and cv._matte_bool_mode == "" and cv._mode == "idle")

    # 5) 面板：按钮文案、来源标签、第二阶段隐藏
    sp = StylePanel()
    sp.set_matte_engine("bool_intersect")
    ok5 = bool(sp._matte_bool_intersect_btn.text() == t("取交集·只留圈内")
               and sp._matte_bool_union_btn.text() == t("取并集·补进圈内")
               and t("取交集·只留圈内") in sp._matte_engine_label.text())
    sp.set_matte_stage(True)
    ok5b = bool(sp._matte_bool_intersect_btn.isHidden()
                and sp._matte_bool_union_btn.isHidden()
                and sp._matte_bool_hint.isHidden()
                and sp._matte_bool_label.isHidden())

    # 6) 八语言词条完整
    keys = ("范围修正 · 若主体识别偏大或偏小，另画一圈修正：",
            "取交集·只留圈内", "取并集·补进圈内",
            "取交集：只保留识别结果与新圈重叠的部分，修掉多圈的背景；"
            "取并集：把新圈内的部分补进主体，补回漏掉的区域。画法同磁性套索。")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              for k in keys)

    record("V550 套索混合AI边缘 + 区域布尔修正（交集/并集/画布/Esc/面板/八语言）",
           all([ok1a, ok1b, ok1c, ok1d, ok2a, ok2b, ok2c, ok3, ok4,
                ok5, ok5b, ok6]),
           f"混合={ok1a} 兜底={ok1b} 纯AI={ok1c} 退化={ok1d} "
           f"交集={ok2a} 并集={ok2b} 软边={ok2c} 画布={ok3} Esc={ok4} "
           f"面板={ok5}/{ok5b} 八语言={ok6}")


def test_v551_heal_brush() -> None:
    """V551：修复画笔——涂抹红色遮罩 / cv2.inpaint 修复 / 撤销 / 连续修复 / 提示 / 八语言。"""
    import numpy as np
    from PySide6.QtCore import QPoint, QPointF, Qt, QEvent
    from PySide6.QtGui import QImage, QMouseEvent
    from snap_editor import Canvas
    from snapeditor import (
        StylePanel, PRO_TOOLS, HEAL_HINT, HEAL_MSG_EMPTY, HEAL_MSG_OK,
        HEAL_MSG_LARGE, HEAL_MSG_FAIL, HEAL_MSG_CLEARED,
    )
    import retouch
    from i18n import t
    from i18n_data import _ROWS

    sz = 120
    img = QImage(sz, sz, QImage.Format_ARGB32)
    img.fill(0xff404040)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    # 水印：中间一块红色方块（BGRA 顺序：B=0 G=0 R=255）
    arr[50:70, 50:70, :3] = (0, 0, 255)

    # 1) 纯函数：掩码内被修补、掩码外不变；空掩码/全图掩码返回 None
    mask = np.zeros((sz, sz), dtype=np.uint8)
    mask[48:72, 48:72] = 255
    res = retouch.inpaint_mask(img, mask, "telea")
    ok1 = res is not None and res.size() == img.size()
    ok1b = ok1c = False
    if ok1:
        rarr = np.frombuffer(res.bits(), dtype=np.uint8).reshape(sz, sz, 4)
        c = rarr[60, 60, :3].astype(int)
        ok1b = bool(c[2] < 150 and c[0] < 150 and c[1] < 150)  # 红色已褪成背景色
        ok1c = bool(np.array_equal(rarr[5, 5, :3], arr[5, 5, :3]))
    ok1d = bool(
        retouch.inpaint_mask(img, np.zeros((sz, sz), np.uint8)) is None
        and retouch.inpaint_mask(img, np.full((sz, sz), 255, np.uint8)) is None)
    ok1e = bool(retouch.inpaint_mask(img, mask, "ns") is not None)
    ok1f = abs(retouch.mask_ratio(mask) - (24 * 24) / (sz * sz)) < 1e-6

    # 2) 画布：进入修复画笔 → 涂抹显示红色半透明遮罩 → 去除 → 撤销 → 连续修复
    cv = Canvas(QImage(img), [])
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("heal")
    QApplication.processEvents()
    ok2a = bool(cv._tool == "heal" and cv.style_panel.isVisible())

    def me(kind, ip, button=Qt.LeftButton, buttons=Qt.NoButton):
        s = cv._to_screen(ip)
        return QMouseEvent(kind, QPointF(s.x(), s.y()), button, buttons,
                           Qt.NoModifier)

    p0, p1 = QPoint(56, 60), QPoint(64, 60)
    cv.mousePressEvent(me(QEvent.MouseButtonPress, p0))
    cv.mouseMoveEvent(me(QEvent.MouseMove, p1, Qt.NoButton, Qt.LeftButton))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, p1))
    QApplication.processEvents()
    ok2b = bool(cv._heal_mask is not None and cv._heal_mask[60, 60] == 255
                and cv._heal_has_mask and cv._heal_overlay is not None
                and tuple(int(v) for v in cv._heal_overlay_view[60, 60])
                == (0, 0, 255, 110)
                and cv._mode == "idle")
    # 悬停（不按键）不涂抹，只更新笔刷提示圈
    before_hit = int((cv._heal_mask > 0).sum())
    cv.mouseMoveEvent(me(QEvent.MouseMove, QPoint(10, 10), Qt.NoButton, Qt.NoButton))
    ok2c = bool(int((cv._heal_mask > 0).sum()) == before_hit
                and cv._heal_cursor == QPoint(10, 10))

    applied = cv.apply_heal()
    QApplication.processEvents()
    aarr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    c2 = aarr[60, 60, :3].astype(int)
    ok2d = bool(applied and c2[2] < 150 and cv._heal_mask is None
                and cv._heal_overlay is None and not cv._heal_has_mask
                and cv.style_panel.isVisible()
                and t(HEAL_MSG_OK) in cv.style_panel._heal_tip.text())
    # 撤销：底图恢复为红色水印，面板仍在
    cv.undo()
    QApplication.processEvents()
    uarr = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)
    u = uarr[60, 60, :3].astype(int)
    ok2e = bool(u[2] > 200 and u[0] < 50 and cv.style_panel.isVisible()
                and cv._heal_mask is None)

    # 连续第二次修复仍然有效
    cv.mousePressEvent(me(QEvent.MouseButtonPress, p0))
    cv.mouseReleaseEvent(me(QEvent.MouseButtonRelease, p0))
    applied2 = cv.apply_heal()
    a2 = np.frombuffer(cv.base.bits(), dtype=np.uint8).reshape(sz, sz, 4)[60, 60, :3].astype(int)
    ok2f = bool(applied2 and a2[2] < 150
                and sum(1 for op in cv._op_stack if op == "transform") == 1)

    # 3) 无涂抹 → 提示先涂抹；涂抹过大 → 范围过大提示；清除遮罩提示
    cv._set_tool("heal")  # 重新进入会清空遮罩
    cv._heal_set_status("")
    ok3a = bool(cv.apply_heal() is False
                and cv.style_panel._heal_tip.text() == t(HEAL_MSG_EMPTY))
    cv._heal_ensure_overlay()
    cv._heal_mask[5:115, 5:115] = 255
    cv._heal_has_mask = True
    big = cv.apply_heal()
    ok3b = bool(big and cv.style_panel._heal_tip.text() == t(HEAL_MSG_LARGE))
    cv._heal_ensure_overlay()
    cv._heal_mask[10, 10] = 255
    cv._heal_has_mask = True
    cv._apply_style({"heal_clear": True})
    ok3c = bool(cv._heal_mask is None
                and cv.style_panel._heal_tip.text() == t(HEAL_MSG_CLEARED))

    # 4) 面板：heal 工具显示修复控件、隐藏抠图控件；脱离后反过来
    sp = StylePanel()
    defaults = {"color": None}
    sp.set_state(None, defaults, tool="heal")
    ok4a = bool(not sp._heal_apply_btn.isHidden()
                and not sp._heal_clear_btn.isHidden()
                and not sp._heal_size_slider.isHidden()
                and sp._matte_redo_btn.isHidden())
    sp.set_state(None, defaults, tool="matte")
    ok4b = bool(sp._heal_apply_btn.isHidden()
                and not sp._matte_redo_btn.isHidden())
    sp.set_state(None, defaults, tool="select")
    ok4c = bool(sp._heal_apply_btn.isHidden())
    sp.set_heal_status(HEAL_MSG_FAIL)
    ok4d = bool(sp._heal_tip.text() == t(HEAL_MSG_FAIL))
    sp.set_heal_status("")
    ok4e = bool(sp._heal_tip.text() == "")
    ok4f = bool(("heal", "修复画笔") in PRO_TOOLS)

    # 5) 八语言词条完整
    keys = ("修复画笔", HEAL_HINT, "涂抹大小", "修复算法", "去除涂抹区域",
            "清除涂抹", HEAL_MSG_EMPTY, HEAL_MSG_OK, HEAL_MSG_LARGE,
            HEAL_MSG_FAIL, HEAL_MSG_CLEARED)
    ok5 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              for k in keys)

    record("V551 修复画笔（涂抹遮罩/inpaint修复/撤销/连续/提示/面板/八语言）",
           all([ok1, ok1b, ok1c, ok1d, ok1e, ok1f, ok2a, ok2b, ok2c,
                ok2d, ok2e, ok2f, ok3a, ok3b, ok3c, ok4a, ok4b, ok4c,
                ok4d, ok4e, ok4f, ok5]),
           f"修复={ok1}/{ok1b}/{ok1c} 异常={ok1d} NS={ok1e} 占比={ok1f} "
           f"画布={ok2a}/{ok2b}/{ok2c} 应用={ok2d} 撤销={ok2e} 连续={ok2f} "
           f"提示={ok3a}/{ok3b}/{ok3c} 面板={ok4a}/{ok4b}/{ok4c}/{ok4d}/{ok4e} "
           f"PRO={ok4f} 八语言={ok5}")


def test_v552_open_image_file() -> None:
    """V552：打开本机图片——读取文件 / 三个入口 / 面板与菜单 / 八语言。"""
    import sys
    from pathlib import Path
    from tempfile import TemporaryDirectory

    from PySide6.QtGui import QColor, QImage
    from PySide6.QtWidgets import QApplication

    import snap
    from hotkeys import Hotkey
    from i18n_data import _ROWS
    from snap_editor import EditorWindow
    from snapui import MainWindow, make_icon

    print("\n--- V552: 打开本机图片（抠图 / 去水印入口）---")
    app = QApplication.instance() or QApplication(sys.argv)
    src_snap = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    src_ed = Path(__file__).with_name("snap_editor.py").read_text(encoding="utf-8")
    src_sd = Path(__file__).with_name("snapeditor.py").read_text(encoding="utf-8")

    # 1) 读取本机 PNG 成功（转 ARGB32）；损坏 / 不存在的文件返回空图
    with TemporaryDirectory(prefix="snaptool-open-") as td:
        png = Path(td) / "sample.png"
        src = QImage(96, 64, QImage.Format_ARGB32)
        src.fill(QColor("#3366cc"))
        ok_save = src.save(str(png), "PNG")
        loaded = snap.load_image_file(str(png))
        ok1 = (ok_save and not loaded.isNull()
               and loaded.size() == src.size()
               and loaded.format() == QImage.Format_ARGB32
               and QColor(loaded.pixel(10, 10)).blue() > 150)
        bad = Path(td) / "broken.png"
        bad.write_bytes(b"not an image")
        ok1b = (snap.load_image_file(str(bad)).isNull()
                and snap.load_image_file(str(Path(td) / "missing.png")).isNull())

        # 2) App.open_image_path：载入图片 → 隐藏主窗口 → 交给 _open_editor
        class _FakeMain:
            def __init__(self) -> None:
                self.hidden = False

            def isVisible(self) -> bool:
                return True

            def hide(self) -> None:
                self.hidden = True

        class _FakeApp:
            def __init__(self) -> None:
                self.main_window = _FakeMain()
                self.got = None

            def _open_editor(self, img, shapes) -> None:
                self.got = (img, shapes)

        fake = _FakeApp()
        ok2 = snap.App.open_image_path(fake, str(png)) is True
        ok2b = (ok2 and fake.got is not None
                and not fake.got[0].isNull()
                and fake.got[1] == []
                and fake.main_window.hidden)

    # 3) 编辑器顶栏「打开」按钮、Ctrl+O 菜单项与 open_requested 信号
    img = make_image(240, 160)
    ed = EditorWindow(img, [], None)
    ed.show()
    app.processEvents()
    opened: list = []
    ed.open_requested.connect(lambda: opened.append(1))
    ed._top_buttons["open"].click()
    file_texts = [a.text() for a in ed._menus["file"].actions()]
    pm = ed._top_buttons["open"].grab().toImage()
    ink = sum(1 for y in range(pm.height()) for x in range(pm.width())
              if pm.pixelColor(x, y).alpha() > 0
              and pm.pixelColor(x, y).red() < 200)
    ok3 = (
        "open" in ed._top_buttons
        and ed._top_buttons["open"].parent() is ed._top_dock
        and bool(opened)
        and any("打开图片" in x for x in file_texts)
        and ed._actions["file0"].shortcut().toString() == "Ctrl+O"
        and ink >= 45
    )

    # 4) 主窗口命令面板行 + 文件菜单项 + open_image_requested 信号
    with TemporaryDirectory(prefix="snaptool-open-mw-") as td:
        mw = MainWindow(make_icon(), Hotkey(), "rect", Path(td))
        mw.show()
        app.processEvents()
        hits: list = []
        mw.open_image_requested.connect(lambda: hits.append(1))
        row = mw._panel._rows.get("open_image")
        row.click()
        act = mw._actions.get("open_image")
        ok4 = (
            row is not None
            and row.title_label.text() == "打开图片"
            and bool(hits)
            and act is not None and "打开图片" in act.text()
            and act in mw._menus["file"].actions()
        )
        mw.hide()
        mw.deleteLater()
    ed.hide()
    ed.deleteLater()

    # 5) 主程序与编辑器接线（三入口 → 原生选图 → 载入）
    ok5 = (
        "open_image_requested.connect(self.open_image_dialog)" in src_snap
        and "editor.open_requested.connect(self.open_image_dialog)" in src_snap
        and "def open_image_dialog" in src_snap
        and "def open_image_path" in src_snap
        and "def ask_open_image_path" in src_snap
        and "def load_image_file" in src_snap
        and 'pick_file(t("打开图片")' in src_snap
        and "open_requested = Signal()" in src_ed
        and "self.open_requested.emit()" in src_ed
        and 'elif name == "打开":' in src_sd
    )

    # 6) 八语言词条完整
    keys = ("打开图片…\tCtrl+O", "打开图片", "打开图片…",
            "选择本机图片进入编辑器 · 抠图 / 去水印", "图片文件",
            "无法打开该图片：{path}")
    ok6 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
              and all("{path}" in s for s in _ROWS[k])
              for k in keys if "{path}" in k) and all(
        k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k])
        for k in keys if "{path}" not in k)

    record("V552 打开图片（读图/三入口/顶栏按钮/面板行/八语言）",
           all([ok1, ok1b, ok2, ok2b, ok3, ok4, ok5, ok6]),
           f"读图={ok1}/{ok1b} 打开={ok2}/{ok2b} 顶栏={ok3} "
           f"主窗口={ok4} 接线={ok5} 八语言={ok6}")


def test_v553_heal_refine_quality() -> None:
    """V553：修复画笔质量——涂抹区收紧 / 背景像素保留 / 实体兜底 / alpha 保留。"""
    import numpy as np
    from PySide6.QtGui import QImage
    import retouch

    szw, szh = 160, 120
    img = QImage(szw, szh, QImage.Format_ARGB32)
    img.fill(0xff000000)
    arr = np.frombuffer(img.bits(), dtype=np.uint8).reshape(szh, szw, 4)
    # 背景（BGRA：B=60 G=80 R=100）+ 半透明通道 200
    arr[:] = (60, 80, 100, 200)
    # 白色“水印”笔画（模拟文字：横线 + 两条竖线 + 短线）
    arr[45:53, 35:125, :3] = (245, 245, 245)
    arr[45:70, 55:63, :3] = (245, 245, 245)
    arr[45:70, 95:103, :3] = (245, 245, 245)
    arr[62:70, 75:83, :3] = (245, 245, 245)
    # 用户涂抹：包住整行文字的宽矩形
    mask = np.zeros((szh, szw), dtype=np.uint8)
    mask[36:80, 26:138] = 255
    painted_cnt = int((mask > 0).sum())

    # 1) 掩码收紧：核心应明显小于涂抹面积
    core = retouch.refine_mask(img, mask, "telea")
    ok1 = (core is not None and core.shape == mask.shape
           and 0 < int((core > 0).sum()) < 0.65 * painted_cnt
           and not (core[80:, :] > 0).any()
           and not (core[:, :26] > 0).any())
    # 笔画中心应落在收紧掩码里
    ok1b = bool(core is not None and core[49, 80] > 0 and core[55, 59] > 0)

    # 2) 修补结果：水印笔画被去掉；涂抹区内远离笔画的背景像素保持原样；
    #    alpha 保持不变；涂抹区外不变
    res = retouch.inpaint_mask(img, mask, "telea")
    ok2 = ok2b = ok2c = ok2d = False
    if res is not None:
        r = np.frombuffer(res.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        c = r[49, 80, :3].astype(int)
        ok2 = bool(c.max() < 190)                       # 白色水印已去除
        ok2b = bool(np.array_equal(r[40, 30, :3], arr[40, 30, :3]))   # 涂抹区内干净背景原样保留
        ok2c = bool(int(r[49, 80, 3]) == 200)           # alpha 保留
        ok2d = bool(np.array_equal(r[10, 10, :3], arr[10, 10, :3])
                    and np.array_equal(r[80:, :, :3], arr[80:, :, :3]))

    # 3) NS 算法同样有效
    res_ns = retouch.inpaint_mask(img, mask, "ns")
    ok3 = False
    if res_ns is not None:
        rn = np.frombuffer(res_ns.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        ok3 = bool(rn[49, 80, :3].astype(int).max() < 190
                   and np.array_equal(rn[40, 30, :3], arr[40, 30, :3]))

    # 4) 实体大块（整块掩码都是明显异物）：收紧无效时退回原掩码处理
    img2 = QImage(szw, szh, QImage.Format_ARGB32)
    img2.fill(0xff000000)
    a2 = np.frombuffer(img2.bits(), dtype=np.uint8).reshape(szh, szw, 4)
    a2[:] = (60, 80, 100, 255)
    a2[40:80, 40:80, :3] = (30, 30, 200)                # 红色实心方块
    m2 = np.zeros((szh, szw), dtype=np.uint8)
    m2[40:80, 40:80] = 255
    core2 = retouch.refine_mask(img2, m2, "telea")
    out2 = retouch.inpaint_mask(img2, m2, "telea")
    ok4 = bool(core2 is not None and int((core2 > 0).sum()) >= 0.9 * int((m2 > 0).sum()))
    ok4b = False
    if out2 is not None:
        o2 = np.frombuffer(out2.bits(), dtype=np.uint8).reshape(szh, szw, 4)
        p2 = o2[60, 60, :3].astype(int)
        ok4b = bool(p2[2] < 150 and abs(int(p2[0]) - 60) < 25)

    # 5) 细长擦除区（ROI 裁剪路径）与掩码尺寸不一致也能工作
    m3 = np.zeros((szh // 2, szw // 2), dtype=np.uint8)  # 通过最近邻放大到原图
    m3[20:24, 20:30] = 255
    out3 = retouch.inpaint_mask(img, m3, "telea")
    ok5 = bool(out3 is not None and out3.size() == img.size())

    record("V553 修复画笔质量（掩码收紧/背景保留/实体兜底/alpha）",
           all([ok1, ok1b, ok2, ok2b, ok2c, ok2d, ok3, ok4, ok4b, ok5]),
           f"收紧={ok1}/{ok1b} 修复={ok2}/{ok2b}/{ok2c}/{ok2d} NS={ok3} "
           f"实体={ok4}/{ok4b} 缩放掩码={ok5}")


def test_v554_watermark_unblend() -> None:
    """V554（VA55.1）：半透明水印反解——还原本底颜色与纹理 / 保留 alpha / 自动退回 inpaint / 画布 / 八语言。"""
    import numpy as np
    import cv2
    from PySide6.QtGui import QImage
    from snap_editor import Canvas
    from snapeditor import StylePanel, HEAL_HINT, HEAL_MSG_UNBLEND
    import retouch
    import matting
    from i18n import t, LANG
    from i18n_data import _ROWS

    W, H = 220, 150
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.zeros((H, W, 3), np.float32)          # BGR
    bg[..., 0] = 0.25 + 0.25 * (xx / W)
    bg[..., 1] = 0.35 + 0.25 * (yy / H)
    bg[..., 2] = 0.20 + 0.30 * np.sin((xx + yy) / 45.0)
    bg[40:95, 30:90] = (0.15, 0.45, 0.75)
    bg[55:120, 130:195] = (0.70, 0.35, 0.20)
    rng = np.random.default_rng(7)
    tex = rng.normal(0, 1, (H, W, 1)).astype(np.float32)
    tex = cv2.GaussianBlur(tex, (0, 0), 0.9).reshape(H, W, 1)
    bg = np.clip(bg + tex * 0.09, 0, 1).astype(np.float32)
    # 白色半透明水印（α=0.45，抗锯齿软边）
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(45, 45, 8, 80), (65, 55, 7, 40), (65, 110, 7, 55),
                         (85, 50, 7, 75), (105, 130, 6, 45), (30, 150, 7, 55)]:
        a[y:y + h, x:x + w] = 0.45
    a = cv2.GaussianBlur(a, (0, 0), 0.5)
    obs = np.clip(bg * (1 - a[..., None]) + 1.0 * a[..., None], 0, 1)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 180, np.uint8)])
    img = matting.bgra_to_qimage(bgra)
    sel = mask > 0

    # 1) 反解：自动路由到 unblend；还原底图颜色（误差远小于 inpaint）；纹理保留；alpha / 外部像素不变
    out, how = retouch.remove_mask(img, mask, "auto")
    ok1 = bool(out is not None and how == "unblend")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    resf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(resf - bg).mean(2)
    out_p = retouch.inpaint_mask(img, mask, "telea")
    rf = matting.qimage_to_bgra(out_p)[..., :3].astype(np.float32) / 255.0 if out_p is not None else resf
    err_p = np.abs(rf - bg).mean(2)
    mae = float(err[sel].mean())
    err95 = float(np.percentile(err[sel], 95))
    err_max = float(err[sel].max())
    # VA55.2 起主质量指标看 MAE/P95；色块硬边角落的个别最大值放宽到 0.25 以内
    ok2 = bool(mae < 0.02 and err95 < 0.08 and err_max < 0.25
               and mae * 2.5 < float(err_p[sel].mean()))
    std_rest = float(resf.mean(2)[sel].std())
    std_bg = float(bg.mean(2)[sel].std())
    ok3 = bool(0.85 <= std_rest / max(std_bg, 1e-6) <= 1.15)
    # VA55.4：允许涂抹边缘外扩 2px 清理笔画尖端；更远处像素必须不变
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [180]
               and np.array_equal(res[outside], bgra[outside]))
    # 直接调 unblend_mask 与显式 inpaint 方法
    ok5 = bool(retouch.unblend_mask(img, mask) is not None
               and retouch.remove_mask(img, mask, "telea")[1] == "inpaint")

    # 2) 非白 / 实体：自动退回 inpaint，不硬做白水印反解
    red = QImage(120, 120, QImage.Format_ARGB32)
    red.fill(0xff404040)
    ra = np.frombuffer(red.bits(), dtype=np.uint8).reshape(120, 120, 4)
    ra[50:70, 50:70, :3] = (0, 0, 255)
    m2 = np.zeros((120, 120), np.uint8)
    m2[48:72, 48:72] = 255
    out_r, how_r = retouch.remove_mask(red, m2, "auto")
    ok6 = bool(out_r is not None and how_r == "inpaint"
               and retouch.unblend_mask(red, m2) is None)
    if out_r is not None:
        rc = np.frombuffer(out_r.bits(), dtype=np.uint8).reshape(120, 120, 4)[60, 60, :3].astype(int)
        ok6 = bool(ok6 and rc.max() < 150)
    # 空掩码 / 全图掩码：返回失败
    ok7 = bool(retouch.unblend_mask(img, np.zeros((H, W), np.uint8)) is None
               and retouch.remove_mask(img, np.zeros((H, W), np.uint8), "auto") == (None, "")
               and retouch.remove_mask(img, np.full((H, W), 255, np.uint8), "auto") == (None, ""))

    # 3) 画布接入：默认自动、保存 alpha、状态提示走「已还原水印下方画面」、可撤销
    cv = Canvas(QImage(img), [])
    cv.resize(600, 600)
    cv.show()
    QApplication.processEvents()
    cv._set_tool("heal")
    QApplication.processEvents()
    sp = cv.style_panel
    ok8 = bool(cv._heal_method == "auto" and sp._heal_method_combo.currentData() == "auto"
               and sp._heal_method_combo.itemText(0) == t("自动")
               and sp._heal_method_combo.count() == 4
               and sp._heal_method_combo.itemData(1) == "ai")
    cv._heal_ensure_overlay()
    cv._heal_mask[sel] = 255
    cv._heal_has_mask = True
    applied = cv.apply_heal()
    QApplication.processEvents()
    out_base = matting.qimage_to_bgra(cv.base)
    ok9 = bool(applied and cv.style_panel._heal_tip.text() == t(HEAL_MSG_UNBLEND)
               and int(out_base[..., 3].min()) == 180
               and float(np.abs(out_base[..., :3].astype(np.float32) / 255.0 - bg).mean(2)[sel].mean()) < 0.02)
    cv.undo()
    QApplication.processEvents()
    ok10 = bool(np.array_equal(matting.qimage_to_bgra(cv.base)[..., :3], bgra[..., :3]))

    # 4) 面板：切回修补算法时显示 inpaint 提示（旧行为保留）
    cv._apply_style({"heal_method": "telea"})
    ok11 = bool(cv._heal_method == "telea")
    sp2 = StylePanel()
    sp2.set_state(None, {"color": None}, tool="heal")
    ok12 = bool(sp2._heal_method_combo.count() == 4
                and sp2._heal_method_combo.itemData(0) == "auto")

    # 5) 八语言
    keys = ("自动", HEAL_HINT, HEAL_MSG_UNBLEND)
    ok13 = all(k in _ROWS and len(_ROWS[k]) == 8 and all(_ROWS[k]) for k in keys)
    orig = LANG.preference
    ok14 = True
    try:
        for code in ("zh_TW", "en", "ja", "ko", "fr", "de", "es"):
            LANG.set_preference(code, persist=False)
            if sp2._heal_method_combo.itemText(0) != t("自动"):
                ok14 = False
            sp2.set_heal_status(HEAL_MSG_UNBLEND)
            if sp2._heal_tip.text() != t(HEAL_MSG_UNBLEND):
                ok14 = False
    finally:
        LANG.set_preference(orig, persist=False)

    record("V554 水印反解（还原颜色与纹理/保留alpha/自动退回/画布/八语言）",
           all([ok1, ok2, ok3, ok4, ok5, ok6, ok7, ok8, ok9, ok10, ok11, ok12, ok13, ok14]),
           f"路由={ok1} 还原={ok2} mae={mae:.4f} p95={err95:.4f} max={err_max:.4f} "
           f"inpaint_mae={float(err_p[sel].mean()):.4f} "
           f"纹理={ok3} ({std_rest:.3f}/{std_bg:.3f}) alpha不变={ok4} 显式={ok5} 兜底={ok6} "
           f"边界={ok7} 画布={ok8}/{ok9}/{ok10} 切换={ok11}/{ok12} 八语言={ok13}/{ok14}")


def test_v555_high_alpha_unblend() -> None:
    """V555（VA55.2）：高不透明度（α≈0.80）白色水印反解——不再退回 inpaint、
    清掉中性白残留与笔画毛边、保留 alpha 与涂抹区外像素、浅彩水印仍退回 inpaint。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    W, H = 260, 150
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    bg = np.zeros((H, W, 3), np.float32)                 # BGR
    boundary = 104 - 0.14 * yy                            # 黑块/橙底分界
    right = xx >= boundary
    bg[..., 0] = np.where(right, 0.08 + 0.10 * (xx / W), 0.045 + 0.02 * (yy / H))
    bg[..., 1] = np.where(right, 0.62 + 0.10 * (yy / H), 0.015)
    bg[..., 2] = np.where(right, 0.86 + 0.10 * (xx / W), 0.02)
    rng = np.random.default_rng(3)
    bg = np.clip(bg + rng.normal(0, 0.006, bg.shape).astype(np.float32), 0, 1).astype(np.float32)
    # 白色半透明水印 α=0.80：文字条 + 跨黑块/橙底分界的实体星形
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[96, 58], [120, 62], [106, 80], [122, 96],
                    [98, 92], [86, 104], [90, 80], [78, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + 1.0 * a[..., None], 0, 1).astype(np.float32)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 170, np.uint8)])
    img = matting.bgra_to_qimage(bgra)
    sel = mask > 0

    out, how = retouch.remove_mask(img, mask, "auto")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    rf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(rf - bg).mean(2)
    wm = sel & (a > 0.2)
    bars = wm & (xx >= 135)
    mae = float(err[sel].mean())
    bars_mae = float(err[bars].mean())
    bars_max = float(err[bars].max())
    ok1 = bool(out is not None and how == "unblend")
    ok2 = bool(mae < 0.02 and bars_mae < 0.012 and bars_max < 0.03)
    # 真值暗区（黑块）里不应留下白色亮斑/半透明残影
    dark = sel & (bg.mean(2) < 0.15)
    ok3 = bool(int((dark & (rf.mean(2) > 0.5)).sum()) == 0)
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [170]
               and np.array_equal(res[outside], bgra[outside]))
    ok5 = bool(retouch.unblend_mask(img, mask) is not None)

    # 浅蓝彩色水印：白水印近似方向不一致 → 自动退回 inpaint
    bg2 = np.full((60, 80, 3), 0.8, np.float32)
    a2 = np.zeros((60, 80), np.float32)
    a2[20:40, 20:60] = 0.5
    a2 = cv2.GaussianBlur(a2, (0, 0), 0.5)
    o2 = np.clip(bg2 * (1 - a2[..., None])
                 + np.array([1.0, 0.55, 0.2], np.float32) * a2[..., None], 0, 1)
    m2 = (cv2.dilate((a2 > 0.02).astype(np.uint8), np.ones((7, 7), np.uint8)) * 255).astype(np.uint8)
    b2 = np.dstack([(o2 * 255 + 0.5).astype(np.uint8), np.full((60, 80), 255, np.uint8)])
    img2 = matting.bgra_to_qimage(b2)
    ok6 = bool(retouch.unblend_mask(img2, m2) is None
               and retouch.remove_mask(img2, m2, "auto")[1] == "inpaint")

    record("V555 高不透明度水印反解（α≈0.80/清中性白残留/毛边/浅彩退回/alpha）",
           all([ok1, ok2, ok3, ok4, ok5, ok6]),
           f"路由={ok1} 还原={ok2} mae={mae:.4f} 文字区={bars_mae:.4f}/{bars_max:.4f} "
           f"无亮斑={ok3} alpha/外部={ok4} 显式={ok5} 浅彩退回={ok6}")


def test_v556_cross_edge_unblend() -> None:
    """V556（VA55.3）：水印跨过黑/黄均匀双色强边界——从外围拟合边界曲线、
    分侧重建背景，暗侧不留亮斑、亮侧不留暗影；渐变背景不误触发。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    H, W = 136, 298
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    curve = 129.0 - 0.43 * yy + 0.0007 * yy ** 2
    right = xx >= curve
    bg = np.zeros((H, W, 3), np.float32)
    bg[..., 0] = np.where(right, 0.94 + 0.02 * (xx / W), 0.012)
    bg[..., 1] = np.where(right, 0.66 + 0.04 * (yy / H), 0.033)
    bg[..., 2] = np.where(right, 0.14 + 0.02 * (xx / W), 0.039)
    rng = np.random.default_rng(11)
    bg = np.clip(bg + rng.normal(0, 0.003, bg.shape).astype(np.float32), 0, 1).astype(np.float32)
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[85, 58], [112, 62], [98, 80], [114, 96],
                    [90, 92], [78, 104], [82, 80], [70, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + a[..., None], 0, 1).astype(np.float32)
    mask = (cv2.dilate((a > 0.02).astype(np.uint8),
                       cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) * 255).astype(np.uint8)
    sel = mask > 0
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8), np.full((H, W), 170, np.uint8)])
    out, how = retouch.remove_mask(matting.bgra_to_qimage(bgra), mask, "auto")
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    rf = res[..., :3].astype(np.float32) / 255.0
    err = np.abs(rf - bg).mean(2)
    dark = sel & (xx < curve - 3)
    yellow = sel & (xx > curve + 3)
    mae = float(err[sel].mean())
    dark_mae = float(err[dark].mean())
    yellow_mae = float(err[yellow].mean())
    ok1 = bool(out is not None and how == "unblend" and retouch._edge_aware_bg(obs, sel) is not None)
    ok2 = bool(mae < 0.015 and dark_mae < 0.010 and yellow_mae < 0.010)
    ok3 = bool(int((dark & (rf.mean(2) > 0.35)).sum()) == 0
               and int((yellow & ((bg - rf).mean(2) > 0.06)).sum()) == 0)
    outside = ~cv2.dilate(sel.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.unique(res[..., 3]).tolist() == [170]
               and np.array_equal(res[outside], bgra[outside]))
    gh, gw = 80, 120
    gy, gx = np.mgrid[0:gh, 0:gw].astype(np.float32)
    grad = np.zeros((gh, gw, 3), np.float32)
    grad[..., 0] = 0.2 + 0.5 * gx / gw
    grad[..., 1] = 0.3 + 0.4 * gy / gh
    grad[..., 2] = 0.4
    gm = np.zeros((gh, gw), bool)
    gm[30:55, 40:85] = True
    ok5 = bool(retouch._edge_aware_bg(grad, gm) is None)

    record("V556 跨双色边界水印反解（分侧背景/无亮斑暗影/渐变不误触发/alpha）",
           all([ok1, ok2, ok3, ok4, ok5]),
           f"边界={ok1} mae={mae:.4f} 暗侧={dark_mae:.4f} 亮侧={yellow_mae:.4f} "
           f"无残留={ok3} alpha/外部={ok4} 无边界不误触发={ok5}")


def test_v557_open_image_no_duplicate() -> None:
    """V557（VA55.4）：打开图片防重复——选图框显示中 / 关闭后短时间内只弹一个框。"""
    from pathlib import Path
    import snap

    calls: list[int] = []

    class _FakeApp:
        _open_img_busy = False
        _last_open_img_ts = 0.0
        editor = None
        main_window = None

    fake = _FakeApp()
    orig = snap.ask_open_image_path

    def fake_ask(expected_dir, parent):
        calls.append(1)
        # 模拟原生对话框显示期间又收到两次 Ctrl+O / 积压事件
        snap.App.open_image_dialog(fake)
        snap.App.open_image_dialog(fake)
        return None

    snap.ask_open_image_path = fake_ask
    try:
        snap.App.open_image_dialog(fake)
        snap.App.open_image_dialog(fake)
    finally:
        snap.ask_open_image_path = orig
    ok1 = bool(len(calls) == 1 and not fake._open_img_busy)
    # 冷却期内再次触发仍被挡住
    snap.App.open_image_dialog(fake)
    ok2 = bool(len(calls) == 1)
    # 冷却结束后可正常再次打开
    fake._last_open_img_ts = 0.0
    snap.ask_open_image_path = fake_ask
    try:
        snap.App.open_image_dialog(fake)
    finally:
        snap.ask_open_image_path = orig
    ok3 = bool(len(calls) == 2 and not fake._open_img_busy)

    src = Path(__file__).with_name("snap.py").read_text(encoding="utf-8")
    ok4 = ("self._open_img_busy = False" in src
           and "if self._open_img_busy or now - self._last_open_img_ts" in src
           and "finally:\n            self._open_img_busy = False" in src)

    record("V557 打开图片防重复弹窗（重入锁/冷却/可再次打开）",
           all([ok1, ok2, ok3, ok4]),
           f"重入仅1次={ok1} 冷却拦截={ok2} 之后可打开={ok3} 源码接线={ok4}")


def test_v558_residual_tip_cleanup() -> None:
    """V558（VA55.4）：涂抹漏掉笔画尖端/淡边时不再留残字、白点与边界黑缺口。"""
    import numpy as np
    import cv2
    import retouch
    import matting

    H, W = 136, 298
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    curve = 129.0 - 0.43 * yy + 0.0007 * yy ** 2
    right = xx >= curve
    bg = np.zeros((H, W, 3), np.float32)
    bg[..., 0] = np.where(right, 0.94 + 0.02 * (xx / W), 0.012)
    bg[..., 1] = np.where(right, 0.66 + 0.04 * (yy / H), 0.033)
    bg[..., 2] = np.where(right, 0.14 + 0.02 * (xx / W), 0.039)
    rng = np.random.default_rng(11)
    bg = np.clip(bg + rng.normal(0, 0.003, bg.shape), 0, 1).astype(np.float32)
    # 白色半透明文字 + 跨边界星形（α=0.80）
    a = np.zeros((H, W), np.float32)
    for (y, x, h, w) in [(52, 140, 10, 12), (52, 160, 10, 6), (52, 172, 10, 10),
                         (52, 188, 10, 8), (52, 204, 10, 6), (52, 216, 10, 10),
                         (70, 140, 12, 8), (70, 154, 12, 6), (70, 166, 12, 12),
                         (70, 186, 12, 6), (70, 198, 12, 10), (70, 214, 12, 10)]:
        a[y:y + h, x:x + w] = 0.80
    pts = np.array([[85, 58], [112, 62], [98, 80], [114, 96],
                    [90, 92], [78, 104], [82, 80], [70, 66]], np.int32)
    cv2.fillPoly(a, [pts], 0.80)
    a = cv2.GaussianBlur(a, (0, 0), 0.45)
    obs = np.clip(bg * (1 - a[..., None]) + a[..., None], 0, 1).astype(np.float32)
    full = cv2.dilate((a > 0.02).astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    # 模拟用户涂抹稍紧、漏掉笔画尖端 3px
    mask = cv2.erode(full.astype(np.uint8),
                     cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (7, 7))) * 255
    bgra = np.dstack([(obs * 255 + 0.5).astype(np.uint8),
                      np.full((H, W), 170, np.uint8)])
    out, how = retouch.remove_mask(matting.bgra_to_qimage(bgra), mask, "auto")
    rf = matting.qimage_to_bgra(out)[..., :3].astype(np.float32) / 255.0 if out is not None else obs
    err = np.abs(rf - bg).mean(2)
    wm = full & (a > 0.2)
    # 涂抹区及其 2px 外扩范围不留亮白残点；黄底不留暗影；黑底不留亮斑
    zone = cv2.dilate(full.astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))) > 0
    dark = zone & (xx < curve - 3)
    yellow = zone & (xx > curve + 3)
    ok1 = bool(out is not None and how == "unblend")
    core = zone & (np.abs(xx - curve) > 4)
    ok2 = bool(float(err[wm].mean()) < 0.025
               and int((core & (err > 0.08)).sum()) < 20)
    ok3 = bool(int((dark & (rf.mean(2) > 0.35)).sum()) == 0
               and int((yellow & ((bg - rf).mean(2) > 0.06)).sum()) == 0)
    res = matting.qimage_to_bgra(out) if out is not None else bgra
    outside = ~cv2.dilate((mask > 0).astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
    ok4 = bool(np.array_equal(res[..., 3], bgra[..., 3])
               and np.array_equal(res[..., :3][outside], bgra[..., :3][outside]))
    record("V558 漏涂笔画尖端清理（残字/白点/边界/alpha）",
           all([ok1, ok2, ok3, ok4]),
           f"路由={ok1} 残差={ok2} mae={err[wm].mean():.4f} 无亮斑暗影={ok3} alpha/外部={ok4}")


def test_v559_ai_inpaint():
    """V559（VA56.0-AI）：本机 LaMa 修补——纹理背景保细节、纯色不误触发、异步接线。"""
    import numpy as np
    import cv2
    import ai_inpaint, retouch, matting
    from snapeditor import HEAL_MSG_AI, HEAL_MSG_AI_RUNNING, StylePanel
    from i18n import t
    from i18n_data import LANGS, _ROWS

    # 1) 模型随包资源 + spec + 八语言
    spec_txt = open("SnapTool.spec", encoding="utf-8").read()
    ok1 = bool(ai_inpaint.model_available() and "assets/lama_inpaint.onnx" in spec_txt)
    keys = ("AI 智能修补", HEAL_MSG_AI_RUNNING, HEAL_MSG_AI)
    ok1b = all(k in _ROWS and len(_ROWS[k]) == len(LANGS) and all(_ROWS[k]) for k in keys)

    # 2) 合成带文字/表格线的截图 + 半透明白水印（压住文字）
    H, W = 140, 260
    bg = np.full((H, W, 3), 244.0, np.float32)
    bg[:24, :] = (40.0, 52.0, 76.0)             # BGR 顶栏
    for y in range(36, H - 10, 20):
        cv2.line(bg, (10, y), (W - 10, y), (170, 175, 185), 1)
    for x in (90, 180):
        cv2.line(bg, (x, 36), (x, H - 10), (170, 175, 185), 1)
    cv2.putText(bg, "12,480.50", (20, 60), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (40, 40, 40), 1, cv2.LINE_AA)
    cv2.putText(bg, "OK", (195, 60), cv2.FONT_HERSHEY_SIMPLEX,
                0.55, (40, 120, 40), 1, cv2.LINE_AA)
    a = np.zeros((H, W), np.float32)
    a[42:92, 28:132] = 0.75
    a[50:84, 118:210] = 0.75
    obs = np.clip(bg * (1.0 - a[..., None]) + 255.0 * a[..., None], 0, 255)
    obs_u8 = (obs + 0.5).astype(np.uint8)
    mask = cv2.dilate((a > 0.02).astype(np.uint8),
                      cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))) > 0
    ok2 = bool(ai_inpaint.should_use_ai(obs_u8, mask)
               and not ai_inpaint.should_use_ai(
                   np.full((H, W, 3), 200, np.uint8), mask))

    alpha_ch = np.full((H, W), 180, np.uint8)
    bgra = np.dstack([obs_u8, alpha_ch])
    q = matting.bgra_to_qimage(bgra)
    out_ai, how_ai = retouch.remove_mask(q, (mask * 255).astype(np.uint8), "auto")
    out_va, how_va = retouch.remove_mask(q, (mask * 255).astype(np.uint8), "unblend")
    if out_ai is None or out_va is None:
        ok3 = False
        mae_ai = mae_va = 9.9
    else:
        r_ai = matting.qimage_to_bgra(out_ai)[..., :3].astype(np.float32)
        r_va = matting.qimage_to_bgra(out_va)[..., :3].astype(np.float32)
        e_ai = np.abs(r_ai - bg).mean(2) / 255.0
        e_va = np.abs(r_va - bg).mean(2) / 255.0
        mae_ai, mae_va = float(e_ai[mask].mean()), float(e_va[mask].mean())
        outside = ~cv2.dilate(mask.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool)
        res = matting.qimage_to_bgra(out_ai)
        ok3 = bool(how_ai == "ai" and mae_ai < mae_va and mae_ai < 0.06
                   and np.array_equal(res[..., 3], bgra[..., 3])
                   and np.array_equal(res[..., :3][outside], bgra[..., :3][outside]))

    # 3) 异步 UI 接线 + 下拉框选项
    src = open("snap_editor.py", encoding="utf-8").read()
    sp = StylePanel()
    sp.set_state(None, {"color": None}, tool="heal")
    cb = sp._heal_method_combo
    ok4 = bool("_AiHealWorker" in src and "_start_heal_ai" in src
               and cb.count() == 4 and cb.itemData(1) == "ai"
               and cb.itemText(1) == t("AI 智能修补"))

    record("V559 本机 AI 修补（纹理保细节/纯色不误触发/异步接线/八语言）",
           all([ok1, ok1b, ok2, ok3, ok4]),
           f"模型={ok1} 八语言={ok1b} 判据={ok2} AI={how_ai}/{mae_ai:.4f} "
           f"反解={how_va}/{mae_va:.4f} 接线={ok4}")


if __name__ == "__main__":
    from PySide6.QtWidgets import QApplication


    print("=" * 66)
    print("窗口化编辑器离屏自测")
    print("=" * 66)

    app = QApplication.instance() or QApplication(sys.argv)

    # V53：历史测试直接调用高级功能（旋转/放缩/箭头/长截图），
    # 注入已授权态让闸门放行；Stage BD 会单独切到未授权态验证锁定。
    from license_core import set_pro_override
    set_pro_override(True)

    test_canvas()
    test_overlay()
    test_editor_window()
    test_quit_silent()
    test_line_ocr()
    test_image_transform()
    test_pen_arrows()
    test_single_instance()
    test_toolbar_transform()
    test_line_and_icons()
    test_capture_hygiene_and_curve_arrows()
    test_undo_rotate_icons()
    test_mirror_icons()
    test_about_and_app_icon()
    test_i18n()
    test_long_capture()
    test_long_capture_v17()
    test_mosaic_style_panel()
    test_v19_features()
    test_v20_long_capture_quality()
    test_v21_shape_corner_resize()
    test_v22_shape_rotation()
    test_v23_text_background()
    test_v24_text_input_position()
    test_v25_bundle_size()
    test_v26_copy_button()
    test_v27_copy_closes_windows()
    test_v28_warmup_and_input_gate()
    test_v31_sticky_tools_and_single_instance()
    test_v32_pen_smoothing()
    test_v33_pen_smooth_levels()
    test_v34_pin_to_desktop()
    test_v35_window_capture_accuracy()
    test_v36_ocr_multiline_and_cursor()
    test_v37_pen_arrow_joint()
    test_v38_layout_redesign()
    test_v39_menu_buttons_and_panel_window()
    test_v40_icon_bar_round_text_and_table_copy()
    test_v41_top_style_dropdown_icons_and_wrapped_cells()
    test_v42_confirm_at_cursor_and_top_dock()
    test_v43_confirm_order_and_ok_under_cursor()
    test_v44_no_angle_toolbar_and_pro_marks()
    test_v45_flat_top_buttons_and_zoom_fit()
    test_v46_scroll_stitch_robustness()
    test_v47_default_split_rows()
    test_v48_about_cleanup()
    test_v51_long_capture_restore_scroll()
    test_v511_version_in_about()
    test_v521_recording_settings()
    test_v522_shot_start_and_dir_dialog()
    test_v523_help_browser_and_native_dialog()
    test_v524_native_folder_picker()
    test_v525_cursor_and_open_folder()
    test_v526_clipboard_copy()
    test_v526_clipboard_native_ptr()
    test_v53_license()
    test_v531_invite_and_daily_free()
    test_invite_tool_date_picker()
    test_machine_code_stability()
    test_v532_about_license_tabs()
    test_v54_shape_clip_matting()
    test_w_delete_boolean()
    test_v543_contact_email()
    test_v543_save_and_transparency()
    test_v545_check_update()
    test_v548_outline_guided_matting()
    test_v549_magnetic_lasso()
    test_v550_hybrid_edge_and_bool_range()
    test_v551_heal_brush()
    test_v552_open_image_file()
    test_v553_heal_refine_quality()
    test_v554_watermark_unblend()
    test_v555_high_alpha_unblend()
    test_v556_cross_edge_unblend()
    test_v557_open_image_no_duplicate()
    test_v558_residual_tip_cleanup()
    test_v559_ai_inpaint()

    print("=" * 66)
    failed = [n for n, s, _ in results if s == FAIL]
    print(f"合计 {len(results)} 项，失败 {len(failed)} 项")
    if failed:
        print("失败项：" + "、".join(failed))
    sys.exit(1 if failed else 0)

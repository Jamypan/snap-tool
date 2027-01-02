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

import sys

from selftest_common import FAIL, results

from selftest_ui_core import (
    test_canvas, test_overlay, test_editor_window, test_quit_silent, test_line_ocr, test_image_transform,
    test_pen_arrows, test_single_instance, test_toolbar_transform, test_line_and_icons, test_capture_hygiene_and_curve_arrows, test_undo_rotate_icons,
    test_mirror_icons, test_about_and_app_icon, test_i18n,
)
from selftest_long_capture import (
    test_long_capture, test_long_capture_v17, test_mosaic_style_panel, test_v19_features, test_v20_long_capture_quality,
)
from selftest_shapes_v21 import (
    test_v21_shape_corner_resize, test_v22_shape_rotation, test_v23_text_background, test_v24_text_input_position, test_v25_bundle_size,
)
from selftest_v26_v34 import (
    test_v26_copy_button, test_v27_copy_closes_windows, test_v28_warmup_and_input_gate, test_v31_sticky_tools_and_single_instance, test_v32_pen_smoothing, test_v33_pen_smooth_levels,
    test_v34_pin_to_desktop,
)
from selftest_v35_v42 import (
    test_v35_window_capture_accuracy, test_v36_ocr_multiline_and_cursor, test_v37_pen_arrow_joint, test_v38_layout_redesign, test_v39_menu_buttons_and_panel_window, test_v40_icon_bar_round_text_and_table_copy,
    test_v41_top_style_dropdown_icons_and_wrapped_cells, test_v42_confirm_at_cursor_and_top_dock,
)
from selftest_v43_v525 import (
    test_v43_confirm_order_and_ok_under_cursor, test_v44_no_angle_toolbar_and_pro_marks, test_v45_flat_top_buttons_and_zoom_fit, test_v46_scroll_stitch_robustness, test_v47_default_split_rows, test_v48_about_cleanup,
    test_v51_long_capture_restore_scroll, test_v511_version_in_about, test_v521_recording_settings, test_v522_shot_start_and_dir_dialog, test_v523_help_browser_and_native_dialog, test_v524_native_folder_picker,
    test_v525_cursor_and_open_folder,
)
from selftest_v526_v532 import (
    test_v526_clipboard_copy, test_v526_clipboard_native_ptr, test_v53_license, test_v531_invite_and_daily_free, test_machine_code_stability, test_invite_tool_date_picker,
    test_v532_about_license_tabs,
)
from selftest_v54_v545 import (
    test_v54_shape_clip_matting, test_w_delete_boolean, test_v543_contact_email, test_v543_save_and_transparency, test_v545_check_update,
)
from selftest_v548_v559 import (
    test_v548_outline_guided_matting, test_v549_magnetic_lasso, test_v550_hybrid_edge_and_bool_range, test_v551_heal_brush, test_v552_open_image_file, test_v553_heal_refine_quality,
    test_v554_watermark_unblend, test_v555_high_alpha_unblend, test_v556_cross_edge_unblend, test_v557_open_image_no_duplicate, test_v558_residual_tip_cleanup, test_v559_ai_inpaint,
)
from selftest_v562_fixes import (
    test_v562_mix_matte_heal, test_v562_magnetic_band_and_add_subject,
)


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
    test_v562_mix_matte_heal()
    test_v562_magnetic_band_and_add_subject()

    print("=" * 66)
    failed = [n for n, s, _ in results if s == FAIL]
    print(f"合计 {len(results)} 项，失败 {len(failed)} 项")
    if failed:
        print("失败项：" + "、".join(failed))
    sys.exit(1 if failed else 0)

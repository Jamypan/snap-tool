# V54 实施规格：多边形绘制 / 形状裁剪 / 智能抠图

> 给承接 Agent 的实施说明。目标是在现有窗口化截图编辑器里加入三个功能，并接入授权闸门。
> 本文自包含：决策、界面、代码接口、实施顺序、验收标准都在里面。
> 基线版本 V53.5；基线自测 `selftest_editor.py` 496 项全过。
> 状态：**仅完成静态 UI 设计，程序代码一行未改。**

---

## 0. 已定决策（用户已拍板，不要改）

| 项 | 决定 |
|---|---|
| 自动抠图算法 | **本机算法**（不联网、不上传、不依赖新模型）。已确认环境有 `cv2 4.10`，`cv2.grabCut` 可用；建议 GrabCut + 保留/擦除笔刷修正 |
| 裁剪、抠图归属 | **高级功能**，走 `lic_gate.require_pro()` 闸门 |
| 多边形绘制归属 | 用户未指定；本稿按**基础功能**处理（它是绘制工具，与现有矩形/椭圆同级）。若承接时用户改口，以用户为准 |
| 界面风格 | 沿用编辑器现有奶油白 Dock + 右侧浮动样式面板（不要另起视觉语言） |
| 图标按钮规范 | **所有图标按钮纯图标、不带任何文字标签**（对齐真实编辑器 `setIcon` + tooltip 的做法）；文字只在悬停 tooltip 里出现。新功能用橙色图标，高级功能用金色图标 + 右下小圆点区分。右侧面板是文字控件，不受此约束 |
| 功能落点 | **窗口化编辑器**（`snap_editor.py` 的 `EditorWindow`）；截屏遮罩里的 Overlay 阶段先不动 |

**待用户确认（文档不擅自决定）**：
- 版本号。当前 V53.5，新增三个功能建议升 V54.0，但用户尚未明确指定。
- 自动抠图"本机算法"若用户实际想要模型方案（onnxruntime 环境也有），需回头确认。

---

## 1. 静态设计稿（界面长什么样，照着做）

目录：`ui-design/M-shape-tools/`

| 文件 | 内容 |
|---|---|
| `预览.html` | 汇总页，先看这个 |
| `m1.html` / `png/m1.png` | 多边形绘制：锚点可拖、边转贝塞尔、蓝色控制柄、右侧样式面板 |
| `m2.html` / `png/m2.png` | 形状裁剪：保留内部/保留外部、羽化、透明棋盘格 |
| `m3.html` / `png/m3.png` | 智能抠图：一键抠图、保留/擦除笔刷、边缘优化 |
| `m4.html` / `png/m4.png` | 交互说明 6 卡 |
| `_style.css` | 共享样式（配色变量见文件头） |

三个工具在底部 Dock 的位置：**多边形 → 裁剪 → 抠图**，紧跟在"椭圆"之后、"箭头"之前；裁剪/抠图为高级功能，图标金色 + 右下小圆点（不再用文字角标）。**Dock 与顶栏的按钮一律纯图标、无文字标签**，名称放 tooltip——这是 2026-11-30 用户明确要求、并与真实编辑器 `toolbar_icon()` + `setToolTip()` 的做法保持一致，实现时不要给工具按钮加文字。右侧面板参数按设计稿的控件与文案实现。

---

## 2. 代码接口地图（已核对 V53.5 实际代码，行号供定位）

### 2.1 核心文件

| 文件 | 角色 |
|---|---|
| `snapeditor.py` | 标注数据 + 绘制 + 工具栏 + 样式面板 + 遮罩 Overlay（约 5000 行） |
| `snap_editor.py` | 窗口化编辑器 `Canvas` / `EditorWindow`（约 2000 行）— **本次主战场** |
| `lic_gate.py` | 高级功能闸门 `require_pro(parent)` |
| `license_core.py` | 授权态 `is_pro()` / `consume_free_use()` |
| `lic_ui.py` | 授权页 `PRO_FEATURES` 列表 |
| `i18n_data.py` | 8 语言词条 `_ROWS`，key 用简体中文原文 |
| `snapui.py` | `APP_VERSION`、帮助 HTML |
| `selftest_editor.py` | 离屏自测，58 个 `test_*` 函数，入口在文件末尾 `if __name__ == "__main__"` |

### 2.2 关键锚点（文件:行 → 说明）

**标注与绘制（`snapeditor.py`）**
- `752` `class Shape` — 标注数据类。新增多边形/贝塞尔字段在这里加。现有字段：`kind`、`color`、`width`、`line_style`、`rect`、`start`、`end`、`points`（pen 用）、`fill_color`、`angle` 等。
- `411` `TOOLS` — 工具清单，现为 rect/ellipse/arrow/line/pen/mosaic/text。加 `("polygon", "多边形")` 等。
- `548` `_draw_icon()` — 矢量图标分发（`elif name == "rect"` 等）。新工具图标在这里画。
- `1142` `draw_shape()` / `1163` `_draw_shape_raw()` — 标注绘制总入口，按 `kind` 分派。新形状在这里加分支。
- `1318` `class StylePanel` — 浮动样式面板；`1797` `set_state(shape, defaults)` — 按类型显隐控件。新面板控件在这里挂。
- `2723` `class Toolbar` — 工具条；`2868` `_apply_phase()` 决定 dock 阶段显示哪些按钮；`2985` `_on_tool()` 处理粘滞工具（再次点同一工具回 select）。
- `4643` `compose()` — 合成最终图像（遮罩侧）。

**窗口编辑器（`snap_editor.py`）**
- `117` `class Canvas` — 画布；`361` `_set_tool()` 工具切换；`1458` `compose()` — **透明裁剪/抠图最终落在这里**：现为 `QImage(Format_ARGB32_Premultiplied)` + `fill(Qt.transparent)` + `drawImage(base)` + 遍历 shapes。裁剪要在这之前对 base 应用 alpha 遮罩。
- `1513` `class EditorWindow` — 无边框编辑器外壳；`1574` `resize(1140,760)`。
- `280-305` — **高级功能调用范例**：`zoom_in/out/actual/fit`、`wheelEvent` 里 `if not require_pro(self): return`。裁剪/抠图照抄这个模式。

**门禁与文案**
- `lic_gate.py:42` `require_pro(parent) -> bool` — 已授权或当日免费次数未用完返回 True；否则打开「关于/授权与升级」并回 False。
- `lic_ui.py:31` `PRO_FEATURES` — 现 7 项。裁剪/抠图加入后变 **9 项**。
- `i18n_data.py` — 8 语言词条，`_ROWS[key] = (zh_CN, zh_TW, en, ja, ko, fr, de, es)`。
- `snap.py:284` `save_qimage(img, path)` — 按后缀选 PNG/JPG 保存。透明区域靠 PNG 保留。

**自测**
- `selftest_editor.py:8405` 起 `if __name__ == "__main__"`；新增测试函数后必须在末尾按 `test_v54_xxx()` 注册，否则不跑。
- 自测开头注入 `set_pro_override(True)` 让历史测试跳过闸门；Stage BD/BF 单独测未授权态。

### 2.3 "7 项 → 9 项"必须同步的位置（漏了自测会挂、文案会自相矛盾）

```
i18n_data.py:1698  专业版 7 项高级功能 · 一机一码
i18n_data.py:1718  专业版未激活 · 7 项高级功能已锁定，基础功能不受影响
i18n_data.py:1874  授权说明长句（列了 7 个功能名）
i18n_data.py:1934  专业版包含 7 项高级功能
i18n_data.py:1952  已解锁专业版 · 永久授权 · 无需联网 · 7 项高级功能全部可用
lic_gate.py:4      模块 docstring "7 项高级功能"
lic_ui.py:4/64/89/225/333
selftest_editor.py:8153/8161/8168/8221/8222
snapui.py:250      帮助 HTML 里的功能列表
snapui.py:439/445  状态条文案
README.md:82/83    版本历史里的"7 项"表述（历史记录，建议保留原样，是史实）
README.md:393      lic_gate.py 说明行"7 项高级功能的统一闸门"
```
注意：这些 key 是简体中文原文，改 key 就要同步改调用点和 8 语言值。**更稳妥的做法**：保留原 key 文案里的"7 项"不动会造成虚假说明，所以应整体改为"9 项"并更新 8 语言值；或把功能数抽成常量动态格式化（工作量大，自行取舍）。自测 BF3/BF4 等断言写死了"7 项"，必须同步改。

---

## 3. 功能实施规格

### 功能一：多边形绘制 + 锚点编辑 + 贝塞尔边

**交互（照 m1.html / m4 卡 01-03）**
1. 选"多边形"工具 → 画布上逐点左键放顶点；双击 / 回到起点 / 回车闭合；Esc 放弃。
2. 闭合后是普通封闭标注：选中显示每个顶点的方形锚点，拖动锚点改位置（不重画）。
3. 选中锚点可设"平滑 / 尖角"。
4. 双击某条边 → 该边从直线变曲线，两端出现蓝色圆形控制柄；拖控制柄改曲率。可单条转，也可"所有边转曲线"。
5. 面板可设填充色、填充透明度、边类型（直线/曲线）。

**数据结构建议**
- `Shape.kind = "polygon"`。
- 顶点存 `points: list[QPoint]`（现被 pen 用，polygon 复用，注意语义）。
- 新增字段：`closed: bool = True`、`smooth_flags: list[bool]`（每点平滑/尖角）、`curved_edges: dict[int, tuple[QPointF,QPointF]]`（边索引 → 两端控制点）、`fill_color` 复用。
- 兼容约束：`Shape` 是 dataclass，加字段必须带默认值，否则现有构造点全炸。

**代码落点**
- `snapeditor.py:752` 加字段；`411` 加工具；`548` 加图标；`1142/1163` 加绘制分支（QPainterPath + `quadTo`/`cubicTo`）；`1318/1797` 加面板控件与显隐。
- `snap_editor.py:361` `_set_tool` 加 polygon 的绘制状态；鼠标按下/移动/双击事件里实现放点、拖锚点、拖控制柄。
- 命中测试：现有 `_hit_handle()`（`snapeditor.py:3864`）、`_hit_arrow_endpoint()` 只管矩形四角与箭头端点，需新增锚点/控制柄命中。
- 撤销：进现有撤销栈（参考 `shape` 快照机制 `snapeditor.py:3806`）。

**验收**
- 逐点画闭合多边形；拖锚点顶点跟着走；双击边变曲线并出控制柄；拖控制柄曲率变化；平滑/尖角切换生效；填充色/透明度生效；Ctrl+Z 可逐步撤销；不影响现有 7 种工具。

---

### 功能二：形状裁剪（高级）

**交互（照 m2.html / m4 卡 04）**
1. 选中任意封闭区域（矩形 / 椭圆 / 多边形 / 贝塞尔曲线）。
2. 面板选"保留内部（剪掉外部）"或"保留外部（剪掉内部）"。
3. 边缘羽化滑块（0 = 硬边）。
4. 点"应用裁剪" → 去掉的部分变透明棋盘格；"撤销裁剪"可恢复。
5. PNG 保存保留透明；JPG 自动填白（界面已写明，实现要一致）。

**实现要点**
- 裁剪本质是给 `Canvas.base` 加 alpha 遮罩。建议在 `snap_editor.py:1458` `compose()` 之前处理：用 `QPainterPath` 构造封闭区域，`QImage` 上按路径置 alpha=0（羽化用 `QPainterPathStroker` + 模糊，或 Qt 的 `QPainter` 抗锯齿近似）。
- 保留内部 vs 保留外部 = 遮罩取反。
- 撤销：把裁剪前的 base 存进撤销栈。
- **门禁**：入口处 `if not require_pro(self): return`（照 `snap_editor.py:280`）。注意免费次数消耗发生在每次尝试，符合现有机制。

**验收**
- 矩形/椭圆/多边形三种封闭区域都能裁；两种保留方式都正确；透明区在画布显示棋盘格、导出 PNG 真透明、导出 JPG 填白；羽化可调；未授权时用完免费次数弹出授权页且不执行裁剪；已授权直接执行。

---

### 功能三：智能抠图（高级，本机算法）

**交互（照 m3.html / m4 卡 05）**
1. 点"一键自动抠图" → 本机算法分离主体/背景，背景变透明。
2. 手动修正："保留"笔刷（绿）补回误删的主体边缘，"擦除"笔刷（红）擦掉残留背景；笔刷大小可调。
3. 边缘优化："细化边缘"、"去白边"、边缘平滑滑块。
4. 点"完成抠图"落地；可撤销。
5. 面板写明"抠图在本机完成，不联网、不上传图片"。

**技术路线（本机，已验证环境）**
- `cv2 4.10` + `cv2.grabCut` 可用。建议：QImage → numpy（BGRA）→ GrabCut（矩形初始化，取图像中心 80% 或用户先框一个粗框）→ 得到 mask → 写回 alpha 通道 → numpy → QImage。
- 保留/擦除笔刷 = 在 mask 上画 `cv2.GC_FGD` / `cv2.GC_BGD` 粗标，再跑一次 GrabCut（`GC_INIT_WITH_MASK`）。
- 去白边 = 对 alpha 边缘做腐蚀 + 颜色去溢色；边缘平滑 = 小半径高斯/形态学。
- 全程本地 numpy 运算，不新增依赖、不联网。若 GrabCut 效果不达标，可在本地再叠加 `scipy`（已装）做细化；**不要**引入 rembg（未安装）或联网模型。

**代码落点**
- 新建 `matting.py`（或 `recorder/` 之外的独立模块）封装 `auto_matting(qimage) -> qimage`、`refine_mask(...)`。放项目根目录，便于自测导入。
- `snap_editor.py` 面板按钮接 `require_pro` + 调 matting；画布显示透明棋盘格；结果进撤销栈。
- `SnapTool.spec` 已含 cv2/numpy，无需改打包配置（但打包后要实测 GrabCut 正常）。

**验收**
- 一键抠图能分出主体与透明背景；保留/擦除笔刷实时生效；边缘优化生效；撤销可回到原图；导出 PNG 透明、JPG 填白；未授权闸门生效；全程无网络请求（可在代码里 grep 确认没有 urllib/requests 调用）。

---

## 4. 实施顺序建议（每步可独立验收）

1. **数据与绘制层**：`Shape` 加字段 + `TOOLS` 加工具 + 图标 + `draw_shape` 分支。先让"多边形"能画出来。
2. **编辑交互**：锚点拖动、平滑/尖角、边转贝塞尔、控制柄拖动、命中测试、撤销。
3. **样式面板**：按设计稿加多边形/裁剪/抠图三组控件与 `set_state` 显隐。
4. **裁剪**：路径遮罩 + 两种保留 + 羽化 + compose 落地 + 撤销 + 门禁。
5. **抠图**：`matting.py` 本机算法 + 笔刷 + 边缘优化 + 门禁。
6. **文案与授权**：7→9 项全量同步（见 2.3），8 语言词条，帮助文档与 README。
7. **版本号**：用户确认后再改 `snapui.py:69` 的 `APP_VERSION` 与自测断言。
8. **自测**：新增 Stage V54 测试，跑全量 496+ 项全绿。

---

## 5. 自测要求（承接 Agent 必做）

在 `selftest_editor.py` 新增 `test_v54_shape_clip_matting()`，至少覆盖：

- **多边形**：构造 polygon Shape，断言 `draw_shape` 不抛异常；锚点拖动改坐标；`curved_edges` 写入后路径含曲线段；`Shape` 新增字段有默认值（兼容旧构造）。
- **裁剪**：矩形/椭圆/多边形三种区域生成遮罩；保留内部/外部 alpha 结果相反；透明像素 alpha=0；撤销恢复。
- **抠图**：用一张纯色背景 + 明显主体的测试图跑 `auto_matting`，断言背景 alpha≈0、主体 alpha>0；笔刷修正改变 mask；无网络调用。
- **门禁**：`set_pro_override(False)` + 用尽免费次数后，裁剪/抠图入口不执行（可用 mock 计数）；已授权时执行。
- **文案**：8 语言新词条齐全（照 Stage O 的校验方式）；9 项功能清单一致。
- **版本**：若改版本，断言 `APP_VERSION` 与新值一致。

末尾注册：`test_v54_shape_clip_matting()` 加进 `if __name__ == "__main__"` 的调用序列。
跑法：`"C:/Users/Administrator/.workbuddy/binaries/python/envs/default/Scripts/python.exe" selftest_editor.py`，要求失败 0 项。

---

## 6. 风险与注意事项

1. **`Shape` 加字段必须带默认值** — 否则几十处现有构造点全炸。
2. **两个 Overlay 要分清** — `snapeditor.py` 的遮罩 Overlay 与 `snap_editor.py` 的窗口 Canvas 各有 `compose` / `paintEvent`；本次只改窗口编辑器，别误改遮罩。
3. **粘滞工具** — `Toolbar._on_tool`（`snapeditor.py:2985`）重复点同一工具会回 select；新工具要兼容这个逻辑。
4. **透明保存** — `save_qimage` 按后缀选格式；JPG 不支持 alpha，必须Qt 自动填白或在保存前合成白底，行为要和设计稿文案一致。
5. **GrabCut 初始化** — 纯 GrabCut 对复杂背景效果有限；先用粗框初始化，再靠笔刷修正，别承诺"一次完美"。
6. **自测注入授权态** — 历史测试靠 `set_pro_override(True)` 放行；新增测试若测未授权态要显式切回并恢复，避免污染后续用例。
7. **别动授权系统本体** — 只需在入口调用 `require_pro`，不要改 `license_core.py` 的验签逻辑。

---

## 7. 交付检查清单（完成前逐条打勾）

- [ ] 三个工具出现在底部 Dock，图标、位置与设计稿一致
- [ ] 多边形：画/拖锚点/边转曲线/控制柄/平滑尖角/填充透明度全部可用
- [ ] 裁剪：三种封闭区域 + 保留内部/外部 + 羽化 + 撤销 + 透明
- [ ] 抠图：一键本机抠图 + 保留/擦除笔刷 + 边缘优化 + 撤销
- [ ] 裁剪/抠图走 `require_pro` 闸门，未授权用完免费次数弹授权页
- [ ] 功能清单从 7 项更新到 9 项，全项目文案一致（见 2.3）
- [ ] 8 语言词条齐全，无中文残留
- [ ] 版本号经用户确认后更新
- [ ] 全量自测 0 失败，新增 Stage V54 测试已注册并运行
- [ ] 导出 PNG 透明、JPG 填白
- [ ] 打包 exe 后实测三功能正常（尤其 GrabCut 在冻结环境）

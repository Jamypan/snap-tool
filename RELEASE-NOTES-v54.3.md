# 截屏助手 SnapTool VA54.3

**[中文](#中文) · [English](#english)**

---

## 中文

Windows 上一款**纯本地的截图 / 长截图 / 标注 / OCR / 抠图 / 录屏**工具。绿色免安装，解压即用，不联网上传，无水印。

### 本次更新（相对 v51.1 是一个大版本跨度）

**新增录屏**
- 框选 / 窗口 / 全屏三种录制方式，默认热键 F9，支持暂停
- 系统声、麦克风、鼠标指针、摄像头画中画可分别开关
- 支持导出 MP4 或 GIF

**新增离线授权（不影响基础使用）**
- 截图、标注等基础功能**一直免费、不限次**
- 长截图、OCR 取字、旋转镜像、端点箭头、透明色、画布缩放、录屏等高级功能需要激活
- 未激活时每天仍有免费试用次数，跨日自动重置
- 机器码本地生成、不联网；授权文件带签名，防篡改

**抠图升级**
- 内置 U²-Net 轻量 AI 模型（约 4.4MB，完全离线），自动识别主体、保留发丝软边
- 绿笔刷加选、红笔刷减选，边画边更新
- 模型缺失时自动回退 GrabCut，不会用不了

**编辑能力加强**
- 多边形绘制：逐点闭合、锚点可拖、贝塞尔曲线调曲率
- 形状裁剪：保留内部 / 外部、羽化、透明棋盘格预览
- 抠图后支持保留 / 擦除笔刷、细化边缘、去白边

**其他修复**
- 修复抠图结果粘到其他软件后透明区域变黑
- 修复「另存为」对话框偶发挂起
- 修复点「导入 license.dat」程序卡死
- 修复窗口录屏实际启动的是框选录屏
- 授权页第 2 步改为直接显示作者邮箱，点一下就能发邮件申请激活码（不再写死购买链接）
- 应用图标更新为新版橙色剪刀样式

### 限时激活码（免费解锁全部高级功能）

```
ST-INV.20270105000000-4f3821b8f66c83b2
```

**兑换截止：2027 年 1 月 5 日 00:00。兑换成功后，这台电脑上永久有效。**

使用方法（**不需要机器码**）：

1. 打开 SnapTool，点主窗口「**关于**」（或托盘菜单「关于…」）
2. 切到「**授权与升级**」标签
3. 把上面的码完整粘贴进输入框，点「**立即解锁**」
4. 提示成功后重启程序，长截图、OCR、旋转镜像、端点箭头、透明色、画布缩放、形状裁剪、智能抠图、录屏全部解锁

需要注意：

- 这个码**不限制使用人数、不限制机器数**，谁拿到都能激活
- 激活后授权绑定在**当前这台电脑**上，换电脑时在截止时间前把同一个码再输一次即可；过了截止时间，新电脑就无法再用它激活（已激活的老电脑不受影响）
- 兑换全程**本地校验，不联网、不注册账号、不上传任何信息**
- 同一台电脑重装系统：授权文件保存在 `%APPDATA%\SnapTool\license.dat`，备份后放回即可免激活；文件若丢失，在截止时间前重新输入同一个码即可

### 下载

| 文件 | 说明 |
|---|---|
| `SnapTool-win-x64.zip` | **推荐**。所有 Windows 都能直接解压，无需额外软件 |
| `SnapTool-win-x64.7z` | 体积更小，需要 7-Zip 解压 |

国内网盘：**夸克网盘** — https://pan.quark.cn/s/6f33bd44816c （速度较快；如提示需要登录，请改用上面的附件）

### 校验

```
SHA256 (SnapTool-win-x64.zip)
6a240bfcc10d30399863e342ec9586646ec19af7b7b071fee230144c2d5f3480

SHA256 (SnapTool-win-x64.7z)
e030f82ec92b10bbfb32a2a0125f59597d0dab0090b84bf4d2b7246081132a23
```

### 环境

- Windows 10 / 11（64 位）
- 绿色免安装，解压到任意目录，双击 `SnapTool.exe` 即可运行
- 不写注册表，删掉文件夹即彻底卸载
- 软件未做代码签名，个别杀毒软件可能误报，添加信任即可

---

## English

A **fully offline** screenshot, scrolling capture, annotation, OCR, background removal and screen recording tool for Windows. Portable — unzip and run. Nothing is uploaded, no watermark.

### What's new (a major leap from v51.1)

**New: Screen recording**
- Region, window and fullscreen recording modes; default hotkey `F9`; pause supported
- System audio, microphone, mouse cursor and webcam overlay can be toggled independently
- Export to MP4 or GIF

**New: Offline licensing (basic use is unaffected)**
- Screenshot, annotation and other basic features stay **free with no usage cap**
- Advanced features require activation: scrolling capture, OCR, rotate / flip, endpoint arrows, transparent fill, canvas zoom, screen recording and more
- Without activation you still get a daily free quota that resets at midnight
- The machine code is generated locally with no network call; the license file is signed and tamper-resistant

**Background removal upgrade**
- Bundles a lightweight U²-Net model (~4.4 MB, fully offline) that detects the subject automatically and keeps soft hair edges
- Green brush adds to the selection, red brush removes, both updating live while you paint
- Falls back to GrabCut automatically if the model is missing, so it never becomes unusable

**Better editing**
- Polygon drawing: click point by point to close, draggable anchors, Bézier curvature adjustment
- Shape cropping: keep the inside or the outside, feathering, checkerboard transparency preview
- After cutout: keep / erase brushes, edge refinement, white-edge cleanup

**Fixes**
- Fixed transparent areas turning black when a cutout is pasted into other applications
- Fixed the "Save As" dialog occasionally hanging
- Fixed the app freezing on "Import license.dat"
- Fixed window recording actually starting region recording
- License page step 2 now shows the author's email directly — one click to email for a key (no hardcoded purchase link)
- New orange scissors app icon

### Limited-time activation code (unlocks every premium feature)

```
ST-INV.20270105000000-4f3821b8f66c83b2
```

**Redeem before 5 January 2027, 00:00. Once redeemed, it stays permanent on that machine.**

How to use (**no machine code required**):

1. Open SnapTool and click **About** in the main window (or **About…** in the tray menu)
2. Switch to the **License & Upgrade** tab
3. Paste the whole code into the input box and click **Unlock now**
4. Restart the app — scrolling capture, OCR, rotate / flip, endpoint arrows, transparent fill, canvas zoom, shape cropping, AI cutout and screen recording are all unlocked

Please note:

- The code imposes **no limit on users or machines** — anyone who has it can activate
- The license is bound to **the current PC**. On another PC, enter the same code again before the deadline; after the deadline new PCs can no longer activate with it (already-activated PCs keep working)
- Verification is **entirely local** — no network, no account, nothing uploaded
- Reinstalling Windows: back up `%APPDATA%\SnapTool\license.dat` and restore it afterwards, no reactivation needed; if the file is gone, just re-enter the same code before the deadline

### Download

| File | Notes |
|---|---|
| `SnapTool-win-x64.zip` | **Recommended.** Extracts on any Windows, no extra software needed |
| `SnapTool-win-x64.7z` | Smaller download, requires 7-Zip |

China mirror: **Quark Drive** — https://pan.quark.cn/s/6f33bd44816c (faster inside China; if it asks you to sign in, use the attachments above instead)

### Checksums

```
SHA256 (SnapTool-win-x64.zip)
6a240bfcc10d30399863e342ec9586646ec19af7b7b071fee230144c2d5f3480

SHA256 (SnapTool-win-x64.7z)
e030f82ec92b10bbfb32a2a0125f59597d0dab0090b84bf4d2b7246081132a23
```

### Requirements

- Windows 10 / 11 (64-bit)
- Portable: unzip anywhere and run `SnapTool.exe`
- No registry writes; delete the folder to uninstall completely
- The binary is not code-signed, so some antivirus products may warn — just add an exception

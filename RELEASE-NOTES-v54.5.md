# 截屏助手 SnapTool VA54.5

[中文](#中文) · [English](#english)

Windows 上一款纯本地的截图 / 长截图 / 标注 / OCR / 抠图 / 录屏工具。绿色免安装，解压即用，不写注册表、不联网。

---

## 中文

### 本次更新

**「关于」窗口新增「检查更新」入口。** 位置：「关于」→「软件信息」页底部。点一下用系统默认浏览器打开下载页，你能自己挑渠道、看清版本说明再决定下不下。

| 项 | 做法 | 为什么这么做 |
|---|---|---|
| 是否联网比对版本 | **不比对** | 程序本身不发任何网络请求，不改变「纯本地、不联网」的承诺 |
| 是否自动下载替换 | **不下载、不替换** | 发行包是 7z 分卷，必须手动合并解压；自动替换还可能碰上 exe 被占用 |
| 默认打开哪里 | Gitee 发行版页 | 国内能直接打开，页里同时给了夸克网盘、GitHub zip、Gitee 两卷分卷三个入口 |
| 会不会带用户信息 | **不会** | 只调用系统浏览器打开一个网址，不带机器码、不带任何本机信息 |
| 想换成自己的下载页 | 改 `%APPDATA%\SnapTool\settings.json` 里的 `update_url` | 以后换网盘不用重新打包；只认 http/https，填错自动回落到默认页 |

```
%APPDATA%\SnapTool\settings.json

{"update_url": "https://pan.quark.cn/s/xxxxxxxx"}
```

8 种界面语言的按钮文案同步补齐。新增 Stage V545 自测 6 项（默认页正确、配置覆盖生效、非法地址回落、按钮存在、点击真的打开浏览器、8 语言词条齐全），**合计 560 项全部通过**。

### 限时激活码

```
ST-INV.20270105000000-4f3821b8f66c83b2
```

**有效期至 2027 年 1 月 5 日 00:00（北京时间）**，兑换成功后在本机永久有效。

1. 打开 SnapTool → 「关于」→「授权与升级」
2. 粘贴上面的码
3. 点「立即解锁」，重启生效

不需要机器码；不限人数、不限机器数；授权绑定当前电脑，换机器只要在截止前再输一次；全程本地校验，不联网。

解锁范围：长截图、OCR、旋转镜像、端点箭头、透明色、画布缩放、形状裁剪、智能抠图、录屏。

### 下载

| 文件 | 大小 | 说明 |
|---|---|---|
| `SnapTool-win-x64-VA54.5.zip` | 153.0 MB | **推荐**，所有 Windows 直接解压 |
| `SnapTool-win-x64-VA54.5.7z.001` + `.002` | 60 MB + 54.1 MB | Gitee 分卷，需 7-Zip |

GitHub：直接下载本页附件 `SnapTool-win-x64-VA54.5.zip`，解压后双击 `SnapTool.exe`。

Gitee 分卷（两个都要下，放同一文件夹，7-Zip 右键点 `.001` 解压）：
https://gitee.com/jamypan/snap-tool/releases/tag/v54.5

夸克网盘（单个 zip，无需 7-Zip）：
https://pan.quark.cn/s/1c0340c7efc1

> ⚠️ 页面底部的 `Source code (zip / tar.gz)` 是**源代码**，不含 `SnapTool.exe`，无法直接运行。请下载上面的 `SnapTool-win-x64-VA54.5.zip`。

### 校验

```
SHA256 (SnapTool-win-x64-VA54.5.zip)
382779349a4a25e4e6548178b9d6a3f143c370c7cab10d564ae6334afa190ea1
```

Gitee 分卷的校验值见对应发行版说明（两卷合并后为 `56cce559…b16a9b`）。

### 环境

Windows 10 / 11（64 位）· 绿色免安装 · 不联网 · 中/繁/英/日/韩/法/德/西 8 种界面语言

---

## English

### What's new

**A "Check for updates" entry in the About window.** You'll find it at the bottom of About → Software info. Clicking it opens the download page in your default browser, so you can pick a channel and read the release notes before deciding.

| Item | Behaviour | Why |
|---|---|---|
| Online version comparison | **None** | The app itself sends no network request, keeping the "fully local, offline" promise |
| Auto download / replace | **No** | Releases ship as split 7z volumes that must be merged by hand; auto-replacing can also hit a locked exe |
| Default destination | Gitee releases page | Opens in China without a VPN, and lists Quark drive, GitHub zip and Gitee volumes in one place |
| Any user data sent | **None** | It only asks the OS browser to open a URL — no machine code, no local info |
| Customise the target | Set `update_url` in `%APPDATA%\SnapTool\settings.json` | Switch mirrors without rebuilding; only http/https accepted, invalid values fall back to the default |

```
%APPDATA%\SnapTool\settings.json

{"update_url": "https://pan.quark.cn/s/xxxxxxxx"}
```

Button labels added in all 8 UI languages. Six new Stage V545 self-tests (default page, config override, invalid-URL fallback, button presence, click really opens the browser, all 8 languages present); **all 560 tests pass**.

### Limited-time activation code

```
ST-INV.20270105000000-4f3821b8f66c83b2
```

**Valid until 5 January 2027, 00:00 (UTC+8).** Once redeemed, the licence is permanent on that machine.

1. Open SnapTool → About → Licensing & Upgrade
2. Paste the code above
3. Click "Unlock now" and restart

No machine code required. Unlimited users and machines. The licence binds to the current PC; on a new PC, enter the same code before the deadline. Verification is fully offline.

Unlocks: scrolling capture, OCR, rotate/flip, endpoint arrows, transparent colour, canvas zoom, shape cropping, AI matting, screen recording.

### Download

| File | Size | Notes |
|---|---|---|
| `SnapTool-win-x64-VA54.5.zip` | 153.0 MB | **Recommended**, extract with any Windows |
| `SnapTool-win-x64-VA54.5.7z.001` + `.002` | 60 MB + 54.1 MB | Gitee split volumes, needs 7-Zip |

Download `SnapTool-win-x64-VA54.5.zip` from the assets below, extract it, then run `SnapTool.exe`.

Gitee split volumes: https://gitee.com/jamypan/snap-tool/releases/tag/v54.5
Quark drive (China, single zip, no 7-Zip needed): https://pan.quark.cn/s/1c0340c7efc1

> ⚠️ The `Source code (zip / tar.gz)` links at the bottom are **source code** and do not contain `SnapTool.exe`. Download `SnapTool-win-x64-VA54.5.zip` instead.

### Checksums

```
SHA256 (SnapTool-win-x64-VA54.5.zip)
382779349a4a25e4e6548178b9d6a3f143c370c7cab10d564ae6334afa190ea1
```

### Requirements

Windows 10 / 11 (64-bit) · Portable, no installation · No network access required · UI in Chinese, Traditional Chinese, English, Japanese, Korean, French, German, Spanish

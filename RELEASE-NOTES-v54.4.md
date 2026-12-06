# 截屏助手 SnapTool VA54.4

[中文](#中文) · [English](#english)

Windows 上一款纯本地的截图 / 长截图 / 标注 / OCR / 抠图 / 录屏工具。绿色免安装，解压即用，不写注册表、不联网。

---

## 中文

### 本次更新

**修复机器码随外接盘插拔漂移。** 旧版取磁盘序列号时只拿「第一块盘」（`Select-Object -First 1`），插着 U 盘或移动硬盘时第一块盘会变成外接盘，拔掉后机器码整体改变——同一台电脑先后算出 `E924-739D-A736-4890` 和 `FCCD-880B-40E0-3C66`，用户会被判定为「换了机器」。

| 项 | 旧版 | VA54.4 |
|---|---|---|
| 采集依据 | 磁盘序列号取第一块 | 主板序列号 + SMBIOS UUID + CPU ID + 注册表 MachineGuid |
| 受插拔外设影响 | 会变 | 不变 |
| 磁盘处理 | 只取第一块 | 每块盘各生成候选摘要，仅用于兼容旧码 |
| 已激活用户 | 可能被要求重新激活 | **不受影响** |
| 界面显示 | 可能显示陌生新码 | 已激活时沿用 `license.dat` 里的绑定码 |

对组装机、虚拟机常见占位值（`Default string`、`To be filled by O.E.M.`、全 0 UUID 等）做了兜底。新增 Stage BH 自测 5 项，**合计 554 项全部通过**。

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
| `SnapTool-win-x64-VA54.4.zip` | 153.6 MB | **推荐**，所有 Windows 直接解压 |
| `SnapTool-win-x64-VA54.4.7z.001` + `.002` | 60 MB + 53.7 MB | Gitee 分卷，需 7-Zip |

GitHub：直接下载本页附件 `SnapTool-win-x64-VA54.4.zip`，解压后双击 `SnapTool.exe`。

Gitee 分卷（两个都要下，放同一文件夹，7-Zip 右键点 `.001` 解压）：
https://gitee.com/jamypan/snap-tool/releases/tag/v54.4

夸克网盘：
https://pan.quark.cn/s/344d387c7ef4

> ⚠️ 页面底部的 `Source code (zip / tar.gz)` 是**源代码**，不含 `SnapTool.exe`，无法直接运行。请下载上面的 `SnapTool-win-x64-VA54.4.zip`。

### 校验

```
SHA256 (SnapTool-win-x64-VA54.4.zip)
453948d61148a3cdc441ad024d6c09c8b09d99552e4e613eb216e79a38a6ef13
```

Gitee 分卷的校验值见对应发行版说明（两卷合并后为 `d952fe2f…b940d`）。

### 环境

Windows 10 / 11（64 位）· 绿色免安装 · 不联网 · 中/繁/英/日/韩/法/德/西 8 种界面语言

---

## English

### What's new

**Fixed machine-code drift caused by plugging or unplugging external drives.** The previous build read only "the first disk" (`Select-Object -First 1`). With a USB stick or portable drive attached, that first disk became the external one, so removing it changed the whole machine code — the same PC produced `E924-739D-A736-4890` and later `FCCD-880B-40E0-3C66`, and users were treated as if they had switched computers.

| Item | Before | VA54.4 |
|---|---|---|
| Source of the code | First disk serial | Board serial + SMBIOS UUID + CPU ID + registry MachineGuid |
| Affected by external drives | Yes | No |
| Disk handling | First disk only | One candidate digest per disk, used only for backward compatibility |
| Already-activated users | Might be asked to re-activate | **Unaffected** |
| Displayed code | Could show an unfamiliar new code | Reuses the bound code stored in `license.dat` |

Placeholder values common on custom-built PCs and VMs (`Default string`, `To be filled by O.E.M.`, all-zero UUIDs) are filtered out. Five new Stage BH self-tests added; **all 554 tests pass**.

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
| `SnapTool-win-x64-VA54.4.zip` | 153.6 MB | **Recommended**, extract with any Windows |
| `SnapTool-win-x64-VA54.4.7z.001` + `.002` | 60 MB + 53.7 MB | Gitee split volumes, needs 7-Zip |

Download `SnapTool-win-x64-VA54.4.zip` from the assets below, extract it, then run `SnapTool.exe`.

Gitee split volumes: https://gitee.com/jamypan/snap-tool/releases/tag/v54.4
Quark drive (China): https://pan.quark.cn/s/344d387c7ef4

> ⚠️ The `Source code (zip / tar.gz)` links at the bottom are **source code** and do not contain `SnapTool.exe`. Download `SnapTool-win-x64-VA54.4.zip` instead.

### Checksums

```
SHA256 (SnapTool-win-x64-VA54.4.zip)
453948d61148a3cdc441ad024d6c09c8b09d99552e4e613eb216e79a38a6ef13
```

### Requirements

Windows 10 / 11 (64-bit) · Portable, no installation · No network access required · UI in Chinese, Traditional Chinese, English, Japanese, Korean, French, German, Spanish

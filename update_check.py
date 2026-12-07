# -*- coding: utf-8 -*-
"""update_check.py —— 「检查更新」入口（VA54.5）。

只做一件事：把用户带到下载页。不做联网比对版本号、不下载、不替换文件。

为什么不自动更新：发行包是 7z 分卷，用户要手动合并解压；下载渠道也
可能同时有 GitHub Release 和网盘镜像。让浏览器打开下载页，用户能自己
挑渠道、看清版本说明，比悄悄替换 exe 安全，也不会因为联网失败弹错。

下载地址默认指向 Gitee 的发行版页（国内能直接打开，页里同时列了夸克
网盘、GitHub zip、Gitee 两卷分卷三个入口），可用 settings.json 里的
``update_url`` 字段覆盖成任意下载页，不需要改代码重新打包：

    {"update_url": "https://pan.quark.cn/s/xxxxxxxx"}

请求本身就一个 openUrl，不携带机器码或任何用户信息。
"""
from __future__ import annotations

import json

from PySide6.QtCore import QUrl
from PySide6.QtGui import QDesktopServices

# 长期稳定入口：Gitee 发行版页（国内直接能打开，页里同时给了夸克网盘、
# GitHub zip、Gitee 两卷分卷三个下载方式，用户自己挑）
GITEE_RELEASES_URL = "https://gitee.com/jamypan/snap-tool/releases"
# 备用入口：GitHub Release 列表页（海外用户更快，国内常打不开）
GITHUB_RELEASES_URL = "https://github.com/Jamypan/snap-tool/releases"
# 默认跳 Gitee：用户以国内为主，GitHub 在国内经常转圈打不开
DEFAULT_URL = GITEE_RELEASES_URL
CONFIG_KEY = "update_url"


def valid_url(url: object) -> bool:
    """只接受 http / https 绝对地址，防止配置里写错把浏览器带到别处。"""
    if not isinstance(url, str):
        return False
    text = url.strip()
    return text.startswith(("http://", "https://")) and len(text) > 10


def _load_config() -> dict:
    """读 settings.json；读不到就当空配置，不影响主流程。"""
    try:
        from i18n import config_path

        raw = json.loads(config_path().read_text(encoding="utf-8"))
        return raw if isinstance(raw, dict) else {}
    except Exception:  # noqa: BLE001
        return {}


def download_page_url(config: dict | None = None) -> str:
    """返回应打开的下载页地址：配置里的 update_url 优先，否则用默认页。

    config 显式传入时不碰磁盘，方便自测。
    """
    cfg = _load_config() if config is None else config
    custom = cfg.get(CONFIG_KEY) if isinstance(cfg, dict) else None
    return custom.strip() if valid_url(custom) else DEFAULT_URL


def open_download_page(config: dict | None = None) -> bool:
    """用系统默认浏览器打开下载页；返回是否成功交给系统处理。"""
    return bool(QDesktopServices.openUrl(QUrl(download_page_url(config))))


__all__ = [
    "GITEE_RELEASES_URL", "GITHUB_RELEASES_URL", "DEFAULT_URL", "CONFIG_KEY",
    "download_page_url", "open_download_page", "valid_url",
]

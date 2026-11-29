# -*- coding: utf-8 -*-
"""高级功能闸门（V53.2）。

7 项高级功能在各入口统一调用 require_pro()：
已授权直接放行；未授权时先消耗当日免费次数（全局共享、跨日清零），
用完才打开「关于」窗口的「授权与升级」Tab 并返回 False，让调用方直接 return。
基础功能不调用本函数，始终可用。
V53.2 起没有独立升级弹窗，闸门与「关于 / 授权与升级」入口共用同一个窗口。
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget

from i18n import t
from license_core import consume_free_use, is_pro

_dialog: object | None = None


def _open_license_window(parent: QWidget | None = None) -> None:
    """打开统一的授权页；失败时保留旧弹窗兜底，避免闸门彻底失效。"""
    try:
        from snapui import shared_about_dialog
        shared_about_dialog().show_license()
        return
    except Exception:  # noqa: BLE001
        pass
    global _dialog
    try:
        from lic_ui import UpgradeDialog
        if _dialog is None or not hasattr(_dialog, "isVisible"):
            _dialog = UpgradeDialog(parent)
        dlg = _dialog  # type: ignore[assignment]
        if not dlg.isVisible():  # type: ignore[attr-defined]
            dlg.show()  # type: ignore[attr-defined]
            dlg.raise_()  # type: ignore[attr-defined]
            dlg.activateWindow()  # type: ignore[attr-defined]
    except Exception:  # noqa: BLE001
        pass


def require_pro(parent: QWidget | None = None) -> bool:
    """已授权或当日免费次数未用完返回 True；用完打开授权页并返回 False。"""
    if is_pro():
        return True
    allowed, _left = consume_free_use()
    if allowed:
        return True
    _open_license_window(parent)
    return False


def pro_label() -> str:
    return t("PRO 高级功能")

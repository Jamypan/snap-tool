# -*- coding: utf-8 -*-
"""SnapTool 授权签发工具（图形界面版）。

签发方专用：不要打包进 SnapTool 主程序、不要发给用户。
功能与命令行 license_tool.py 一致：
  1. 显示本机机器码（让用户发给你）；
  2. 按用户机器码生成永久激活码（一机一码）；
  3. 生成邀请码（默认截止 2027-11-29 10:59:59，
     输入框留空用默认，也可填 YYYYMMDDHHMMSS 覆盖）；
  4. 校验任意 ST- 开头的码（签名 + 到期）。

调试自检：LicenseTool.exe --smoke
  不弹窗口，把自检结果写入 %TEMP%/LicenseTool_smoke.log 后退出。
"""
from __future__ import annotations

import os
import sys
from datetime import datetime

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from license_core import (
    INVITE_DEADLINE,
    _deadline_passed,
    machine_code,
    make_activation_code,
    make_invite_code,
    parse_code,
)
from clipboard_image import put_text


def _fmt_deadline(deadline: str) -> str:
    return (f"{deadline[:4]}-{deadline[4:6]}-{deadline[6:8]} "
            f"{deadline[8:10]}:{deadline[10:12]}:{deadline[12:14]}")


class IssueTool(QWidget):
    """签发工具主窗口：四个分区，互不影响。"""

    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle("SnapTool 授权签发工具")
        self.setWindowIcon(QIcon("app.ico"))
        self.setMinimumWidth(620)
        self.setStyleSheet(
            "QWidget { background:#f5f6f8; font-size:13px; }"
            "QGroupBox { background:#ffffff; border:1px solid #e3e5e9;"
            " border-radius:8px; margin-top:14px; padding:14px 14px 12px;"
            " font-weight:700; color:#1c1c1e; }"
            "QGroupBox::title { subcontrol-origin: margin; left:12px;"
            " padding:0 4px; }"
            "QLineEdit { background:#ffffff; border:1px solid #d6d9de;"
            " border-radius:6px; padding:6px 8px; }"
            "QLineEdit:focus { border-color:#0a84ff; }"
            "QLineEdit[readOnly=\"true\"] { background:#f2f3f5;"
            " color:#1c1c1e; }"
            "QPushButton { background:#ffffff; border:1px solid #d6d9de;"
            " border-radius:6px; padding:6px 14px; }"
            "QPushButton:hover { background:#eef4ff; border-color:#9dc2ff; }"
            "QPushButton#primary { background:#0a84ff; color:#ffffff;"
            " border:none; font-weight:700; }"
            "QPushButton#primary:hover { background:#0969cc; }"
            "QLabel#codeLabel { font-family:Consolas,monospace;"
            " font-size:16px; font-weight:700; letter-spacing:1px; }"
            "QLabel#hint { color:#8a8f98; font-size:11.5px; }"
            "QLabel#result { color:#237a3b; font-size:12px; }"
            "QLabel#bad { color:#c0392b; font-size:12px; }"
        )

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(12)

        # ---- 1. 本机机器码 ----
        gb1 = QGroupBox("1 · 本机机器码")
        g1 = QGridLayout(gb1)
        g1.setContentsMargins(14, 10, 14, 10)
        g1.setHorizontalSpacing(10)
        self._machine = QLineEdit(machine_code())
        self._machine.setReadOnly(True)
        self._machine.setObjectName("codeLabel")
        b_refresh = QPushButton("刷新")
        b_refresh.clicked.connect(
            lambda: self._machine.setText(machine_code()))
        b_copy_m = QPushButton("复制")
        b_copy_m.clicked.connect(lambda: self._copy(self._machine.text(), b_copy_m))
        g1.addWidget(self._machine, 0, 0, 1, 2)
        g1.addWidget(b_refresh, 0, 2)
        g1.addWidget(b_copy_m, 0, 3)
        hint1 = QLabel("把机器码发给签发方（也就是你自己）换激活码；"
                       "同一台机器码固定不变。")
        hint1.setObjectName("hint")
        hint1.setWordWrap(True)
        g1.addWidget(hint1, 1, 0, 1, 4)
        root.addWidget(gb1)

        # ---- 2. 生成激活码 ----
        gb2 = QGroupBox("2 · 生成永久激活码（一机一码）")
        g2 = QGridLayout(gb2)
        g2.setContentsMargins(14, 10, 14, 10)
        g2.setHorizontalSpacing(10)
        self._act_in = QLineEdit()
        self._act_in.setPlaceholderText("粘贴用户机器码 XXXX-XXXX-XXXX-XXXX")
        self._act_in.returnPressed.connect(self._gen_activation)
        b_act = QPushButton("生成激活码")
        b_act.setObjectName("primary")
        b_act.clicked.connect(self._gen_activation)
        g2.addWidget(self._act_in, 0, 0, 1, 3)
        g2.addWidget(b_act, 0, 3)
        self._act_out = QLineEdit()
        self._act_out.setReadOnly(True)
        self._act_out.setPlaceholderText("生成的激活码会显示在这里")
        b_copy_a = QPushButton("复制")
        b_copy_a.clicked.connect(lambda: self._copy(self._act_out.text(), b_copy_a))
        g2.addWidget(self._act_out, 1, 0, 1, 3)
        g2.addWidget(b_copy_a, 1, 3)
        self._act_msg = QLabel("")
        self._act_msg.setObjectName("hint")
        self._act_msg.setWordWrap(True)
        g2.addWidget(self._act_msg, 2, 0, 1, 4)
        root.addWidget(gb2)

        # ---- 3. 生成邀请码 ----
        gb3 = QGroupBox("3 · 生成邀请码（通用 · 有截止时间）")
        g3 = QGridLayout(gb3)
        g3.setContentsMargins(14, 10, 14, 10)
        g3.setHorizontalSpacing(10)
        self._inv_in = QLineEdit()
        self._inv_in.setPlaceholderText(
            f"截止时间 YYYYMMDDHHMMSS，留空 = 默认 {_fmt_deadline(INVITE_DEADLINE)}")
        self._inv_in.returnPressed.connect(self._gen_invite)
        b_inv = QPushButton("生成邀请码")
        b_inv.setObjectName("primary")
        b_inv.clicked.connect(self._gen_invite)
        g3.addWidget(self._inv_in, 0, 0, 1, 3)
        g3.addWidget(b_inv, 0, 3)
        self._inv_out = QLineEdit()
        self._inv_out.setReadOnly(True)
        self._inv_out.setPlaceholderText("生成的邀请码会显示在这里")
        b_copy_i = QPushButton("复制")
        b_copy_i.clicked.connect(lambda: self._copy(self._inv_out.text(), b_copy_i))
        g3.addWidget(self._inv_out, 1, 0, 1, 3)
        g3.addWidget(b_copy_i, 1, 3)
        self._inv_msg = QLabel("")
        self._inv_msg.setObjectName("hint")
        self._inv_msg.setWordWrap(True)
        g3.addWidget(self._inv_msg, 2, 0, 1, 4)
        root.addWidget(gb3)

        # ---- 4. 校验 ----
        gb4 = QGroupBox("4 · 校验激活码 / 邀请码")
        g4 = QGridLayout(gb4)
        g4.setContentsMargins(14, 10, 14, 10)
        g4.setHorizontalSpacing(10)
        self._ver_in = QLineEdit()
        self._ver_in.setPlaceholderText("粘贴 ST- 开头的激活码或邀请码")
        self._ver_in.returnPressed.connect(self._verify)
        b_ver = QPushButton("校验")
        b_ver.setObjectName("primary")
        b_ver.clicked.connect(self._verify)
        g4.addWidget(self._ver_in, 0, 0, 1, 3)
        g4.addWidget(b_ver, 0, 3)
        self._ver_msg = QLabel("")
        self._ver_msg.setWordWrap(True)
        g4.addWidget(self._ver_msg, 1, 0, 1, 4)
        root.addWidget(gb4)

        root.addStretch(1)
        note = QLabel("签发工具含签发密钥，只自用，不要发给用户、不要随 SnapTool 发布。")
        note.setObjectName("hint")
        note.setWordWrap(True)
        root.addWidget(note)

    # ---------------------------------------------------------- 动作
    def _copy(self, text: str, btn: QPushButton | None = None) -> None:
        """写入系统剪贴板（带校验与 Win32 回退），并在按钮上短暂反馈。"""
        if not text:
            return
        ok = put_text(text)
        if btn is not None:
            old = btn.text()
            btn.setText("已复制 ✓" if ok else "复制失败")
            QTimer.singleShot(1200, lambda: btn.setText(old) if btn else None)

    def _gen_activation(self) -> None:
        code = make_activation_code(self._act_in.text())
        if not code:
            self._act_out.clear()
            self._act_msg.setText("机器码格式不对：应为 16 位十六进制，可带横杠。")
            self._act_msg.setObjectName("bad")
            self._act_msg.setStyleSheet("")  # 触发样式重算
            return
        self._act_out.setText(code)
        if put_text(code):
            self._act_msg.setText("已生成并复制到剪贴板，发给用户即可。")
        else:
            self._act_msg.setText(
                "已生成，但自动复制失败，请点右侧「复制」或手动复制。")
        self._act_msg.setObjectName("result")
        self._act_msg.setStyleSheet("")
        self._act_in.setFocus()

    def _gen_invite(self) -> None:
        deadline = self._inv_in.text().strip() or INVITE_DEADLINE
        code = make_invite_code(deadline)
        if not code:
            self._inv_out.clear()
            self._inv_msg.setText("截止时间格式不对：应为 YYYYMMDDHHMMSS。")
            self._inv_msg.setObjectName("bad")
            self._inv_msg.setStyleSheet("")
            return
        self._inv_out.setText(code)
        if put_text(code):
            self._inv_msg.setText(
                f"有效期至 {_fmt_deadline(deadline)}，已复制到剪贴板。")
        else:
            self._inv_msg.setText(
                f"有效期至 {_fmt_deadline(deadline)}；自动复制失败，请手动复制。")
        self._inv_msg.setObjectName("result")
        self._inv_msg.setStyleSheet("")

    def _verify(self) -> None:
        kind, data = parse_code(self._ver_in.text())
        if not kind:
            self._ver_msg.setText("无效：签名不对或格式错误。")
            self._ver_msg.setObjectName("bad")
            self._ver_msg.setStyleSheet("")
            return
        if kind == "PERM":
            self._ver_msg.setText(
                f"有效永久激活码，绑定机器 {data['machine']}。")
        else:
            expired = _deadline_passed(data["deadline"])
            self._ver_msg.setText(
                f"邀请码，截止 {_fmt_deadline(data['deadline'])}，"
                + ("已过期。" if expired else "未过期。"))
        self._ver_msg.setObjectName("result")
        self._ver_msg.setStyleSheet("")


def _smoke() -> int:
    """无窗口自检：写 %TEMP%/LicenseTool_smoke.log 后退出。"""
    results: list[tuple[str, bool, str]] = []
    mc = machine_code()
    act = make_activation_code(mc)
    results.append(("本机机器码可读", bool(mc), mc))
    results.append(("激活码可生成", bool(act), act))
    kind, data = parse_code(act)
    results.append(("激活码可验签且绑本机",
                    kind == "PERM" and data.get("machine") ==
                    mc.replace("-", "").lower(), str(data)))
    inv = make_invite_code()
    kind2, data2 = parse_code(inv)
    results.append(("默认邀请码可生成", kind2 == "INV" and not _deadline_passed(
        data2.get("deadline", "")), inv))
    results.append(("非法机器码被拒", make_activation_code("xyz") == "", ""))
    results.append(("篡改码被拒",
                    parse_code(act[:-1] + ("0" if act[-1] != "0" else "1"))[0] == "",
                    ""))

    ok = all(r for _, r, _ in results)
    log = os.path.join(os.environ.get("TEMP", "."), "LicenseTool_smoke.log")
    with open(log, "w", encoding="utf-8") as f:
        for name, passed, detail in results:
            f.write(f"[{'OK' if passed else 'FAIL'}] {name}  {detail}\n")
        f.write(f"RESULT: {'PASS' if ok else 'FAIL'}\n")
    return 0 if ok else 1


def main() -> int:
    if "--smoke" in sys.argv:
        return _smoke()
    app = QApplication.instance() or QApplication(sys.argv)
    win = IssueTool()
    win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())

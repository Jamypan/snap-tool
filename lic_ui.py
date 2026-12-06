# -*- coding: utf-8 -*-
"""授权界面（V53.2）：LicensePanel 可嵌入「关于」窗口，UpgradeDialog 为兼容壳。

基础功能一直免费；9 项高级功能未授权时每天有少量免费次数，用完才提示升级。
流程：复制机器码 → 邮件联系作者（或用邀请码）→ 拿到激活码 → 粘贴 → 本地验签解锁。
V53.2 起不再有独立升级弹窗：主程序统一打开「关于」窗口的「授权与升级」Tab；
UpgradeDialog 只保留给旧调用方 / 自测使用，不再作为程序入口。
V54.3 起第 2 步改为 mailto 联系作者：程序里不写死任何购买链接，机器码自动
带进邮件正文；以后购买方式若有变化，只改联系邮箱处的说明，不用升级程序。
不联网、不扣款；机器码只在面板真正显示时才采集硬件信息。
"""
from __future__ import annotations

from pathlib import Path
from urllib.parse import quote

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QApplication, QDialog, QFileDialog, QGridLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget,
)

from i18n import LANG, t
from clipboard_image import put_text
from license_core import (
    CONTACT_EMAIL, activate, daily_free_left, import_license_file, is_pro,
    display_machine_code,
)

PRO_FEATURES = (
    "滚动长截图", "OCR 取字", "旋转 / 镜像",
    "端点箭头", "透明色与填充透明度", "画布视图放缩", "录屏",
    "形状裁剪", "智能抠图",
)

PANEL_QSS = """
QWidget#licensePanel { background:#ffffff; }
QLabel#secTitle { font-size:12.5px; font-weight:700; color:#333338; }
QWidget#featBox { background:#fbfaf7; border:1px solid #eeeae2; border-radius:8px; }
QLabel#featItem { font-size:12px; color:#5c5c62; }
QLabel#stepNum { background:#1c1c1e; color:#ffffff; border-radius:10px;
 font-size:11px; font-weight:700; }
QLabel#stepTitle { font-size:12.5px; font-weight:700; color:#1c1c1e; }
QLabel#machineBox { background:#fbfaf7; border:1px solid #e9e4dc; border-radius:7px;
 font-family:Consolas,monospace; font-size:12.5px; color:#3a3a3e;
 padding:6px 10px; }
QLabel#tip { font-size:10.5px; color:#a39a90; }
QPushButton#dark { background:#1c1c1e; color:#ffffff; border:none;
 border-radius:6px; padding:5px 11px; font-size:11px; }
QPushButton#dark:hover { background:#333333; }
QPushButton#ghost { background:#f1efe8; color:#3a3a3e; border:none;
 border-radius:7px; padding:8px 14px; font-size:12px; }
QPushButton#ghost:hover { background:#e8e5dc; }
QPushButton#gold { background:#e8a33d; color:#2a1e08; border:none; font-weight:700;
 border-radius:7px; padding:8px 14px; font-size:12px; }
QPushButton#gold:hover { background:#d99426; }
QLineEdit { border:1px solid #d9d4cc; border-radius:7px; padding:8px 11px;
 background:#fcfbf9; font-size:12px; }
QLabel#result { font-size:11.5px; }
"""


def contact_mailto(code: str | None = None) -> str:
    """VA54.3：生成联系作者的 mailto URL，机器码放进正文。

    独立成函数便于自测直接断言 URL 内容，不必真的弹邮件客户端。

    编码说明（VA54.3 修正）：mailto 的 subject/body 不能用 UTF-8 百分号
    编码——部分 Windows 邮件客户端（含本机默认客户端）会按系统 ANSI
    代码页（简体中文 = GBK）解码 percent 字节，导致「授权咨询」变成
    「鎺堟潗鍜ㄨ」这类乱码。这里改用 GBK 编码后再百分号化，与这类
    客户端的解码方式一致。机器码是 ASCII，两种编码下都不受影响。
    """
    code = display_machine_code() if code is None else code
    subject = quote("SnapTool 授权咨询".encode("gbk"))
    body = quote(
        f"机器码：{code}\n\n请保留机器码，作者据此为你生成激活码。".encode("gbk"))
    return f"mailto:{CONTACT_EMAIL}?subject={subject}&body={body}"


class LicensePanel(QWidget):
    """授权页：9 项功能清单 + 三步激活（未激活）/ 绑定机器码（已激活）。"""

    license_changed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("licensePanel")
        self.setStyleSheet(PANEL_QSS)
        self._picking = False          # 选文件进行中：防止重复弹框
        self._build_ui()
        LANG.changed.connect(self.retranslate_ui)
        self._refresh_state()

    def showEvent(self, event) -> None:  # noqa: N802
        """真正显示时才采集机器码（构造/自测阶段不碰硬件）。"""
        super().showEvent(event)
        self._code.setText(display_machine_code())
        self._bound.setText(t("绑定机器码：{code}", code=display_machine_code()))
        self._refresh_state()

    def _build_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        root.setSpacing(10)

        self._sec = QLabel(t("专业版包含 9 项高级功能"))
        self._sec.setObjectName("secTitle")
        root.addWidget(self._sec)

        feat = QWidget()
        feat.setObjectName("featBox")
        grid = QGridLayout(feat)
        grid.setContentsMargins(12, 10, 12, 10)
        grid.setHorizontalSpacing(14)
        grid.setVerticalSpacing(7)
        self._feat_labels: list[QLabel] = []
        for i, name in enumerate(PRO_FEATURES):
            lab = QLabel("🔒 " + t(name))
            lab.setObjectName("featItem")
            grid.addWidget(lab, i // 2, i % 2)
            self._feat_labels.append(lab)
        root.addWidget(feat)

        # ---- 未激活：三步流程 ----
        self._free_steps = QWidget()
        fs = QVBoxLayout(self._free_steps)
        fs.setContentsMargins(0, 0, 0, 0)
        fs.setSpacing(12)

        s1 = QHBoxLayout()
        s1.setSpacing(10)
        n1 = QLabel("1")
        n1.setObjectName("stepNum")
        n1.setFixedSize(19, 19)
        n1.setAlignment(Qt.AlignCenter)
        s1.addWidget(n1, 0, Qt.AlignTop)
        c1 = QVBoxLayout()
        c1.setSpacing(5)
        h1 = QLabel(t("1. 复制机器码"))
        h1.setObjectName("stepTitle")
        c1.addWidget(h1)
        r1 = QHBoxLayout()
        self._code = QLabel("")
        self._code.setObjectName("machineBox")
        self._code.setTextInteractionFlags(Qt.TextSelectableByMouse)
        r1.addWidget(self._code, 1)
        copy_b = QPushButton(t("复制"))
        copy_b.setObjectName("dark")
        copy_b.clicked.connect(self._copy_machine)
        r1.addWidget(copy_b)
        c1.addLayout(r1)
        hint = QLabel(t("机器码只在本机生成，不联网、不上传。"))
        hint.setObjectName("tip")
        c1.addWidget(hint)
        s1.addLayout(c1, 1)
        fs.addLayout(s1)

        s2 = QHBoxLayout()
        s2.setSpacing(10)
        n2 = QLabel("2")
        n2.setObjectName("stepNum")
        n2.setFixedSize(19, 19)
        n2.setAlignment(Qt.AlignCenter)
        s2.addWidget(n2, 0, Qt.AlignTop)
        c2 = QVBoxLayout()
        c2.setSpacing(6)
        h2 = QLabel(t("2. 获取激活码"))
        h2.setObjectName("stepTitle")
        c2.addWidget(h2)
        # 按钮文字直接显示邮箱号（无需翻译，且与 CONTACT_EMAIL 单一来源）
        buy = QPushButton(CONTACT_EMAIL + "  →")
        buy.setObjectName("ghost")
        buy.clicked.connect(self._contact_author)
        c2.addWidget(buy)
        s2.addLayout(c2, 1)
        fs.addLayout(s2)

        s3 = QHBoxLayout()
        s3.setSpacing(10)
        n3 = QLabel("3")
        n3.setObjectName("stepNum")
        n3.setFixedSize(19, 19)
        n3.setAlignment(Qt.AlignCenter)
        s3.addWidget(n3, 0, Qt.AlignTop)
        c3 = QVBoxLayout()
        c3.setSpacing(6)
        h3 = QLabel(t("3. 输入激活码或邀请码"))
        h3.setObjectName("stepTitle")
        c3.addWidget(h3)
        self._input = QLineEdit()
        self._input.setPlaceholderText(t("在这里粘贴激活码或邀请码…"))
        c3.addWidget(self._input)
        row = QHBoxLayout()
        self._import_b = QPushButton(t("导入 license.dat"))
        self._import_b.setObjectName("ghost")
        self._import_b.clicked.connect(self._import_file)
        row.addWidget(self._import_b)
        self._unlock_b = QPushButton(t("立即解锁"))
        self._unlock_b.setObjectName("gold")
        self._unlock_b.clicked.connect(self._unlock)
        row.addWidget(self._unlock_b, 1)
        c3.addLayout(row)
        s3.addLayout(c3, 1)
        fs.addLayout(s3)
        root.addWidget(self._free_steps)

        # ---- 已激活：原地替换成绑定信息 ----
        self._pro_step = QWidget()
        ps = QHBoxLayout(self._pro_step)
        ps.setContentsMargins(0, 0, 0, 0)
        ps.setSpacing(10)
        ok_mark = QLabel("✓")
        ok_mark.setObjectName("stepNum")
        ok_mark.setFixedSize(19, 19)
        ok_mark.setAlignment(Qt.AlignCenter)
        ps.addWidget(ok_mark, 0, Qt.AlignTop)
        pc = QVBoxLayout()
        pc.setSpacing(5)
        self._pro_title = QLabel(t("激活成功，专业版已解锁"))
        self._pro_title.setObjectName("stepTitle")
        pc.addWidget(self._pro_title)
        self._bound = QLabel("")
        self._bound.setObjectName("machineBox")
        self._bound.setTextInteractionFlags(Qt.TextSelectableByMouse)
        pc.addWidget(self._bound)
        tip = QLabel(t("永久授权 · 一机一码 · 本机重装不限次数 · 基础功能一直免费"))
        tip.setObjectName("tip")
        tip.setWordWrap(True)
        pc.addWidget(tip)
        ps.addLayout(pc, 1)
        root.addWidget(self._pro_step)

        self._result = QLabel("")
        self._result.setObjectName("result")
        self._result.setWordWrap(True)
        root.addWidget(self._result)
        root.addStretch(1)

    def _refresh_state(self) -> None:
        pro = is_pro()
        self._sec.setText(
            t("专业版功能 · 已全部解锁") if pro
            else t("专业版包含 9 项高级功能"))
        for lab, name in zip(self._feat_labels, PRO_FEATURES):
            lab.setText(("✓ " if pro else "🔒 ") + t(name))
            lab.setStyleSheet(
                "color:#e8a33d;" if pro else "color:#c2bcb2;")
        self._free_steps.setVisible(not pro)
        self._pro_step.setVisible(pro)
        self._input.setEnabled(not pro)

    def refresh_state(self) -> None:
        """供外层「关于」窗口在每次打开时刷新（免费次数等）。"""
        self._refresh_state()

    def _copy_machine(self) -> None:
        code = display_machine_code()
        self._code.setText(code)
        if put_text(code):
            self._result.setStyleSheet("color:#237a3b;")
            self._result.setText(t("机器码已复制"))
        else:
            self._result.setStyleSheet("color:#b4481f;")
            self._result.setText(t("复制失败，请手动选中机器码后 Ctrl+C"))

    def _contact_author(self) -> None:
        """VA54.3：打开系统邮件客户端联系作者，机器码自动写进正文。

        程序里不写死购买链接；用户把带机器码的邮件发给作者，作者离线签发
        激活码回传。这样现阶段能联系到作者，以后购买方式变了也不用升级程序。
        """
        QDesktopServices.openUrl(QUrl(contact_mailto()))

    def _import_file(self) -> None:
        """V53.5：选一个 license.dat 导进来激活。

        原生 COM 选文件优先；真的拿不到才退到 Qt 自绘对话框（显式
        DontUseNativeDialog + 置顶，不再碰系统 shell 对话框）。
        V53.4 把「用户取消」也当成失败，取消后紧接着又弹一个 Qt 框，
        看着就像卡死；这里取消即返回，不再弹第二个框。
        """
        if self._picking:
            return
        self._picking = True
        self._import_b.setEnabled(False)
        self._result.setStyleSheet("color:#5c5c62;")
        self._result.setText(t("正在等待选择 license.dat…"))
        QApplication.processEvents()        # 让提示先落到界面上
        try:
            path = self._pick_license_file()
        finally:
            self._picking = False
            self._import_b.setEnabled(True)
        if not path:
            self._result.setText("")        # 用户取消：安静返回
            return
        ok, reason = import_license_file(path)
        self._finish(ok, reason)

    def _pick_license_file(self) -> str:
        """弹原生选文件窗；取消返回空串，环境不支持时抛异常由上层兜底。"""
        from folder_picker import pick_file

        owner = 0
        win = self.window()
        if win is not None and win.isVisible():
            owner = int(win.winId())
        try:
            return pick_file(
                t("导入 license.dat"), str(Path.home()), owner,
                [("license.dat", "*.dat"), (t("所有文件"), "*.*")],
            ) or ""
        except Exception:  # noqa: BLE001 —— 原生对话框不可用
            return self._pick_license_file_qt()

    def _pick_license_file_qt(self) -> str:
        """Qt 自绘兜底：不经系统 shell 对话框，且置顶以免被主窗挡住。"""
        dlg = QFileDialog(self, t("导入 license.dat"), str(Path.home()))
        dlg.setOption(QFileDialog.DontUseNativeDialog, True)
        dlg.setNameFilters(["license.dat (*.dat)", f"{t('所有文件')} (*.*)"])
        dlg.setWindowFlag(Qt.WindowStaysOnTopHint, True)
        dlg.setModal(True)
        if dlg.exec() != QDialog.Accepted:
            return ""
        files = dlg.selectedFiles()
        return files[0] if files else ""

    def _unlock(self) -> None:
        code = self._input.text().strip()
        if not code:
            self._result.setStyleSheet("color:#b4481f;")
            self._result.setText(t("请先输入激活码或邀请码"))
            return
        ok, reason = activate(code)
        self._finish(ok, reason)

    def _finish(self, ok: bool, reason: str) -> None:
        if ok:
            self._result.setStyleSheet("color:#237a3b;")
            self._result.setText(t("激活成功，专业版已解锁"))
            self._refresh_state()
            self.license_changed.emit()
            return
        msgs = {
            "machine_mismatch": t("激活码与本机机器码不匹配"),
            "invite_expired": t("邀请码已过期"),
            "invalid_code": t("激活码无效，请检查后重试"),
            "save_failed": t("保存授权失败，请检查配置目录权限"),
        }
        self._result.setStyleSheet("color:#b4481f;")
        self._result.setText(msgs.get(reason, t("激活失败，请重试")))

    def retranslate_ui(self, _code: str = "") -> None:
        self._sec.setText(
            t("专业版功能 · 已全部解锁") if is_pro()
            else t("专业版包含 9 项高级功能"))
        for lab, name in zip(self._feat_labels, PRO_FEATURES):
            lab.setText(("✓ " if is_pro() else "🔒 ") + t(name))
        self._input.setPlaceholderText(t("在这里粘贴激活码或邀请码…"))
        self._import_b.setText(t("导入 license.dat"))
        self._unlock_b.setText(t("立即解锁"))
        self._pro_title.setText(t("激活成功，专业版已解锁"))


class UpgradeDialog(QDialog):
    """旧版独立升级窗的兼容壳（V53.2 起程序入口不再使用它）。

    保留类名、窗口标题与 _input 属性，旧脚本 / 自测仍可构造；
    实际界面复用 LicensePanel，授权逻辑完全一致。
    """

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle(t("升级到专业版"))
        self.setModal(True)
        self.setMinimumWidth(480)
        self.setStyleSheet("QDialog { background:#ffffff; }")
        root = QVBoxLayout(self)
        root.setContentsMargins(20, 18, 20, 18)
        self._panel = LicensePanel(self)
        root.addWidget(self._panel)
        note = QLabel(t("永久授权 · 一机一码 · 本机重装不限次数 · 基础功能一直免费"))
        note.setStyleSheet("color:#a39a90; font-size:10px;")
        root.addWidget(note)
        LANG.changed.connect(self.retranslate_ui)

    @property
    def _input(self) -> QLineEdit:
        return self._panel._input

    @property
    def _result(self) -> QLabel:
        return self._panel._result

    def retranslate_ui(self, _code: str = "") -> None:
        self.setWindowTitle(t("升级到专业版"))

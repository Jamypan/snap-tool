# -*- coding: utf-8 -*-
"""SnapTool 离线授权核心（V53）。

设计要点：
1. 机器码取「主板序列号 + 系统盘序列号」规范化后做 SHA-256，格式化为
   XXXX-XXXX-XXXX-XXXX。只在本机计算，不联网、不上传。
2. 激活码绑定机器码：ST-PERM-<机器码短哈希>-<签名>，一机一码。
3. 邀请码不绑机器：ST-INV-<到期时间>-<签名>，任何机器可用，但必须在
   到期时间之前兑换；兑换成功后写入本机 license.dat，等同永久授权。
   默认截止为当前时间30天后，调试可用 SNAPTOOL_INVITE_DEADLINE 覆盖。
4. 授权状态存 %APPDATA%/SnapTool/license.dat（或 SNAPTOOL_HOME/license.dat），
   带 HMAC 签名，防手改。
5. 验签只用标准库 hmac/hashlib，不联网、不扣款、不依赖第三方包。

注意：离线方案的密钥必然随程序分发，只能防普通用户误改，不能防逆向。
需要强保护应改用非对称签名 + 服务端，那超出本离线工具的范畴。
"""
from __future__ import annotations

import hashlib
import hmac
import json
import os
import re
import subprocess
import sys
from datetime import datetime, timedelta
from pathlib import Path

# 联系作者的邮箱（VA54.3：授权页第 2 步用它生成 mailto，不写死任何购买 URL）。
# 放在这里是为了让 snapui.py 与 lic_ui.py 共用同一份定义，避免二者循环导入。
CONTACT_EMAIL = "283096251@qq.com"

# 签发/验签共用密钥。签发工具 license_tool.py 必须保管好，不要随 exe 发出去。
_SECRET = b"SnapTool-Offline-License-V53-20261128-DoNotShare"

# 邀请码默认截止时间（当前时间30天后，北京时间）
# 调试期可用环境变量覆盖；正式发布时可去掉 os.environ 覆盖，只留常量。
def _default_invite_deadline() -> str:
    """计算默认截止时间：当前时间 + 30 天（北京时间）"""
    # 获取当前 UTC 时间
    now_utc = datetime.utcnow()
    # 转换为北京时间（UTC+8）
    now_beijing = now_utc + timedelta(hours=8)
    # 取整到当天 00:00:00，然后加 30 天
    deadline_beijing = now_beijing.replace(hour=0, minute=0, second=0, microsecond=0) + timedelta(days=30)
    return deadline_beijing.strftime("%Y%m%d%H%M%S")

INVITE_DEADLINE = os.environ.get("SNAPTOOL_INVITE_DEADLINE", _default_invite_deadline())
if not re.fullmatch(r"\d{14}", INVITE_DEADLINE or ""):
    INVITE_DEADLINE = _default_invite_deadline()

# 未授权时每天可免费使用高级功能的次数（全局共享，跨日清零）。
# 调试期可用环境变量覆盖；后期改成常量即可。
DAILY_FREE_USES = 3
try:
    DAILY_FREE_USES = max(0, int(
        os.environ.get("SNAPTOOL_DAILY_FREE_USES", str(DAILY_FREE_USES))))
except (TypeError, ValueError):
    pass

CODE_PREFIX = "ST-"
LICENSE_VERSION = 1


# ---------------------------------------------------------------- 路径
def config_dir() -> Path:
    override = os.environ.get("SNAPTOOL_HOME")
    if override:
        return Path(override)
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return Path(base) / "SnapTool"


def license_path() -> Path:
    return config_dir() / "license.dat"


# ---------------------------------------------------------------- 机器码
# 三条原则（V53.1 修复机器码漂移）：
#   1. 只用「插拔外设不会变」的标识：主板序列号 / SMBIOS UUID / CPU ID /
#      注册表 MachineGuid；
#   2. 磁盘不许再取「第一块」——旧版就是栽在这里：只要插着 U 盘或移动硬盘，
#      Win32_DiskDrive 的第一块盘就变成外接盘，拔掉后机器码立刻改变；
#   3. 保留多组候选摘要，兼容旧算法算出的机器码，已激活用户不会失效。

def _ps(cmd: str, timeout: int = 25) -> str:
    """执行 PowerShell 并返回 stdout；任何异常都返回空串，不抛出。"""
    if sys.platform != "win32":
        return ""
    try:
        startup = subprocess.STARTUPINFO()  # type: ignore[attr-defined]
        startup.dwFlags |= subprocess.STARTF_USESHOWWINDOW  # type: ignore[attr-defined]
        startup.wShowWindow = 0
        cp = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
            capture_output=True, text=True, timeout=timeout, startupinfo=startup,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
        return (cp.stdout or "").strip()
    except Exception:  # noqa: BLE001
        return ""


# 组装机 / 虚拟机常见的占位值：出现即视为「没有真实序列号」，不参与机器码
_INVALID_HW = {
    "", "0", "none", "null", "n/a", "na", "unknown", "not specified",
    "not applicable", "default string", "to be filled by o.e.m.",
    "to be filled by oem", "system serial number", "system manufacturer",
    "ffffffff-ffff-ffff-ffff-ffffffffffff",
    "00000000-0000-0000-0000-000000000000",
    "03000200-0400-0500-0006-000700080009",  # 大量 OEM 机器共用的 UUID
}


def _valid_hw(value: str) -> bool:
    s = (value or "").strip()
    return len(s) >= 4 and s.lower() not in _INVALID_HW


def _hardware_ids() -> dict:
    """采集硬件标识（只读、不联网）。磁盘返回全部，绝不取第一块。"""
    ids = {"board": "", "uuid": "", "cpuid": "", "guid": "", "disks": []}
    if sys.platform != "win32":
        return ids
    ps = (
        "$b=(Get-CimInstance Win32_BaseBoard).SerialNumber; "
        "Write-Output ('B=' + $b); "
        "$u=(Get-CimInstance Win32_ComputerSystemProduct).UUID; "
        "Write-Output ('U=' + $u); "
        "$c=(Get-CimInstance Win32_Processor | Select-Object -First 1).ProcessorId; "
        "Write-Output ('C=' + $c); "
        "Get-CimInstance Win32_DiskDrive | ForEach-Object "
        "{ Write-Output ('D=' + $_.SerialNumber) }"
    )
    for line in (_ps(ps) or "").splitlines():
        line = line.strip()
        if len(line) < 3 or line[1] != "=":
            continue
        tag, val = line[0], line[2:].strip()
        if tag == "B":
            ids["board"] = val
        elif tag == "U":
            ids["uuid"] = val
        elif tag == "C":
            ids["cpuid"] = val
        elif tag == "D" and val and val not in ids["disks"]:
            ids["disks"].append(val)
    # MachineGuid：系统安装时生成，日常运行绝对不变，只有重装系统才会变
    try:
        import winreg
        with winreg.OpenKey(
            winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Cryptography", 0,
            winreg.KEY_READ | getattr(winreg, "KEY_WOW64_64KEY", 0),
        ) as key:
            ids["guid"] = str(winreg.QueryValueEx(key, "MachineGuid")[0]).strip()
    except Exception:  # noqa: BLE001
        pass
    return ids


_MACHINE_DIGESTS: list[str] | None = None
_MACHINE_DIGEST: str | None = None  # 自测注入：非 None 时作为唯一候选
_PRO_OVERRIDE: bool | None = None  # 仅自测注入用；None 表示按真实授权判断


def set_pro_override(value: bool | None) -> None:
    """测试专用：强制授权态；None 恢复真实判断。"""
    global _PRO_OVERRIDE
    _PRO_OVERRIDE = value


def _digest16(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]


def machine_digests() -> list[str]:
    """本机全部可接受的机器摘要，第 0 项为展示 / 签发用主码。

    主码只用主板 + SMBIOS UUID + CPU，三者都不受插拔外设影响；
    其余候选用于单项兜底与旧算法兼容（旧算法 = 主板 + 第一块磁盘，
    第一块盘可能是外接盘，所以这里对每块盘各生成一个候选）。
    """
    global _MACHINE_DIGESTS
    if _MACHINE_DIGEST is not None:  # 自测注入优先
        return [_MACHINE_DIGEST]
    if _MACHINE_DIGESTS is not None:
        return _MACHINE_DIGESTS

    ids = _hardware_ids()
    board, uuid = ids["board"], ids["uuid"]
    cpuid, guid = ids["cpuid"], ids["guid"]

    raws: list[str] = []
    combo: list[str] = []
    if _valid_hw(board):
        combo.append("B=" + board)
    if _valid_hw(uuid):
        combo.append("U=" + uuid)
    if _valid_hw(cpuid):
        combo.append("C=" + cpuid)
    if combo:
        raws.append(";".join(combo))
    if _valid_hw(board):
        raws.append("B=" + board)
    if _valid_hw(uuid):
        raws.append("U=" + uuid)
    if _valid_hw(guid):
        raws.append("G=" + guid)
    if _valid_hw(cpuid):
        raws.append("C=" + cpuid)
    # 旧算法兼容：主板原始值 + 每一块磁盘（旧版取 First 1，会随插拔漂移）
    for disk in ids["disks"]:
        raws.append("B=" + board + ";D=" + disk)
    raws.append("FALLBACK=" + os.environ.get("COMPUTERNAME", "")
                + ":" + os.environ.get("USERNAME", ""))

    out: list[str] = []
    for raw in raws:
        d = _digest16(raw)
        if d not in out:
            out.append(d)
    _MACHINE_DIGESTS = out or ["0000000000000000"]
    return _MACHINE_DIGESTS


def machine_digest() -> str:
    """展示与签发用的主摘要（候选列表第 0 项，硬件只采集一次）。"""
    return machine_digests()[0]


def machine_matches(digest: str) -> bool:
    """给定摘要是否属于本机（任一候选命中即算）。"""
    return (digest or "").strip().lower() in machine_digests()


def machine_code() -> str:
    """展示给用户的机器码：XXXX-XXXX-XXXX-XXXX。"""
    d = machine_digest()
    return "-".join(d[i:i + 4].upper() for i in range(0, 16, 4))


def display_machine_code() -> str:
    """界面上展示的机器码：已激活时沿用 license.dat 里绑定的码。

    这样把机器码算法修正后（主码从旧算法漂移过来的用户），界面上不会
    突然出现一个「从没见过的新码」，用户看到的仍是当初激活用的那个。
    """
    data = load_license()
    if data and data.get("type") == "PERM":
        m = str(data.get("machine") or "").strip().lower()
        if len(m) == 16 and machine_matches(m):
            return "-".join(m[i:i + 4].upper() for i in range(0, 16, 4))
    return machine_code()


def normalize_machine_code(text: str) -> str:
    """把用户粘贴的机器码归一成 16 位小写十六进制；非法返回空串。"""
    s = re.sub(r"[^0-9a-fA-F]", "", text or "")
    return s.lower() if len(s) == 16 else ""


# ---------------------------------------------------------------- 签名
def _sign(payload: str) -> str:
    return hmac.new(_SECRET, payload.encode("utf-8"), hashlib.sha256).hexdigest()[:16]


def _verify(payload: str, sig: str) -> bool:
    return hmac.compare_digest(_sign(payload), (sig or "").lower())


# ---------------------------------------------------------------- 激活码
def make_activation_code(machine: str) -> str:
    """按机器码生成永久激活码（签发工具调用）。machine 为 16 位 hex 或带横杠展示码。"""
    d = normalize_machine_code(machine)
    if not d:
        return ""
    payload = f"PERM.{d}"
    return CODE_PREFIX + payload + "-" + _sign(payload)


def make_invite_code(deadline: str = INVITE_DEADLINE) -> str:
    """生成邀请码（签发工具调用）。deadline 格式 YYYYMMDDHHMMSS。"""
    if not re.fullmatch(r"\d{14}", deadline or ""):
        return ""
    payload = f"INV.{deadline}"
    return CODE_PREFIX + payload + "-" + _sign(payload)


def parse_code(code: str) -> tuple[str, dict]:
    """解析激活码 / 邀请码，返回 (类型, 数据)；失败返回 ("", {})。"""
    raw = (code or "").strip()
    if not raw.upper().startswith(CODE_PREFIX):
        return "", {}
    # payload 必须保留原始大小写：签名是基于小写机器码hex算的，
    # 若整串 upper 会让验签失败。只有前缀判断才用大写。
    body = raw[len(CODE_PREFIX):]
    # 最后一段是签名，前面是 payload
    if "-" not in body:
        return "", {}
    payload, sig = body.rsplit("-", 1)
    if not _verify(payload, sig):
        return "", {}
    fields = payload.split(".")
    if len(fields) == 2 and fields[0] == "PERM" and normalize_machine_code(fields[1]):
        return "PERM", {"machine": normalize_machine_code(fields[1])}
    if len(fields) == 2 and fields[0] == "INV" and re.fullmatch(r"\d{14}", fields[1]):
        return "INV", {"deadline": fields[1]}
    return "", {}


def _deadline_passed(deadline: str, now: datetime | None = None) -> bool:
    try:
        dt = datetime.strptime(deadline, "%Y%m%d%H%M%S")
    except Exception:  # noqa: BLE001
        return True
    return (now or datetime.now()) > dt


# ---------------------------------------------------------------- license.dat
def _license_text(record: dict) -> str:
    core = "|".join(str(record.get(k, "")) for k in ("v", "type", "machine", "time", "source"))
    data = dict(record)
    data["sig"] = _sign(core)
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def save_license(record: dict) -> bool:
    try:
        path = license_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".dat.tmp")
        tmp.write_text(_license_text(record), encoding="utf-8")
        tmp.replace(path)
        return True
    except Exception:  # noqa: BLE001
        return False


def load_license() -> dict | None:
    try:
        data = json.loads(license_path().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        core = "|".join(str(data.get(k, "")) for k in ("v", "type", "machine", "time", "source"))
        if not _verify(core, str(data.get("sig", ""))):
            return None
        if str(data.get("v")) != str(LICENSE_VERSION):
            return None
        return data
    except Exception:  # noqa: BLE001
        return None


def is_pro() -> bool:
    """当前是否拥有专业版授权（只认本机绑定 + 未篡改）。"""
    if _PRO_OVERRIDE is not None:
        return bool(_PRO_OVERRIDE)
    data = load_license()
    if not data or data.get("type") != "PERM":
        return False
    return machine_matches(str(data.get("machine")))


def license_status() -> str:
    """给界面显示的一行状态。"""
    if is_pro():
        return "permanent"
    return "trial"


def activate(code: str) -> tuple[bool, str]:
    """输入激活码或邀请码；成功写入 license.dat 并返回 (成功, 说明键)。"""
    kind, data = parse_code(code)
    if kind == "PERM":
        if not machine_matches(data["machine"]):
            return False, "machine_mismatch"
        ok = save_license({
            "v": LICENSE_VERSION, "type": "PERM",
            "machine": machine_digest(),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "code",
        })
        return (True, "ok") if ok else (False, "save_failed")
    if kind == "INV":
        if _deadline_passed(data["deadline"]):
            return False, "invite_expired"
        ok = save_license({
            "v": LICENSE_VERSION, "type": "PERM",
            "machine": machine_digest(),
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "source": "invite",
        })
        return (True, "ok") if ok else (False, "save_failed")
    return False, "invalid_code"


def import_license_file(path: str) -> tuple[bool, str]:
    """从外部 license.dat 导入（文件内容必须为本机有效授权）。"""
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        core = "|".join(str(data.get(k, "")) for k in ("v", "type", "machine", "time", "source"))
        if not _verify(core, str(data.get("sig", ""))):
            return False, "invalid_code"
        if data.get("type") != "PERM" or not machine_matches(str(data.get("machine"))):
            return False, "machine_mismatch"
        ok = save_license(data)
        return (True, "ok") if ok else (False, "save_failed")
    except Exception:  # noqa: BLE001
        return False, "invalid_code"


def export_license_file(path: str) -> bool:
    data = load_license()
    if not data:
        return False
    try:
        Path(path).write_text(_license_text(data), encoding="utf-8")
        return True
    except Exception:  # noqa: BLE001
        return False


# ---------------------------------------------------------------- 每日免费次数
def usage_path() -> Path:
    """每日免费次数的记录文件（与 license.dat 同目录）。"""
    return config_dir() / "usage.json"


def _usage_text(record: dict) -> str:
    core = "|".join(str(record.get(k, "")) for k in ("date", "count"))
    data = dict(record)
    data["sig"] = _sign("USAGE." + core)
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def load_usage() -> dict | None:
    """读取当日计数；跨日自动清零。文件损坏/签名不符返回 None。"""
    today = datetime.now().strftime("%Y-%m-%d")
    try:
        data = json.loads(usage_path().read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return None
        core = "|".join(str(data.get(k, "")) for k in ("date", "count"))
        if not _verify("USAGE." + core, str(data.get("sig", ""))):
            return None
        if str(data.get("date")) != today:
            return {"date": today, "count": 0}
        return {"date": today, "count": max(0, int(data.get("count", 0)))}
    except Exception:  # noqa: BLE001
        return None


def save_usage(record: dict) -> bool:
    try:
        path = usage_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".json.tmp")
        tmp.write_text(_usage_text(record), encoding="utf-8")
        tmp.replace(path)
        return True
    except Exception:  # noqa: BLE001
        return False


def daily_free_left() -> int:
    """当日剩余免费次数（已授权也返回上限，便于界面显示）。"""
    if DAILY_FREE_USES <= 0:
        return 0
    rec = load_usage()
    used = int(rec.get("count", 0)) if rec else 0
    return max(0, DAILY_FREE_USES - used)


def consume_free_use() -> tuple[bool, int]:
    """消耗一次当日免费额度；返回 (是否放行, 剩余次数)。"""
    if DAILY_FREE_USES <= 0:
        return False, 0
    rec = load_usage() or {
        "date": datetime.now().strftime("%Y-%m-%d"), "count": 0}
    used = int(rec.get("count", 0))
    if used >= DAILY_FREE_USES:
        return False, 0
    rec["count"] = used + 1
    save_usage(rec)
    return True, max(0, DAILY_FREE_USES - rec["count"])

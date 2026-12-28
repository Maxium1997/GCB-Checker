"""本機資訊與適用基準判斷。"""

from __future__ import annotations

import getpass
import os
import platform
import re
import socket
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

from gcbchecker.collectors import CollectError, RegistrySource
from gcbchecker.evaluate import MISSING

_CV = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
_APP_PATHS = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"


@dataclass
class HostInfo:
    hostname: str
    machine_guid: str
    os_name: str
    os_build: int
    installation_type: str
    products: list[str]
    chrome_version: str = ""
    edge_version: str = ""
    os_release: str = ""
    user: str = ""
    # 未偵測到安裝、但已有派送原則的產品；仍會檢查原則設定
    policy_only: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)


def _str(v) -> str:
    return "" if v is MISSING or v is None else str(v)


def _exe_path(reg: RegistrySource, exe: str) -> str | None:
    """App Paths 登記的執行檔路徑；未安裝時回傳 None。"""
    for hive in ("HKLM", "HKCU"):
        v = reg.get(hive, f"{_APP_PATHS}\\{exe}", "")
        if v is not MISSING:
            return _str(v).strip().strip('"')
    return None


_EDGE_EXE = r"Microsoft\Edge\Application\msedge.exe"
_EDGE_POLICY = r"SOFTWARE\Policies\Microsoft\Edge"


def find_installed_exe(product: str) -> str | None:
    """App Paths 沒有登記時，改看 Edge（Chromium）的預設安裝位置。舊版 Edge 不在這些位置。"""
    if product != "edge":
        return None
    for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        base = os.environ.get(var)
        if base:
            exe = os.path.join(base, *_EDGE_EXE.split("\\"))
            if os.path.isfile(exe):
                return exe
    return None


def policy_only_products(reg: RegistrySource, products: list[str]) -> list[str]:
    """未安裝新版 Edge，但 HKLM 已有 Edge 原則時回傳 ["edge"]。"""
    if "edge" in products:
        return []
    try:
        found = reg.list_values("HKLM", _EDGE_POLICY) is not MISSING
    except CollectError:
        return []
    return ["edge"] if found else []


_VERSION_DIR = re.compile(r"^\d+\.\d+\.\d+\.\d+$")


def _version_beside(exe_path: str) -> str:
    """Chrome 與 Edge 在執行檔旁有以版本號命名的資料夾，取最大者。"""
    try:
        folder = Path(os.path.expandvars(exe_path)).parent
        names = [p.name for p in folder.iterdir() if p.is_dir() and _VERSION_DIR.match(p.name)]
    except OSError:
        return ""
    if not names:
        return ""
    return max(names, key=lambda n: tuple(int(x) for x in n.split(".")))


_BEACON = {"chrome": r"Software\Google\Chrome\BLBeacon", "edge": r"Software\Microsoft\Edge\BLBeacon"}


def browser_version(reg: RegistrySource, product: str, exe_path: str) -> str:
    """先看安裝資料夾（全電腦一致），再看 HKLM、HKCU 的 BLBeacon；都讀不到時回傳空字串。"""
    found = _version_beside(exe_path) if exe_path else ""
    if found:
        return found
    for hive in ("HKLM", "HKCU"):
        v = _str(reg.get(hive, _BEACON[product], "version"))
        if v:
            return v
    return ""


def detect_products(
    reg: RegistrySource, find_exe: Callable[[str], str | None] = lambda product: None,
) -> tuple[list[str], dict[str, str]]:
    """回傳適用的產品代碼（windows11、windows10、chrome、edge）與版本資訊。"""
    build_raw = _str(reg.get("HKLM", _CV, "CurrentBuildNumber")) or _str(reg.get("HKLM", _CV, "CurrentBuild"))
    build = int(build_raw) if build_raw.isdigit() else 0
    itype = _str(reg.get("HKLM", _CV, "InstallationType"))
    products: list[str] = []
    if itype.lower() == "client" or not itype:
        if build >= 22000:
            products.append("windows11")
        elif build >= 10240:
            products.append("windows10")
    info = {"build": str(build), "installation_type": itype,
            # 1507～2009 的功能更新版本，規則的「僅適用 1709 以前」依此判斷
            "release": _str(reg.get("HKLM", _CV, "ReleaseId"))}
    for product, exe in (("chrome", "chrome.exe"), ("edge", "msedge.exe")):
        path = _exe_path(reg, exe)
        if path is None:
            path = find_exe(product)
        if path is not None:
            products.append(product)
            info[f"{product}_version"] = browser_version(reg, product, path)
    return products, info


def host_info(reg: RegistrySource) -> HostInfo:
    products, info = detect_products(reg, find_installed_exe)
    product_name = _str(reg.get("HKLM", _CV, "ProductName"))
    display = _str(reg.get("HKLM", _CV, "DisplayVersion"))
    build = int(info["build"])
    # Windows 11 的 ProductName 仍寫 Windows 10，依組建編號修正。
    if build >= 22000 and product_name.startswith("Windows 10"):
        product_name = "Windows 11" + product_name[len("Windows 10"):]
    os_name = " ".join(p for p in (product_name or platform.platform(), display) if p)
    # 讀不到 MachineGuid 時留空，由伺服器改用電腦名稱辨識；不以網卡 MAC 位址代替。
    guid = _str(reg.get("HKLM", r"SOFTWARE\Microsoft\Cryptography", "MachineGuid"))
    return HostInfo(
        hostname=socket.gethostname(),
        machine_guid=guid,
        os_name=os_name,
        os_build=build,
        installation_type=info["installation_type"],
        products=products,
        chrome_version=info.get("chrome_version", ""),
        edge_version=info.get("edge_version", ""),
        os_release=info["release"],
        user=current_user(),
        policy_only=policy_only_products(reg, products),
    )


def current_user() -> str:
    """檢測時的帳戶。HKCU 的規則只代表這個帳戶的設定。"""
    try:
        name = getpass.getuser()
    except (OSError, KeyError, ImportError):
        return ""
    domain = os.environ.get("USERDOMAIN", "")
    return f"{domain}\\{name}" if domain and is_windows() else name


def is_windows() -> bool:
    return sys.platform == "win32"


def is_admin() -> bool:
    if not is_windows():
        return False
    import ctypes

    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except OSError:
        return False

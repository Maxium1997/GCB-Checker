"""本機資訊與適用基準判斷。"""

from __future__ import annotations

import platform
import socket
import sys
import uuid
from dataclasses import asdict, dataclass

from gcbchecker.collectors import RegistrySource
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

    def to_dict(self) -> dict:
        return asdict(self)


def _str(v) -> str:
    return "" if v is MISSING or v is None else str(v)


def _installed(reg: RegistrySource, exe: str) -> bool:
    for hive in ("HKLM", "HKCU"):
        if reg.get(hive, f"{_APP_PATHS}\\{exe}", "") is not MISSING:
            return True
    return False


def detect_products(reg: RegistrySource) -> tuple[list[str], dict[str, str]]:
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
    info = {"build": str(build), "installation_type": itype}
    if _installed(reg, "chrome.exe"):
        products.append("chrome")
        info["chrome_version"] = _str(reg.get("HKCU", r"Software\Google\Chrome\BLBeacon", "version"))
    if _installed(reg, "msedge.exe"):
        products.append("edge")
        info["edge_version"] = _str(reg.get("HKCU", r"Software\Microsoft\Edge\BLBeacon", "version"))
    return products, info


def host_info(reg: RegistrySource) -> HostInfo:
    products, info = detect_products(reg)
    product_name = _str(reg.get("HKLM", _CV, "ProductName"))
    display = _str(reg.get("HKLM", _CV, "DisplayVersion"))
    build = int(info["build"])
    # Windows 11 的 ProductName 仍寫 Windows 10，依組建編號修正。
    if build >= 22000 and product_name.startswith("Windows 10"):
        product_name = "Windows 11" + product_name[len("Windows 10"):]
    os_name = " ".join(p for p in (product_name or platform.platform(), display) if p)
    guid = _str(reg.get("HKLM", r"SOFTWARE\Microsoft\Cryptography", "MachineGuid")) or str(uuid.getnode())
    return HostInfo(
        hostname=socket.gethostname(),
        machine_guid=guid,
        os_name=os_name,
        os_build=build,
        installation_type=info["installation_type"],
        products=products,
        chrome_version=info.get("chrome_version", ""),
        edge_version=info.get("edge_version", ""),
    )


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

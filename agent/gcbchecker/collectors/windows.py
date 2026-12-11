"""在 Windows 上實際讀取設定。只在 Windows 匯入。"""

from __future__ import annotations

import os
# 只執行系統內建的 secedit 與 auditpol
import subprocess  # nosec B404
import tempfile
from pathlib import Path
from typing import Any

import winreg  # type: ignore[import-not-found]

from gcbchecker.collectors import AuditSource, CollectError, SeceditSource, decode_text
from gcbchecker.evaluate import MISSING

_HIVES = {"HKLM": winreg.HKEY_LOCAL_MACHINE, "HKCU": winreg.HKEY_CURRENT_USER}
_CREATE_NO_WINDOW = 0x08000000


class WindowsRegistry:
    def get(self, hive: str, key: str, value: str) -> Any:
        access = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        try:
            with winreg.OpenKey(_HIVES[hive], key.strip("\\"), 0, access) as h:
                data, rtype = winreg.QueryValueEx(h, value)
        except FileNotFoundError:
            return MISSING
        except PermissionError as exc:
            raise CollectError(f"無權限讀取 {hive}\\{key}") from exc
        except OSError as exc:
            raise CollectError(f"讀取 {hive}\\{key}\\{value} 失敗：{exc}") from exc
        if rtype == winreg.REG_BINARY and isinstance(data, bytes):
            return data.hex()
        return data

    def list_values(self, hive: str, key: str) -> Any:
        access = winreg.KEY_READ | winreg.KEY_WOW64_64KEY
        try:
            with winreg.OpenKey(_HIVES[hive], key.strip("\\"), 0, access) as h:
                values = []
                i = 0
                while True:
                    try:
                        name, data, _ = winreg.EnumValue(h, i)
                    except OSError:
                        break
                    if name:
                        values.append((name.lower(), data))
                    i += 1
        except FileNotFoundError:
            return MISSING
        except PermissionError as exc:
            raise CollectError(f"無權限讀取 {hive}\\{key}") from exc
        if not values:
            return MISSING
        return [str(d) for _, d in sorted(values)]


def _system_tool(name: str) -> str:
    """以完整路徑呼叫系統工具，避免以系統管理員身分執行時被 PATH 或目前資料夾中的同名程式取代。"""
    return os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", name)


def _run(args: list[str]) -> None:
    args = [_system_tool(args[0] + ".exe"), *args[1:]]
    # 參數只有固定字串與暫存檔路徑，不含外部輸入
    proc = subprocess.run(args, capture_output=True, creationflags=_CREATE_NO_WINDOW, timeout=120)  # nosec B603
    if proc.returncode != 0:
        out = decode_text(proc.stdout + proc.stderr).strip()
        raise CollectError(f"{args[0]} 執行失敗（{proc.returncode}）：{out[:200]}")


def export_secedit() -> SeceditSource:
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "secpol.inf"
        _run(["secedit", "/export", "/cfg", str(cfg), "/areas", "SECURITYPOLICY", "USER_RIGHTS", "/quiet"])
        return SeceditSource.from_text(decode_text(cfg.read_bytes()))


def export_auditpol() -> AuditSource:
    with tempfile.TemporaryDirectory() as tmp:
        out = Path(tmp) / "audit.csv"
        _run(["auditpol", "/backup", f"/file:{out}"])
        return AuditSource.from_text(decode_text(out.read_bytes()))

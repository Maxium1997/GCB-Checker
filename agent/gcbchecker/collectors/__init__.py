"""資料收集：登錄檔、安全性原則（secedit）、稽核原則（auditpol）。

解析函式與作業系統無關，可在任何平台測試；實際讀取 Windows 的部分在 windows.py。
"""

from __future__ import annotations

import csv
import io
from typing import Any, Protocol

from gcbchecker.evaluate import MISSING


class CollectError(Exception):
    """讀取設定失敗，結果應記為異常。"""


class RegistrySource(Protocol):
    def get(self, hive: str, key: str, value: str) -> Any: ...

    def list_values(self, hive: str, key: str) -> Any:
        """機碼下所有值的資料（依名稱排序）；機碼不存在時回傳 MISSING。"""
        ...


class DictRegistry:
    """以字典模擬登錄檔，供測試與離線重播使用。鍵為 (hive, key, value)，不分大小寫。"""

    def __init__(self, data: dict[tuple[str, str, str], Any] | None = None):
        self._data = {self._k(*k): v for k, v in (data or {}).items()}

    @staticmethod
    def _k(hive: str, key: str, value: str) -> tuple[str, str, str]:
        return hive.upper(), key.strip("\\").lower(), value.lower()

    def get(self, hive: str, key: str, value: str) -> Any:
        return self._data.get(self._k(hive, key, value), MISSING)

    def list_values(self, hive: str, key: str) -> Any:
        h, k, _ = self._k(hive, key, "")
        found = sorted((v, data) for (hh, kk, v), data in self._data.items() if hh == h and kk == k and v)
        if not found:
            return MISSING
        return [data for _, data in found]


def decode_text(raw: bytes) -> str:
    """secedit 與 auditpol 輸出可能是 UTF-16 或 UTF-8，依 BOM 判斷。"""
    if raw.startswith(b"\xff\xfe") or raw.startswith(b"\xfe\xff"):
        return raw.decode("utf-16")
    if raw.startswith(b"\xef\xbb\xbf"):
        return raw[3:].decode("utf-8")
    if len(raw) > 1 and raw[1:2] == b"\x00":
        return raw.decode("utf-16-le")
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp950", errors="replace")


def _inf_value(raw: str) -> Any:
    s = raw.strip()
    if s.startswith('"') and s.endswith('"') and len(s) >= 2:
        return s[1:-1]
    try:
        return int(s)
    except ValueError:
        return s


def parse_inf(text: str) -> dict[str, dict[str, Any]]:
    """解析 secedit 匯出的 INF（GptTmpl.inf 同格式）。區段與鍵名不分大小寫。"""
    sections: dict[str, dict[str, Any]] = {}
    current: dict[str, Any] | None = None
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("[") and line.endswith("]"):
            current = sections.setdefault(line[1:-1].strip().lower(), {})
            continue
        if current is None or "=" not in line:
            continue
        key, _, value = line.partition("=")
        current[key.strip().lower()] = _inf_value(value)
    return sections


class SeceditSource:
    def __init__(self, sections: dict[str, dict[str, Any]]):
        self._sections = sections

    @classmethod
    def from_text(cls, text: str) -> "SeceditSource":
        return cls(parse_inf(text))

    # 匯出 SECURITYPOLICY 與 USER_RIGHTS 時一定會有的區段；缺少代表匯出不完整，
    # 不能把「整段不見」當成「沒有指派任何帳戶」。
    REQUIRED_SECTIONS = ("system access", "privilege rights")

    def get(self, section: str, key: str) -> Any:
        sec = self._sections.get(section.lower())
        if sec is None:
            if section.lower() in self.REQUIRED_SECTIONS:
                raise CollectError(f"secedit 匯出結果缺少 [{section}] 區段")
            return MISSING
        # 個別權限沒有任何帳戶時，secedit 不會輸出該行，所以單行不存在等同空白。
        return sec.get(key.lower(), MISSING)


# auditpol /backup 的欄位順序固定；中文版 Windows 的欄名可能被翻譯，找不到英文欄名時依位置讀取。
_AUDIT_GUID_COL = 3
_AUDIT_VALUE_COL = 6


def _is_guid(text: str) -> bool:
    t = text.strip()
    return t.startswith("{") and t.endswith("}") and len(t) == 38


def parse_audit_csv(text: str) -> dict[str, int]:
    """解析 auditpol /backup 或 GPO audit.csv，回傳 {子類別 GUID: Setting Value}。"""
    result: dict[str, int] = {}
    rows = [r for r in csv.reader(io.StringIO(text)) if r]
    if not rows:
        return result
    header = [h.strip().lower() for h in rows[0]]
    gi = header.index("subcategory guid") if "subcategory guid" in header else _AUDIT_GUID_COL
    vi = header.index("setting value") if "setting value" in header else _AUDIT_VALUE_COL
    for row in rows[1:]:
        if len(row) <= max(gi, vi):
            continue
        guid = row[gi].strip().lower()
        val = row[vi].strip()
        if _is_guid(guid) and val.isdigit():
            result[guid] = int(val)
    return result


class AuditSource:
    def __init__(self, settings: dict[str, int]):
        self._settings = {k.lower(): v for k, v in settings.items()}

    @classmethod
    def from_text(cls, text: str) -> "AuditSource":
        settings = parse_audit_csv(text)
        if not settings and text.strip():
            # 有輸出卻一筆都讀不到，代表格式不認得；不可當成「全部沒有稽核」。
            raise CollectError("無法解析 auditpol 匯出結果")
        return cls(settings)

    def get(self, guid: str) -> Any:
        g = guid.strip().lower()
        if not g.startswith("{"):
            g = "{" + g + "}"
        # 未列出的子類別等同「沒有稽核」。
        return self._settings.get(g, 0)

"""解析 Group Policy 的 registry.pol（PReg 格式）。"""

from __future__ import annotations

import struct
from dataclasses import dataclass
from typing import Any

REG_SZ, REG_EXPAND_SZ, REG_BINARY, REG_DWORD, REG_MULTI_SZ, REG_QWORD = 1, 2, 3, 4, 7, 11


@dataclass
class PolEntry:
    key: str
    value: str
    type: int
    data: Any

    @property
    def is_delete(self) -> bool:
        """**del.X 表示刪除值 X；**delvals. 表示清空整個機碼。"""
        return self.value.lower().startswith("**del")

    @property
    def target_value(self) -> str:
        v = self.value
        if v.lower().startswith("**del."):
            return v[6:]
        return v


def _decode(rtype: int, raw: bytes) -> Any:
    if rtype == REG_DWORD:
        return struct.unpack("<I", raw[:4])[0] if len(raw) >= 4 else 0
    if rtype == REG_QWORD:
        return struct.unpack("<Q", raw[:8])[0] if len(raw) >= 8 else 0
    if rtype in (REG_SZ, REG_EXPAND_SZ):
        return raw.decode("utf-16-le", errors="replace").rstrip("\x00")
    if rtype == REG_MULTI_SZ:
        parts = raw.decode("utf-16-le", errors="replace").split("\x00")
        return [p for p in parts if p]
    return raw.hex()


def parse_pol(raw: bytes) -> list[PolEntry]:
    if raw[:4] != b"PReg":
        raise ValueError("不是 registry.pol 檔案")
    pos = 8
    out: list[PolEntry] = []
    n = len(raw)

    def read_str(p: int) -> tuple[str, int]:
        end = p
        while end + 1 < n and raw[end:end + 2] != b"\x00\x00":
            end += 2
        return raw[p:end].decode("utf-16-le"), end + 2

    while pos + 2 <= n:
        if raw[pos:pos + 2] != b"[\x00":
            pos += 2
            continue
        pos += 2
        key, pos = read_str(pos)
        pos += 2  # ;
        value, pos = read_str(pos)
        pos += 2
        rtype = struct.unpack("<I", raw[pos:pos + 4])[0]
        pos += 4 + 2
        size = struct.unpack("<I", raw[pos:pos + 4])[0]
        pos += 4 + 2
        data = raw[pos:pos + size]
        pos += size
        pos += 2  # ]
        out.append(PolEntry(key, value, rtype, _decode(rtype, data)))
    return out

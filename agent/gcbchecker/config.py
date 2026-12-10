"""讀取與 EXE 放在一起的 config.json（由網站下載時產生，內含單位回報金鑰）。"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from gcbchecker.upload import DEFAULT_SERVER


@dataclass
class Config:
    server: str = DEFAULT_SERVER
    unit_key: str = ""
    unit_name: str = ""
    upload: bool = True
    packs: list[str] = field(default_factory=list)


def app_dir() -> Path:
    """EXE 所在資料夾；以原始碼執行時為目前資料夾。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path.cwd()


def bundled_dir() -> Path:
    """PyInstaller 解壓後的資源位置；原始碼執行時為專案根目錄。"""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        return Path(base)
    return Path(__file__).resolve().parents[2]


def load_config(path: Path | None = None) -> Config:
    path = path or app_dir() / "config.json"
    if not path.exists():
        return Config()
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    return Config(
        server=str(data.get("server") or DEFAULT_SERVER),
        unit_key=str(data.get("unit_key") or ""),
        unit_name=str(data.get("unit_name") or ""),
        upload=bool(data.get("upload", True)),
        packs=[str(c) for c in data.get("packs") or [] if isinstance(c, str)],
    )

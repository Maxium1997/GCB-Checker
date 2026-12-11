"""讀取與 EXE 放在一起的 config.json（網站下載時產生，只記錄檢查範圍）。"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Config:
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
        packs=[str(c) for c in data.get("packs") or [] if isinstance(c, str)],
    )

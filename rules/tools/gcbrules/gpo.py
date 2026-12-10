"""讀取資安院 GPO 備份（GPMC Backup 格式）中的設定值。"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lxml import etree

from gcbrules.pol import PolEntry, parse_pol

_AGENT = Path(__file__).resolve().parents[3] / "agent"
if str(_AGENT) not in sys.path:
    sys.path.insert(0, str(_AGENT))

from gcbchecker.collectors import decode_text, parse_audit_csv  # noqa: E402

REG_TYPES = {1: "REG_SZ", 2: "REG_EXPAND_SZ", 3: "REG_BINARY", 4: "REG_DWORD", 7: "REG_MULTI_SZ"}


def _split_csv(text: str) -> list[str]:
    out, cur, quoted = [], "", False
    for ch in text:
        if ch == '"':
            quoted = not quoted
            continue
        if ch == "," and not quoted:
            out.append(cur)
            cur = ""
            continue
        cur += ch
    out.append(cur)
    return out


def parse_registry_value(raw: str) -> tuple[int, Any]:
    """GptTmpl.inf [Registry Values] 的「型別,值」。"""
    parts = _split_csv(raw.strip())
    rtype = int(parts[0])
    rest = parts[1:]
    if rtype == 4:
        return rtype, int(rest[0]) if rest and rest[0] != "" else 0
    if rtype == 7:
        return rtype, [p for p in rest if p != ""]
    if rtype == 3:
        val = rest[0] if rest else "0"
        n = int(val) if val.isdigit() else 0
        return rtype, f"{n:02x}"
    return rtype, ",".join(rest)


@dataclass
class GpoBackup:
    machine_pol: list[PolEntry] = field(default_factory=list)
    user_pol: list[PolEntry] = field(default_factory=list)
    system_access: dict[str, Any] = field(default_factory=dict)
    privilege_rights: dict[str, list[str]] = field(default_factory=dict)
    registry_values: dict[str, tuple[int, Any]] = field(default_factory=dict)
    services: dict[str, int] = field(default_factory=dict)
    audit: dict[str, int] = field(default_factory=dict)
    audit_names: dict[str, str] = field(default_factory=dict)
    secopt_names: dict[str, str] = field(default_factory=dict)  # 顯示名稱 → MACHINE\...\value
    fallback: "GpoBackup | None" = None  # 舊版瀏覽器 GPO：目前版本沒有的已淘汰原則改由此取值

    @classmethod
    def load(cls, root: Path) -> "GpoBackup":
        g = cls()
        for pol in root.rglob("registry.pol"):
            entries = parse_pol(pol.read_bytes())
            (g.user_pol if pol.parent.name.lower() == "user" else g.machine_pol).extend(entries)
        for inf in root.rglob("GptTmpl.inf"):
            g._load_inf(decode_text(inf.read_bytes()))
        for csvf in root.rglob("audit.csv"):
            text = decode_text(csvf.read_bytes())
            g.audit.update(parse_audit_csv(text))
            for line in text.splitlines()[1:]:
                cells = _split_csv(line)
                if len(cells) >= 4 and cells[3].startswith("{"):
                    g.audit_names[cells[2].strip().lower()] = cells[3].strip().lower()
        for rep in root.rglob("gpreport.xml"):
            g._load_report(rep)
        return g

    def _load_inf(self, text: str) -> None:
        section = ""
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith(";"):
                continue
            if line.startswith("["):
                section = line.strip("[]").lower()
                continue
            key, sep, value = line.partition("=")
            if not sep:
                continue
            key, value = key.strip(), value.strip()
            if section == "system access":
                v = value.strip('"')
                self.system_access[key.lower()] = int(v) if v.lstrip("-").isdigit() else v
            elif section == "privilege rights":
                self.privilege_rights[key.lower()] = [x.strip() for x in value.split(",") if x.strip()]
            elif section == "registry values":
                self.registry_values[key.lower()] = parse_registry_value(value)
            elif section == "service general setting":
                parts = _split_csv(value)
                self.services[key.strip('"').lower()] = int(parts[0])

    def _load_report(self, path: Path) -> None:
        tree = etree.parse(str(path), etree.XMLParser(recover=True, huge_tree=True))
        for opt in tree.iter("{*}SecurityOptions"):
            key = opt.find("{*}KeyName")
            name = opt.find("{*}Display/{*}Name")
            if key is not None and name is not None:
                self.secopt_names[name.text.strip()] = key.text.strip()

    def pol(self, scope: str) -> list[PolEntry]:
        return self.machine_pol if scope == "Machine" else self.user_pol

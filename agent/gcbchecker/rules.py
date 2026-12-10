"""讀取與驗證規則包 JSON。"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

from gcbchecker.models import Baseline, Rule, RulePack

SCHEMA_VERSION = 1

CHECK_TYPES = {"registry", "registry_list", "secedit", "auditpol", "all", "any"}
OPS = {
    "eq", "ne", "gte", "lte", "range", "in", "exists", "not_exists",
    "set_eq", "set_subset", "contains_all", "includes", "regex",
}
HIVES = {"HKLM", "HKCU"}


class RulePackError(ValueError):
    pass


def _require(obj: dict, key: str, where: str) -> Any:
    if key not in obj:
        raise RulePackError(f"{where} 缺少欄位 {key}")
    return obj[key]


def validate_check(check: dict, where: str) -> None:
    ctype = _require(check, "type", where)
    if ctype not in CHECK_TYPES:
        raise RulePackError(f"{where} 不支援的檢測類型 {ctype}")
    if ctype in ("all", "any"):
        subs = _require(check, "checks", where)
        if not isinstance(subs, list) or not subs:
            raise RulePackError(f"{where} checks 必須是非空陣列")
        for i, sub in enumerate(subs):
            validate_check(sub, f"{where}.checks[{i}]")
        return
    op = _require(check, "op", where)
    if op not in OPS:
        raise RulePackError(f"{where} 不支援的比對運算 {op}")
    if ctype in ("registry", "registry_list"):
        if _require(check, "hive", where) not in HIVES:
            raise RulePackError(f"{where} hive 只能是 HKLM 或 HKCU")
        _require(check, "key", where)
        if ctype == "registry":
            _require(check, "value", where)
    elif ctype == "secedit":
        _require(check, "section", where)
        _require(check, "key", where)
    elif ctype == "auditpol":
        _require(check, "guid", where)
    if op not in ("exists", "not_exists"):
        _require(check, "data", where)


def parse_pack(data: dict, sha256: str = "", source_path: str = "") -> RulePack:
    if data.get("schema_version") != SCHEMA_VERSION:
        raise RulePackError(f"規則包版本不符，需為 {SCHEMA_VERSION}")
    b = _require(data, "baseline", "規則包")
    baseline = Baseline(
        code=_require(b, "code", "baseline"),
        name=_require(b, "name", "baseline"),
        category=b.get("category", ""),
        doc_version=b.get("doc_version", ""),
        gpo_version=b.get("gpo_version", ""),
        product=_require(b, "product", "baseline"),
        platform=b.get("platform", "windows"),
    )
    rules: list[Rule] = []
    seen: set[str] = set()
    for i, r in enumerate(_require(data, "rules", "規則包")):
        where = f"rules[{i}]"
        rid = _require(r, "id", where)
        if rid in seen:
            raise RulePackError(f"{where} TWGCB-ID 重複：{rid}")
        seen.add(rid)
        check = r.get("check")
        if check is not None:
            validate_check(check, f"{where}({rid})")
        rules.append(Rule(
            id=rid,
            seq=int(r.get("seq", i + 1)),
            category=r.get("category", ""),
            title=_require(r, "title", where),
            expected=r.get("expected", ""),
            check=check,
            description=r.get("description", ""),
            setting_path=r.get("setting_path", ""),
            applies=r.get("applies") or {},
            remark=r.get("remark", ""),
        ))
    return RulePack(
        pack_id=_require(data, "pack_id", "規則包"),
        baseline=baseline,
        rules=rules,
        sha256=sha256,
        source_path=source_path,
    )


def load_pack(path: Path) -> RulePack:
    raw = path.read_bytes()
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RulePackError(f"{path.name} 不是有效的 JSON：{exc}") from exc
    return parse_pack(data, hashlib.sha256(raw).hexdigest(), str(path))


def load_packs(directory: Path) -> list[RulePack]:
    packs = [load_pack(p) for p in sorted(directory.glob("*.json"))]
    return packs

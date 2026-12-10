"""依規則內容合成一台「完全符合」與「完全不符合」的電腦，用來驗證規則包與引擎一致。"""

from __future__ import annotations

from typing import Any

from gcbchecker.collectors import AuditSource, DictRegistry, SeceditSource


class FakeSecedit(SeceditSource):
    def __init__(self) -> None:
        super().__init__({})

    def set(self, section: str, key: str, value: Any) -> None:
        self._sections.setdefault(section.lower(), {})[key.lower()] = value


def _good_value(check: dict) -> Any:
    op, data = check["op"], check.get("data")
    if op in ("eq", "gte", "lte", "includes"):
        return data
    if op == "range":
        return data["max"]
    if op == "ne":
        return "Renamed_" + str(data)
    if op in ("set_eq", "set_subset"):
        return ",".join(data) if check["type"] == "secedit" else list(data)
    if op == "in":
        return data[0]
    raise AssertionError(f"未處理的運算 {op}")


def build(packs) -> tuple[DictRegistry, FakeSecedit, AuditSource]:
    reg: dict = {}
    sec = FakeSecedit()
    audit: dict[str, int] = {}

    def apply(check: dict) -> None:
        t = check["type"]
        if t == "all":
            for c in check["checks"]:
                apply(c)
            return
        if t == "any":
            apply(check["checks"][0])
            return
        op = check["op"]
        if t == "registry":
            if op == "not_exists":
                return
            reg[(check["hive"], check["key"], check["value"])] = 1 if op == "exists" else _good_value(check)
        elif t == "registry_list":
            values = ["x"] if op == "exists" else _good_value(check)
            for i, v in enumerate(values, 1):
                reg[(check["hive"], check["key"], str(i))] = v
        elif t == "secedit":
            if not (op == "set_eq" and not check["data"]):
                sec.set(check["section"], check["key"], _good_value(check))
        elif t == "auditpol":
            audit[check["guid"]] = check["data"]

    for pack in packs:
        for rule in pack.rules:
            if rule.check:
                apply(rule.check)
    return DictRegistry(reg), sec, AuditSource(audit)

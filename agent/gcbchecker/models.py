"""資料結構：規則、檢測結果與狀態。"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any


class Status(str, Enum):
    PASS = "pass"  # nosec B105
    FAIL = "fail"
    ERROR = "error"
    MANUAL = "manual"
    NA = "na"

    @property
    def label(self) -> str:
        return STATUS_LABELS[self]


STATUS_LABELS = {
    Status.PASS: "符合",
    Status.FAIL: "不符合",
    Status.ERROR: "異常",
    Status.MANUAL: "人工確認",
    Status.NA: "不適用",
}


@dataclass
class Rule:
    id: str
    seq: int
    category: str
    title: str
    expected: str
    check: dict[str, Any] | None
    description: str = ""
    setting_path: str = ""
    applies: dict[str, Any] = field(default_factory=dict)
    remark: str = ""


@dataclass
class Baseline:
    code: str
    name: str
    category: str
    doc_version: str
    gpo_version: str
    product: str
    platform: str = "windows"


@dataclass
class RulePack:
    pack_id: str
    baseline: Baseline
    rules: list[Rule]
    sha256: str = ""
    source_path: str = ""


@dataclass
class RuleResult:
    rule: Rule
    status: Status
    actual: str = ""
    detail: str = ""


@dataclass
class PackResult:
    pack: RulePack
    results: list[RuleResult] = field(default_factory=list)

    def count(self, status: Status) -> int:
        return sum(1 for r in self.results if r.status == status)

    @property
    def summary(self) -> dict[str, int]:
        return {
            "total": len(self.results),
            "pass": self.count(Status.PASS),
            "fail": self.count(Status.FAIL),
            "error": self.count(Status.ERROR),
            "manual": self.count(Status.MANUAL),
            "na": self.count(Status.NA),
        }

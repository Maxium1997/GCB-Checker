"""執行規則包：逐條讀取設定並判定結果。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from gcbchecker.collectors import AuditSource, CollectError, RegistrySource, SeceditSource
from gcbchecker.evaluate import MISSING, EvaluationError, compare, display
from gcbchecker.models import PackResult, RulePack, RuleResult, Status


class _Lazy:
    """第一次使用時才執行 secedit／auditpol；失敗時記住錯誤，後續規則都記為異常。"""

    def __init__(self, factory: Callable[[], Any] | None):
        self._factory = factory
        self._value: Any = None
        self._error: str | None = None
        self._done = False

    def get(self) -> Any:
        if not self._done:
            self._done = True
            if self._factory is None:
                self._error = "此環境無法讀取"
            else:
                try:
                    self._value = self._factory()
                except CollectError as exc:
                    self._error = str(exc)
                except OSError as exc:
                    self._error = f"無法執行：{exc}"
        if self._error:
            raise CollectError(self._error)
        return self._value


@dataclass
class Sources:
    registry: RegistrySource
    secedit: Callable[[], SeceditSource] | None = None
    auditpol: Callable[[], AuditSource] | None = None


def _major(version: str) -> int | None:
    head = (version or "").split(".")[0]
    return int(head) if head.isdigit() else None


class Engine:
    def __init__(self, sources: Sources, product_version: str = ""):
        self.product_version = product_version
        self.product_major = _major(product_version)
        self.registry = sources.registry
        self._secedit = _Lazy(sources.secedit)
        self._auditpol = _Lazy(sources.auditpol)

    def read(self, check: dict) -> Any:
        ctype = check["type"]
        if ctype == "registry":
            return self.registry.get(check["hive"], check["key"], check["value"])
        if ctype == "registry_list":
            return self.registry.list_values(check["hive"], check["key"])
        if ctype == "secedit":
            return self._secedit.get().get(check["section"], check["key"])
        if ctype == "auditpol":
            return self._auditpol.get().get(check["guid"])
        raise EvaluationError(f"不支援的檢測類型 {ctype}")

    def evaluate(self, check: dict) -> tuple[bool, str]:
        """回傳（是否符合, 實際值文字）。讀取或比對失敗時丟出例外。"""
        ctype = check["type"]
        if ctype in ("all", "any"):
            outcomes = [self.evaluate(sub) for sub in check["checks"]]
            ok = all(o for o, _ in outcomes) if ctype == "all" else any(o for o, _ in outcomes)
            return ok, "；".join(a for _, a in outcomes)
        actual = self.read(check)
        ok = compare(check["op"], actual, check.get("data"), check.get("missing", "fail"))
        return ok, display(actual)

    def not_applicable(self, rule) -> str:
        """依規則的適用版本判斷。版本未知時由 run_rule 記為異常。"""
        major = self.product_major
        if major is None or not rule.applies:
            return ""
        hi, lo = rule.applies.get("max_major"), rule.applies.get("min_major")
        if hi is not None and major > hi:
            return f"僅適用 {hi} 版以前"
        if lo is not None and major < lo:
            return f"僅適用 {lo} 版以後"
        return ""

    def run_rule(self, rule) -> RuleResult:
        if rule.applies and self.product_major is None:
            # 不知道版本就無法判斷這條是否適用，記為異常比誤判為不符合好。
            return RuleResult(rule, Status.ERROR, "", "無法取得產品版本，無法判斷是否適用")
        reason = self.not_applicable(rule)
        if reason:
            # 目前設定值欄顯示偵測到的版本，原因放在備註
            return RuleResult(rule, Status.NA, f"目前版本 {self.product_version}", reason)
        if rule.check is None:
            return RuleResult(rule, Status.MANUAL, "", rule.remark or "需人工確認")
        try:
            ok, actual = self.evaluate(rule.check)
        except CollectError as exc:
            return RuleResult(rule, Status.ERROR, "", str(exc))
        except (EvaluationError, KeyError, TypeError, ValueError) as exc:
            return RuleResult(rule, Status.ERROR, "", f"無法判定：{exc}")
        return RuleResult(rule, Status.PASS if ok else Status.FAIL, actual)

    def run(self, pack: RulePack) -> PackResult:
        return PackResult(pack, [self.run_rule(r) for r in pack.rules])


__all__ = ["Engine", "Sources", "MISSING"]

"""比對運算：把實際值與規則期望值比較。"""

from __future__ import annotations

import re
from typing import Any

MISSING = object()


class EvaluationError(Exception):
    """無法判定（型別不符、資料格式錯誤）。"""


def _num(value: Any) -> int | float:
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, (int, float)):
        return value
    if isinstance(value, str):
        s = value.strip()
        try:
            return int(s, 0) if s.lower().startswith("0x") else int(s)
        except ValueError:
            try:
                return float(s)
            except ValueError as exc:
                raise EvaluationError(f"不是數值：{value!r}") from exc
    raise EvaluationError(f"不是數值：{value!r}")


def _as_list(value: Any) -> list[str]:
    if value is MISSING or value is None:
        return []
    if isinstance(value, (list, tuple, set)):
        items = value
    else:
        items = str(value).split(",")
    return [str(v).strip() for v in items if str(v).strip() != ""]


def _norm_sid(item: str) -> str:
    return item.strip().lstrip("*").upper()


def _eq(actual: Any, expected: Any) -> bool:
    if isinstance(expected, (int, float)) and not isinstance(expected, bool):
        return _num(actual) == expected
    if isinstance(expected, list):
        return _as_list(actual) == [str(e) for e in expected]
    return str(actual).strip().lower() == str(expected).strip().lower()


def compare(op: str, actual: Any, expected: Any = None, missing: str = "fail") -> bool:
    """回傳 True 表示符合。實際值不存在時依 missing 決定（fail 或 pass）。"""
    if op == "exists":
        return actual is not MISSING
    if op == "not_exists":
        return actual is MISSING
    if actual is MISSING:
        return missing == "pass"
    if op == "eq":
        return _eq(actual, expected)
    if op == "ne":
        return not _eq(actual, expected)
    if op == "gte":
        return _num(actual) >= _num(expected)
    if op == "lte":
        return _num(actual) <= _num(expected)
    if op == "range":
        n = _num(actual)
        lo, hi = expected.get("min"), expected.get("max")
        return (lo is None or n >= _num(lo)) and (hi is None or n <= _num(hi))
    if op == "in":
        return any(_eq(actual, e) for e in expected)
    if op == "set_eq":
        return {_norm_sid(a) for a in _as_list(actual)} == {_norm_sid(e) for e in _as_list(expected)}
    if op == "set_subset":
        return {_norm_sid(a) for a in _as_list(actual)} <= {_norm_sid(e) for e in _as_list(expected)}
    if op == "contains_all":
        have = {a.lower() for a in _as_list(actual)}
        return all(str(e).lower() in have for e in expected)
    if op == "includes":
        want = _num(expected)
        return (int(_num(actual)) & int(want)) == int(want)
    if op == "regex":
        return re.fullmatch(str(expected), str(actual)) is not None
    raise EvaluationError(f"不支援的比對運算 {op}")


def display(value: Any) -> str:
    if value is MISSING:
        return "未設定"
    if isinstance(value, (list, tuple)):
        return ", ".join(str(v) for v in value) if value else "（空白）"
    if isinstance(value, bytes):
        return value.hex()
    return str(value)

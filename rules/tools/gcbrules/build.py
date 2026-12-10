"""把官方文件轉成規則包。

每一條規則的期望值以資安院 GPO 備份裡的實際設定為準；說明文件只提供
TWGCB-ID、名稱、說明與「GCB 設定值」文字（顯示用，以及判斷「以上／以下」）。
找不到對應設定的項目輸出為人工確認（check 為 null），不會猜測。
"""

from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field
from typing import Any

from gcbrules import secmap
from gcbrules.admx import Policy, PolicyIndex, norm
from gcbrules.docx_items import DocItem
from gcbrules.gpo import GpoBackup
from gcbrules.pol import REG_MULTI_SZ, PolEntry

MANUAL_MARKERS = ("資安院整理", "本中心整理")


@dataclass
class Outcome:
    check: dict | None
    basis: str  # gpo / derived / manual
    reason: str = ""
    applies: dict = field(default_factory=dict)


def threshold(expected: str, value: Any) -> tuple[str, Any]:
    """依 GCB 設定值文字決定比對方式；數值界線取自 GPO 實際設定。"""
    text = expected.replace(",", "").replace("，", ",")
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        if isinstance(value, str) and value.lstrip("-").isdigit():
            value = int(value)
        else:
            return "eq", value
    if "以下" in text and re.search(r"(須|需)?大於\s*0", text):
        return "range", {"min": 1, "max": value}
    if "以下" in text:
        return "lte", value
    if "以上" in text:
        return "gte", value
    return "eq", value


def _reg(hive: str, key: str, value: str, op: str, data: Any = None, missing: str | None = None) -> dict:
    c: dict[str, Any] = {"type": "registry", "hive": hive, "key": key, "value": value, "op": op}
    if op not in ("exists", "not_exists"):
        c["data"] = data
    if missing:
        c["missing"] = missing
    return c


def _combine(checks: list[dict]) -> dict:
    return checks[0] if len(checks) == 1 else {"type": "all", "checks": checks}


def _value_check(hive: str, key: str, value: str, rtype: int, data: Any, expected_text: str) -> dict:
    if rtype == REG_MULTI_SZ or isinstance(data, list):
        items = list(data or [])
        return _reg(hive, key, value, "set_eq", items, "pass" if not items else None)
    if isinstance(data, str) and not data.strip():
        return _reg(hive, key, value, "exists")
    op, d = threshold(expected_text, data)
    return _reg(hive, key, value, op, d)


# ---------------------------------------------------------------- 系統管理範本

def _policy_entries(policy: Policy, pol: list[PolEntry]) -> list[PolEntry]:
    found: list[PolEntry] = []
    for rv in policy.registry_values():
        k = rv.key.lower()
        for e in pol:
            if e.key.lower() != k:
                continue
            if rv.element_type == "list":
                if not e.value.lower().startswith("**delvals"):
                    found.append(e)
            elif e.target_value.lower() == rv.value.lower():
                found.append(e)
    uniq: dict[tuple[str, str], PolEntry] = {}
    for e in found:
        uniq[(e.key.lower(), e.value.lower())] = e
    return list(uniq.values())


def _derive(policy: Policy, expected: str, hive: str) -> Outcome:
    """GPO 沒有對應值時，只在能從範本確定登錄值的情況下推導（啟用／停用的主值）。"""
    text = expected.strip()
    if not policy.value_name:
        return Outcome(None, "manual", "GPO 未包含此設定，且範本無單一登錄值可推導")
    if text.startswith("停用"):
        v = policy.disabled_value
        if v == "__delete__":
            return Outcome(_reg(hive, policy.key, policy.value_name, "not_exists"), "derived")
        return Outcome(_reg(hive, policy.key, policy.value_name, "eq", 0 if v is None else v), "derived")
    if text.startswith("啟用") and not policy.elements:
        v = policy.enabled_value
        return Outcome(_reg(hive, policy.key, policy.value_name, "eq", 1 if v is None else v), "derived")
    return Outcome(None, "manual", "GPO 未包含此設定，無法確定期望值")


def _list_checks(policy: Policy, pol: list[PolEntry], hive: str) -> tuple[list[dict], set[str]]:
    """清單型元素（例如擴充功能封鎖清單）：整個機碼的值集合需與 GPO 相同。"""
    checks, handled = [], set()
    for rv in policy.registry_values():
        if rv.element_type != "list":
            continue
        k = rv.key.lower()
        under = [e for e in pol if e.key.lower() == k]
        if not under:
            continue
        values = list({e.value.lower(): e for e in under if not e.is_delete}.values())
        if all(e.value.isdigit() for e in values):
            data = [str(e.data) for e in values]
            c: dict[str, Any] = {"type": "registry_list", "hive": hive, "key": rv.key, "op": "set_eq", "data": data}
            if not data:
                c["missing"] = "pass"
            elif all(not d.strip() for d in data):
                # GPO 以空白當佔位值（例如「各機關自訂網域」），只要求有設定
                c = {"type": "registry_list", "hive": hive, "key": rv.key, "op": "exists"}
            checks.append(c)
            handled.add(k)
    return checks, handled


def _legacy(item: DocItem, gpo: GpoBackup, hive: str, scope: str) -> Outcome | None:
    targets = {norm(k): v for k, v in secmap.LEGACY_POLICIES.items()}.get(norm(item.title))
    if not targets:
        return None
    checks = []
    for h, key, value in targets:
        for e in gpo.pol(scope):
            if e.key.lower() == key.lower() and e.target_value.lower() == value.lower():
                checks.append(_reg(h, key, value, "not_exists") if e.is_delete
                              else _value_check(h, key, value, e.type, e.data, item.expected))
    return Outcome(_combine(checks), "gpo") if checks else None


def admin_template(item: DocItem, ix: PolicyIndex, gpo: GpoBackup) -> Outcome:
    parts = [p.strip() for p in item.path.split("\\") if p.strip()]
    scope = "User" if parts[0].startswith("使用者") else "Machine"
    hive = "HKCU" if scope == "User" else "HKLM"
    category = parts[2:-1]
    candidates = ix.lookup(scope, category, parts[-1]) or ix.lookup(scope, category, item.title)
    if not candidates:
        return _legacy(item, gpo, hive, scope) or Outcome(None, "manual", "找不到對應的系統管理範本")
    pol = gpo.pol(scope)
    best, entries, checks, handled = candidates[0], [], [], set()
    for cand in candidates:
        lc, lh = _list_checks(cand, pol, hive)
        es = [e for e in _policy_entries(cand, pol) if e.key.lower() not in lh]
        if es or lc:
            best, entries, checks, handled = cand, es, lc, lh
            break
    if not entries and not checks and gpo.fallback is not None:
        old = admin_template(item, ix, gpo.fallback)
        if old.basis == "gpo":
            return old
    if not entries and not checks:
        return _derive(best, item.expected, hive)
    for e in sorted(entries, key=lambda x: (x.key.lower(), x.target_value.lower())):
        if e.is_delete:
            checks.append(_reg(hive, e.key, e.target_value, "not_exists"))
        else:
            checks.append(_value_check(hive, e.key, e.value, e.type, e.data, item.expected))
    return Outcome(_combine(checks), "gpo")


# ---------------------------------------------------------------- 安全性設定

def _sa_check(name: str, gpo: GpoBackup, expected: str) -> Outcome:
    val = gpo.system_access.get(name.lower())
    if val is None:
        return Outcome(None, "manual", f"GPO 未設定 {name}")
    if name in secmap.RENAME_DEFAULTS:
        return Outcome({"type": "secedit", "section": "System Access", "key": name,
                        "op": "ne", "data": secmap.RENAME_DEFAULTS[name]}, "gpo")
    op, data = threshold(expected, val)
    check = {"type": "secedit", "section": "System Access", "key": name, "op": op, "data": data}
    if name == "LockoutDuration" and op == "gte":
        # -1 與 0 都表示鎖定到系統管理員解除，比任何分鐘數都嚴格
        check = {"type": "any", "checks": [check, {**check, "op": "eq", "data": -1},
                                           {**check, "op": "eq", "data": 0}]}
    return Outcome(check, "gpo")


def _secopt_registry(path: str, gpo: GpoBackup, expected: str) -> Outcome:
    entry = gpo.registry_values.get(path.lower())
    if entry is None:
        return Outcome(None, "manual", "GPO 未設定此安全性選項")
    rtype, data = entry
    full = path.split("\\", 1)[1]
    key, _, value = full.rpartition("\\")
    hive = "HKLM" if path.upper().startswith("MACHINE\\") else "HKCU"
    return Outcome(_value_check(hive, key, value, rtype, data, expected), "gpo")


def security_setting(item: DocItem, gpo: GpoBackup) -> Outcome:
    path = item.path
    title = item.title
    nt = norm(title)
    if "帳戶原則" in path:
        name = secmap.ACCOUNT_POLICY.get(title)
        return _sa_check(name, gpo, item.expected) if name else Outcome(None, "manual", "未知的帳戶原則")
    if "使用者權限指派" in path:
        right = secmap.USER_RIGHTS.get(title)
        if not right:
            return Outcome(None, "manual", "未知的使用者權限")
        members = gpo.privilege_rights.get(right.lower())
        if members is None:
            return Outcome(None, "manual", f"GPO 未設定 {right}")
        check = {"type": "secedit", "section": "Privilege Rights", "key": right, "op": "set_eq", "data": members}
        if not members:
            check["missing"] = "pass"
        return Outcome(check, "gpo")
    if "安全性選項" in path:
        for disp, name in secmap.SYSTEM_ACCESS_OPTIONS.items():
            if norm(disp) == nt:
                return _sa_check(name, gpo, item.expected)
        for disp, regpath in gpo.secopt_names.items():
            if norm(disp) == nt:
                return _secopt_registry(regpath, gpo, item.expected)
        for disp, regpath in secmap.SECURITY_OPTION_PATHS.items():
            if norm(disp) == nt:
                return _secopt_registry(regpath, gpo, item.expected)
        scored = sorted(((difflib.SequenceMatcher(None, norm(d), nt).ratio(), r) for d, r in gpo.secopt_names.items()),
                        key=lambda x: -x[0])
        if scored and scored[0][0] >= 0.85:
            return _secopt_registry(scored[0][1], gpo, item.expected)
        return Outcome(None, "manual", "找不到對應的安全性選項")
    if "稽核原則" in path:
        sub = {norm(k): v for k, v in secmap.AUDIT_SUBCATEGORIES.items()}.get(nt)
        guid = gpo.audit_names.get(sub or "")
        if not guid:
            return Outcome(None, "manual", "找不到對應的稽核子類別")
        return Outcome({"type": "auditpol", "guid": guid, "op": "includes", "data": gpo.audit[guid]}, "gpo")
    if "防火牆" in path:
        m = re.search(r"(網域|私人|公用)設定檔[:：](.+)$", title)
        if not m:
            return Outcome(None, "manual", "無法解析防火牆設定")
        profile = secmap.FIREWALL_PROFILES[m.group(1)]
        setting = secmap.FIREWALL_SETTINGS.get(m.group(2).strip())
        if not setting:
            return Outcome(None, "manual", "未知的防火牆設定")
        sub, value = setting
        key = secmap.FIREWALL_KEY + "\\" + profile + ("\\" + sub if sub else "")
        for e in gpo.machine_pol:
            if e.key.lower() == key.lower() and e.value.lower() == value.lower():
                return Outcome(_value_check("HKLM", key, value, e.type, e.data, item.expected), "gpo")
        return Outcome(None, "manual", "GPO 未設定此防火牆項目")
    return Outcome(None, "manual", "未支援的安全性設定類別")


# ---------------------------------------------------------------- 主流程

def applicability(item: DocItem) -> dict:
    text = item.note + " " + item.expected
    m = re.search(r"適用\s*(?:Chrome|Edge)?\s*(\d+)\s*(?:版)?(?:以前|及以前|之前)", text)
    if m:
        return {"max_major": int(m.group(1))}
    m = re.search(r"適用\s*(?:Chrome|Edge)?\s*(\d+)\s*(?:版)?(?:以後|及以後|以上)", text)
    if m:
        return {"min_major": int(m.group(1))}
    return {}


def convert(item: DocItem, ix: PolicyIndex, gpo: GpoBackup) -> Outcome:
    if any(m in item.path for m in MANUAL_MARKERS) or not item.path:
        out = Outcome(None, "manual", "資安院整理項目，需人工確認")
    elif "系統管理範本" in item.path or "系統設定範本" in item.path:
        out = admin_template(item, ix, gpo)
    elif "安全性設定" in item.path:
        out = security_setting(item, gpo)
    else:
        out = Outcome(None, "manual", "未支援的設定路徑")
    out.applies = applicability(item)
    return out


def to_rule(item: DocItem, out: Outcome) -> dict:
    rule: dict[str, Any] = {
        "id": item.id,
        "seq": item.seq,
        "category": item.category,
        "title": item.title,
        "expected": item.expected,
        "setting_path": item.path,
        "description": item.description,
        "check": out.check,
        "basis": out.basis,
    }
    if out.reason:
        rule["remark"] = out.reason
    if item.note:
        rule["note"] = item.note
    if out.applies:
        rule["applies"] = out.applies
    return rule

from gcbchecker.collectors import AuditSource, CollectError, DictRegistry, SeceditSource
from gcbchecker.engine import Engine, Sources
from gcbchecker.models import Status
from gcbchecker.rules import parse_pack

PACK = {
    "schema_version": 1,
    "pack_id": "TEST_v1",
    "baseline": {"code": "TWGCB-99-999", "name": "測試", "product": "chrome"},
    "rules": [
        {"id": "TWGCB-99-999-0001", "title": "同步", "expected": "啟用",
         "check": {"type": "registry", "hive": "HKLM", "key": r"Software\Policies\Google\Chrome",
                   "value": "SyncDisabled", "op": "eq", "data": 1}},
        {"id": "TWGCB-99-999-0002", "title": "密碼長度", "expected": "8個字元以上",
         "check": {"type": "secedit", "section": "System Access", "key": "MinimumPasswordLength",
                   "op": "gte", "data": 8}},
        {"id": "TWGCB-99-999-0003", "title": "登入稽核", "expected": "成功與失敗",
         "check": {"type": "auditpol", "guid": "{0cce9215-69ae-11d9-bed3-505054503030}", "op": "includes", "data": 3}},
        {"id": "TWGCB-99-999-0004", "title": "舊版項目", "expected": "停用", "applies": {"max_major": 88},
         "check": {"type": "registry", "hive": "HKLM", "key": r"Software\Policies\Google\Chrome",
                   "value": "Old", "op": "eq", "data": 0}},
        {"id": "TWGCB-99-999-0005", "title": "人工", "expected": "依機關規定", "check": None},
        {"id": "TWGCB-99-999-0006", "title": "封鎖清單", "expected": "*",
         "check": {"type": "registry_list", "hive": "HKLM",
                   "key": r"Software\Policies\Google\Chrome\ExtensionInstallBlocklist", "op": "set_eq", "data": ["*"]}},
    ],
}


def _sources(secedit=None, audit=None):
    reg = DictRegistry({
        ("HKLM", r"Software\Policies\Google\Chrome", "SyncDisabled"): 1,
        ("HKLM", r"Software\Policies\Google\Chrome\ExtensionInstallBlocklist", "1"): "*",
    })
    return Sources(
        registry=reg,
        secedit=secedit or (lambda: SeceditSource({"system access": {"minimumpasswordlength": 6}})),
        auditpol=audit or (lambda: AuditSource({"{0cce9215-69ae-11d9-bed3-505054503030}": 3})),
    )


def test_statuses():
    pack = parse_pack(PACK)
    res = Engine(_sources(), product_version="145.0.7632.160").run(pack)
    by = {r.rule.id[-4:]: r for r in res.results}
    assert by["0001"].status == Status.PASS
    assert by["0002"].status == Status.FAIL and by["0002"].actual == "6"
    assert by["0003"].status == Status.PASS
    assert by["0004"].status == Status.NA
    assert by["0004"].actual == "目前版本 145.0.7632.160" and by["0004"].detail == "僅適用 88 版以前"
    assert by["0005"].status == Status.MANUAL
    assert by["0006"].status == Status.PASS
    assert res.summary == {"total": 6, "pass": 3, "fail": 1, "error": 0, "manual": 1, "na": 1}


def test_unknown_version_marks_versioned_rule_error():
    res = Engine(_sources()).run(parse_pack(PACK))
    assert res.results[3].status == Status.ERROR
    assert "版本" in res.results[3].detail


def test_collect_error_marks_error_once():
    calls = []

    def broken():
        calls.append(1)
        raise CollectError("secedit 執行失敗")

    res = Engine(_sources(secedit=broken)).run(parse_pack(PACK))
    assert res.results[1].status == Status.ERROR
    assert "secedit" in res.results[1].detail
    assert len(calls) == 1

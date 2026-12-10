"""檢查隨附的官方規則包：格式正確、數量與說明文件一致、合成的合規電腦全部符合。"""

import pytest

from pathlib import Path

from compliant import build
from gcbchecker.collectors import DictRegistry, SeceditSource, AuditSource
from gcbchecker.engine import Engine, Sources
from gcbchecker.models import Status
from gcbchecker.rules import load_packs

PACKS = Path(__file__).resolve().parents[2] / "rules" / "packs"
EXPECTED = {"TWGCB-01-010": 431, "TWGCB-01-005": 381, "TWGCB-02-003": 33, "TWGCB-02-006": 75}


@pytest.fixture(scope="module")
def packs():
    return load_packs(PACKS)


def test_pack_counts(packs):
    assert {p.baseline.code: len(p.rules) for p in packs} == EXPECTED


def test_ids_match_baseline(packs):
    for p in packs:
        assert all(r.id.startswith(p.baseline.code + "-") for r in p.rules)


def test_every_rule_is_checkable(packs):
    for p in packs:
        missing = [r.id for r in p.rules if r.check is None and not r.applies]
        assert not missing, missing


def test_compliant_machine_passes_everything(packs):
    for p in packs:
        reg, sec, audit = build([p])
        # 版本 1 早於所有「僅適用 N 版以前」的界線，所以每條規則都會實際檢測
        res = Engine(Sources(registry=reg, secedit=lambda: sec, auditpol=lambda: audit), product_version="1").run(p)
        bad = [(r.rule.id, r.status.value, r.detail) for r in res.results if r.status != Status.PASS]
        assert not bad, bad[:5]


def test_empty_machine_has_no_errors(packs):
    sections = {"system access": {}, "privilege rights": {}}
    empty = Sources(registry=DictRegistry(), secedit=lambda: SeceditSource(sections), auditpol=lambda: AuditSource({}))
    for p in packs:
        res = Engine(empty, product_version="1").run(p)
        assert res.summary["error"] == 0
        assert res.summary["fail"] > len(p.rules) * 0.5


def test_missing_privilege_section_is_error(packs):
    win11 = next(p for p in packs if p.baseline.code == "TWGCB-01-010")
    src = Sources(registry=DictRegistry(), secedit=lambda: SeceditSource({"system access": {}}),
                  auditpol=lambda: AuditSource({}))
    res = Engine(src).run(win11)
    rights = [r for r in res.results if r.rule.check and r.rule.check.get("section") == "Privilege Rights"]
    assert rights and all(r.status == Status.ERROR for r in rights)

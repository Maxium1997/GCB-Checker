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
        res = Engine(Sources(registry=reg, secedit=lambda: sec, auditpol=lambda: audit)).run(p)
        bad = [(r.rule.id, r.status.value, r.detail) for r in res.results if r.status != Status.PASS]
        assert not bad, bad[:5]


def test_empty_machine_has_no_errors(packs):
    empty = Sources(registry=DictRegistry(), secedit=lambda: SeceditSource({}), auditpol=lambda: AuditSource({}))
    for p in packs:
        res = Engine(empty).run(p)
        assert res.summary["error"] == 0
        assert res.summary["fail"] > len(p.rules) * 0.5

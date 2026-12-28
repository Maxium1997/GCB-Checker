import io

from gcbchecker.cli import setup_console


def test_redirected_output_handles_chinese_symbols():
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    setup_console([stream])
    stream.write("全部 431｜符合 400")
    stream.flush()
    assert raw.getvalue().decode("utf-8") == "全部 431｜符合 400"


from pathlib import Path

import pytest

from gcbchecker.cli import choose_interactively, report_dir, select_packs
from gcbchecker.rules import load_packs
from gcbchecker.system import HostInfo

PACKS_DIR = Path(__file__).resolve().parents[2] / "rules" / "packs"


@pytest.fixture(scope="module")
def packs():
    return load_packs(PACKS_DIR)


def host(products, itype="Client", os_name="Windows 11 專業版"):
    return HostInfo("PC", "g", os_name, 26100, itype, products)


def codes(ps):
    return [p.baseline.code for p in ps]


def test_auto_selects_only_applicable(packs):
    run, skipped = select_packs(packs, host(["windows11", "chrome"]), [])
    assert codes(run) == ["TWGCB-01-010", "TWGCB-02-003"]
    assert skipped == []


def test_requested_chrome_without_chrome_is_skipped_with_reason(packs):
    run, skipped = select_packs(packs, host(["windows11", "edge"]), ["TWGCB-02-003"])
    assert run == []
    assert "未安裝 Google Chrome" in skipped[0][1]


def test_os_pack_on_server_explains(packs):
    run, skipped = select_packs(packs, host(["edge"], "Server", "Windows Server 2022"), ["TWGCB-01-010", "TWGCB-02-006"])
    assert codes(run) == ["TWGCB-02-006"]
    assert "Windows Server 2022" in skipped[0][1] and "用戶端" in skipped[0][1]


def test_force_runs_requested(packs):
    run, _ = select_packs(packs, host([], "Server"), ["TWGCB-01-010"], force=True)
    assert codes(run) == ["TWGCB-01-010"]


def test_unknown_pack_reported(packs):
    _, skipped = select_packs(packs, host(["windows11"]), ["TWGCB-09-999"])
    assert "找不到規則檔 TWGCB-09-999" in skipped[0][1]


def test_menu(packs):
    two = [p for p in packs if p.baseline.code in ("TWGCB-01-010", "TWGCB-02-003")]
    assert choose_interactively(two, ask=lambda _: "") == two
    assert codes(choose_interactively(two, ask=lambda _: "2")) == ["TWGCB-02-003"]
    answers = iter(["9", "1，2"])
    assert codes(choose_interactively(two, ask=lambda _: next(answers))) == ["TWGCB-01-010", "TWGCB-02-003"]


def test_reports_are_grouped_by_category(packs, tmp_path):
    got = {p.baseline.code: report_dir(p.baseline.product, None, tmp_path).name for p in packs}
    assert got == {"TWGCB-01-005": "reports_OS", "TWGCB-01-010": "reports_OS",
                   "TWGCB-02-003": "reports_Chrome", "TWGCB-02-006": "reports_Edge"}
    # 指定 --out 時照使用者給的資料夾，不再分類
    assert report_dir("edge", tmp_path / "gcb", tmp_path) == tmp_path / "gcb"

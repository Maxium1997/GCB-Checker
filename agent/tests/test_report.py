import csv
from datetime import datetime

from gcbchecker.engine import Engine, Sources
from gcbchecker.report import CSV_HEADER, write_reports
from gcbchecker.rules import parse_pack
from gcbchecker.system import HostInfo, detect_products
from gcbchecker.collectors import DictRegistry

from test_engine import PACK, _sources

HOST = HostInfo(hostname="PC-01", machine_guid="g", os_name="Windows 11 專業版 24H2", os_build=26100,
                installation_type="Client", products=["windows11", "chrome"], chrome_version="145.0.1")


def test_reports_written(tmp_path):
    res = Engine(_sources(), product_version="145").run(parse_pack(PACK))
    paths = write_reports(res, HOST, datetime(2026, 12, 10, 9, 30), tmp_path)
    assert paths["csv"].name == "Report_TWGCB-99-999 測試_PC-01.csv"
    assert paths["html"].name == "Report_TWGCB-99-999 測試_PC-01.html"
    with paths["csv"].open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows[0] == CSV_HEADER
    assert len(rows) == 7
    html = paths["html"].read_text(encoding="utf-8")
    for label in ("全部檢查規則數量", "符合數量", "不符合數量", "異常數量"):
        assert label in html
    assert "PC-01" in html


def test_detect_products():
    cv = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    reg = DictRegistry({
        ("HKLM", cv, "CurrentBuildNumber"): "26100",
        ("HKLM", cv, "InstallationType"): "Client",
        ("HKLM", r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe", ""): "C:\\msedge.exe",
    })
    products, _ = detect_products(reg)
    assert products == ["windows11", "edge"]
    reg2 = DictRegistry({("HKLM", cv, "CurrentBuildNumber"): "19045", ("HKLM", cv, "InstallationType"): "Client"})
    assert detect_products(reg2)[0] == ["windows10"]
    reg3 = DictRegistry({("HKLM", cv, "CurrentBuildNumber"): "20348", ("HKLM", cv, "InstallationType"): "Server"})
    assert detect_products(reg3)[0] == []


def test_report_shows_na_and_user(tmp_path):
    from dataclasses import replace
    res = Engine(_sources(), product_version="145").run(parse_pack(PACK))
    host = replace(HOST, user="CORP\\alice")
    html = write_reports(res, host, datetime(2026, 12, 10, 9, 30), tmp_path)["html"].read_text(encoding="utf-8")
    assert "CORP\\alice" in html
    if res.summary["na"]:
        assert "不適用數量" in html

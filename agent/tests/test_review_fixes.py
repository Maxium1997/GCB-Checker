"""外部審查指出的問題：中文欄名、回報失敗、版本判斷、檔名與 CSV 安全。"""

import io
import urllib.request

import pytest

from gcbchecker import upload as upload_mod
from gcbchecker.collectors import AuditSource, CollectError, DictRegistry
from gcbchecker.report import csv_cell, safe_name
from gcbchecker.system import browser_version, detect_products

ZH_AUDIT = """電腦名稱,原則目標,子類別,子類別 GUID,包含設定,排除設定,設定值
PC,系統,登入,{0cce9215-69ae-11d9-bed3-505054503030},成功與失敗,,3
"""


def test_audit_csv_localized_header_reads_by_position():
    assert AuditSource.from_text(ZH_AUDIT).get("0cce9215-69ae-11d9-bed3-505054503030") == 3


def test_audit_csv_unreadable_is_error():
    with pytest.raises(CollectError):
        AuditSource.from_text("a,b\nx,y\n")


def test_upload_rejects_http():
    res = upload_mod.upload({}, "http://example.test", "k")
    assert not res.ok and "https" in res.message


def test_upload_non_json_response_is_failure(monkeypatch):
    class Resp(io.BytesIO):
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    monkeypatch.setattr(urllib.request, "urlopen", lambda *a, **k: Resp(b"<html>proxy</html>"))
    res = upload_mod.upload({}, "https://example.test", "k")
    assert not res.ok


def test_safe_name():
    assert safe_name("PC.") == "PC"
    assert safe_name("a\x01b") == "a-b"
    assert safe_name("CON") == "_CON"
    assert safe_name("Report_TWGCB-01-010 Microsoft Windows 11_PC-01") == "Report_TWGCB-01-010 Microsoft Windows 11_PC-01"


def test_csv_cell_guards_formulas_but_keeps_numbers():
    assert csv_cell("=1+1") == "'=1+1"
    assert csv_cell("@SUM(A1)") == "'@SUM(A1)"
    assert csv_cell("-1") == "-1"
    assert csv_cell("一般文字") == "一般文字"
    assert csv_cell(5) == 5


def test_browser_version_from_install_folder(tmp_path):
    for v in ("144.0.7559.97", "145.0.7632.46"):
        (tmp_path / v).mkdir()
    exe = tmp_path / "chrome.exe"
    exe.write_text("")
    assert browser_version(DictRegistry(), "chrome", str(exe)) == "145.0.7632.46"


def test_browser_version_falls_back_to_hklm_beacon(tmp_path):
    reg = DictRegistry({("HKLM", r"Software\Google\Chrome\BLBeacon", "version"): "145.0.1"})
    assert browser_version(reg, "chrome", str(tmp_path / "chrome.exe")) == "145.0.1"


def test_windows_release_detected():
    cv = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
    reg = DictRegistry({("HKLM", cv, "CurrentBuildNumber"): "19045", ("HKLM", cv, "InstallationType"): "Client",
                        ("HKLM", cv, "ReleaseId"): "2009"})
    products, info = detect_products(reg)
    assert products == ["windows10"] and info["release"] == "2009"

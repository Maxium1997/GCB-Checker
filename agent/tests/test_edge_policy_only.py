"""未偵測到新版 Edge、但已派送 Edge 原則的電腦。"""

from datetime import datetime
from pathlib import Path

from gcbchecker import system
from gcbchecker.cli import select_packs
from gcbchecker.collectors import DictRegistry
from gcbchecker.engine import Engine, Sources
from gcbchecker.report import install_note, write_reports
from gcbchecker.rules import load_packs

PACKS = load_packs(Path(__file__).resolve().parents[2] / "rules" / "packs")
CV = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion"
APP = r"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths"
POLICY = r"SOFTWARE\Policies\Microsoft\Edge"

WIN10_1709 = {
    ("HKLM", CV, "CurrentBuildNumber"): "16299",
    ("HKLM", CV, "InstallationType"): "Client",
    ("HKLM", CV, "ProductName"): "Windows 10 Pro",
}
EDGE_POLICIES = {
    ("HKLM", POLICY, "AllowCrossOriginAuthPrompt"): 0,
    ("HKLM", POLICY, "BackgroundModeEnabled"): 0,
    ("HKLM", POLICY, "DefaultCookiesSetting"): 4,
    ("HKLM", POLICY, "ConfigureDoNotTrack"): 1,
    ("HKLM", POLICY, "InternetExplorerIntegrationReloadInIEModeAllowed"): 1,
}


def _host(monkeypatch, data, exe=None):
    monkeypatch.setattr(system, "find_installed_exe", lambda product: exe if product == "edge" else None)
    return system.host_info(DictRegistry(data))


def test_policy_without_edge_is_checked_and_noted(monkeypatch, tmp_path):
    data = {**WIN10_1709, **EDGE_POLICIES}
    host = _host(monkeypatch, data)
    assert "edge" not in host.products and host.policy_only == ["edge"]

    run, skipped = select_packs(PACKS, host, ["TWGCB-02-006"])
    assert [p.baseline.code for p in run] == ["TWGCB-02-006"] and skipped == []
    # 未指定範圍（全部版）時也會列入
    assert "TWGCB-02-006" in [p.baseline.code for p in select_packs(PACKS, host, [])[0]]

    result = Engine(Sources(registry=DictRegistry(data))).run(run[0])
    status = {r.rule.check["value"]: r.status.value for r in result.results if r.rule.check and "value" in r.rule.check}
    for name in ("AllowCrossOriginAuthPrompt", "BackgroundModeEnabled", "DefaultCookiesSetting", "ConfigureDoNotTrack"):
        assert status[name] == "pass"
    assert status["InternetExplorerIntegrationReloadInIEModeAllowed"] == "fail"
    assert result.summary["total"] == 75 and result.summary["error"] == 0

    html = write_reports(result, host, datetime(2026, 12, 28, 16, 0), tmp_path)["html"].read_text(encoding="utf-8")
    assert "未偵測到 Microsoft Edge" in html and "僅檢查原則設定" in html


def test_no_edge_and_no_policy_is_still_skipped(monkeypatch):
    host = _host(monkeypatch, WIN10_1709)
    run, skipped = select_packs(PACKS, host, ["TWGCB-02-006"])
    assert run == [] and "未安裝 Microsoft Edge" in skipped[0][1]


def test_edge_found_by_install_path_when_app_paths_missing(monkeypatch, tmp_path):
    exe = tmp_path / "msedge.exe"
    exe.touch()
    (tmp_path / "143.0.1.2").mkdir()
    host = _host(monkeypatch, {**WIN10_1709, **EDGE_POLICIES}, str(exe))
    assert "edge" in host.products and host.policy_only == []
    assert host.edge_version == "143.0.1.2"
    assert install_note("edge", host) == ""


def test_app_paths_edge_has_no_note(monkeypatch):
    host = _host(monkeypatch, {**WIN10_1709, ("HKLM", APP + r"\msedge.exe", ""): r"C:\msedge.exe"})
    assert "edge" in host.products and install_note("edge", host) == ""


def test_find_installed_exe_uses_default_folders(monkeypatch, tmp_path):
    for var in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA"):
        monkeypatch.delenv(var, raising=False)
    assert system.find_installed_exe("edge") is None
    monkeypatch.setenv("ProgramFiles", str(tmp_path))
    assert system.find_installed_exe("edge") is None
    exe = tmp_path / "Microsoft" / "Edge" / "Application" / "msedge.exe"
    exe.parent.mkdir(parents=True)
    exe.touch()
    assert system.find_installed_exe("edge") == str(exe)
    assert system.find_installed_exe("chrome") is None

"""命令列進入點：偵測本機、執行適用的規則包、產出報告並（可連網時）回報。"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from gcbchecker import __version__
from gcbchecker.config import app_dir, bundled_dir, load_config
from gcbchecker.engine import Engine, Sources
from gcbchecker.report import to_payload, write_reports
from gcbchecker.rules import RulePackError, load_packs
from gcbchecker.system import host_info, is_admin, is_windows
from gcbchecker.upload import upload


def find_rules_dir(explicit: Path | None) -> Path:
    """優先使用 EXE 旁的 rules 資料夾（可單獨更新規則），否則用內建規則。"""
    if explicit:
        return explicit
    beside = app_dir() / "rules"
    if beside.is_dir() and any(beside.glob("*.json")):
        return beside
    return bundled_dir() / "rules" / "packs"


def product_version(host, product: str) -> str:
    return {"chrome": host.chrome_version, "edge": host.edge_version}.get(product, "")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="GCBChecker", description="TWGCB 政府組態基準檢測")
    ap.add_argument("--rules", type=Path, help="規則包資料夾（預設為程式旁的 rules 資料夾）")
    ap.add_argument("--out", type=Path, help="報告輸出資料夾（預設為程式旁的 reports 資料夾）")
    ap.add_argument("--pack", action="append", help="只執行指定的 TWGCB 編號，可重複指定")
    ap.add_argument("--offline", action="store_true", help="不回報伺服器，只產生離線報告")
    ap.add_argument("--server", help="回報伺服器網址")
    ap.add_argument("--key", help="單位回報金鑰")
    ap.add_argument("--no-pause", action="store_true", help="結束時不等待按鍵")
    ap.add_argument("--version", action="version", version=f"GCBChecker {__version__}")
    return ap


def _pause(args) -> None:
    if not args.no_pause and getattr(sys, "frozen", False) and sys.stdin and sys.stdin.isatty():
        try:
            input("\n按 Enter 鍵結束…")
        except EOFError:
            pass


def run(args) -> int:
    if not is_windows():
        print("此程式只能在 Windows 上執行。")
        return 2

    from gcbchecker.collectors.windows import WindowsRegistry, export_auditpol, export_secedit

    if not is_admin():
        print("注意：未以系統管理員身分執行，帳戶原則、使用者權限與稽核原則會記為「異常」。")

    cfg = load_config()
    server = args.server or cfg.server
    unit_key = args.key or cfg.unit_key
    online = not args.offline and cfg.upload and bool(unit_key)

    registry = WindowsRegistry()
    host = host_info(registry)
    print(f"GCBChecker {__version__}｜{host.hostname}｜{host.os_name}")

    rules_dir = find_rules_dir(args.rules)
    try:
        packs = load_packs(rules_dir)
    except RulePackError as exc:
        print(f"規則檔有誤：{exc}")
        return 3
    if args.pack:
        packs = [p for p in packs if p.baseline.code in args.pack]
    else:
        packs = [p for p in packs if p.baseline.product in host.products]
    if not packs:
        print(f"在 {rules_dir} 找不到適用此電腦的規則檔。")
        return 3

    out_dir = args.out or app_dir() / "reports"
    sources = Sources(registry=registry, secedit=export_secedit, auditpol=export_auditpol)
    scanned_at = datetime.now()
    exit_code = 0
    for pack in packs:
        b = pack.baseline
        engine = Engine(sources, product_version=product_version(host, b.product))
        result = engine.run(pack)
        s = result.summary
        paths = write_reports(result, host, scanned_at, out_dir)
        print(f"\n{b.code} {b.name}")
        print(f"  全部 {s['total']}｜符合 {s['pass']}｜不符合 {s['fail']}｜異常 {s['error']}"
              + (f"｜人工確認 {s['manual']}" if s["manual"] else "")
              + (f"｜不適用 {s['na']}" if s["na"] else ""))
        print(f"  報告：{paths['html']}")
        if online:
            res = upload(to_payload(result, host, scanned_at), server, unit_key)
            print(f"  回報：{res.message}")
            if not res.ok:
                exit_code = 4
    if not online:
        print("\n未回報伺服器（離線模式）。可將 reports 資料夾內的 .json 檔交給管理者匯入。")
    return exit_code


def setup_console(streams=None) -> None:
    """輸出被導向檔案或管線時，Windows 預設編碼（cp1252、cp950）無法輸出全部中文符號。"""
    for stream in streams or (sys.stdout, sys.stderr):
        if stream is None or not hasattr(stream, "reconfigure"):
            continue
        if stream.isatty():
            stream.reconfigure(errors="replace")
        else:
            stream.reconfigure(encoding="utf-8", errors="replace")


def main(argv: list[str] | None = None) -> int:
    setup_console()
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    finally:
        _pause(args)


if __name__ == "__main__":
    raise SystemExit(main())

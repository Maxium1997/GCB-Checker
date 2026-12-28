"""命令列進入點：偵測本機、執行適用的規則包、產出報告。完全單機執行，不連網。"""

from __future__ import annotations

import argparse
import sys
from datetime import datetime
from pathlib import Path

from gcbchecker import __version__
from gcbchecker.config import app_dir, bundled_dir, load_config
from gcbchecker.engine import Engine, Sources
from gcbchecker.report import install_note, write_reports
from gcbchecker.rules import RulePackError, load_packs
from gcbchecker.system import host_info, is_admin, is_windows


def find_rules_dir(explicit: Path | None) -> Path:
    """優先使用 EXE 旁的 rules 資料夾（可單獨更新規則），否則用內建規則。"""
    if explicit:
        return explicit
    beside = app_dir() / "rules"
    if beside.is_dir() and any(beside.glob("*.json")):
        return beside
    return bundled_dir() / "rules" / "packs"


PRODUCT_LABEL = {
    "windows11": "Windows 11",
    "windows10": "Windows 10",
    "chrome": "Google Chrome",
    "edge": "Microsoft Edge",
}
SUPPORTED = "Windows 10／11 用戶端版本、Google Chrome、Microsoft Edge"


def skip_reason(pack, host) -> str:
    """此電腦不適用該規則包的原因；適用時回傳空字串。"""
    product = pack.baseline.product
    if product in host.products or product in host.policy_only:
        return ""
    if product in ("windows11", "windows10"):
        if (host.installation_type or "").lower() not in ("", "client"):
            return f"此電腦為 {host.os_name}（{host.installation_type}），本基準只適用 {PRODUCT_LABEL[product]} 用戶端"
        return f"此電腦為 {host.os_name}，不是 {PRODUCT_LABEL[product]}"
    return f"此電腦未安裝 {PRODUCT_LABEL.get(product, product)}"


def select_packs(packs, host, requested: list[str], force: bool = False):
    """依指定範圍與本機環境挑出要執行的規則包，回傳（執行清單, [(規則包, 略過原因)]）。"""
    if requested:
        unknown = [c for c in requested if c not in {p.baseline.code for p in packs}]
        packs = [p for p in packs if p.baseline.code in requested]
        skipped = [(None, f"找不到規則檔 {c}") for c in unknown]
    else:
        skipped = []
    run_list = []
    for p in packs:
        reason = "" if force else skip_reason(p, host)
        if reason:
            if requested:
                skipped.append((p, reason))
        else:
            run_list.append(p)
    return run_list, skipped


def choose_interactively(packs, ask=input) -> list:
    """雙擊執行時讓使用者選擇檢查項目；直接按 Enter 檢查全部。"""
    if len(packs) <= 1:
        return packs
    print("\n請選擇要檢查的項目：")
    print("  0. 全部（直接按 Enter）")
    for i, p in enumerate(packs, 1):
        print(f"  {i}. {p.baseline.code} {p.baseline.name}")
    while True:
        try:
            answer = ask("輸入編號，可用逗號分隔多項：").strip()
        except EOFError:
            return packs
        if answer in ("", "0"):
            return packs
        picks = [a.strip() for a in answer.replace("，", ",").split(",") if a.strip()]
        if all(a.isdigit() and 1 <= int(a) <= len(packs) for a in picks):
            return [packs[int(a) - 1] for a in dict.fromkeys(picks)]
        print("編號不正確，請重新輸入。")


REPORT_DIR = {"windows11": "reports_OS", "windows10": "reports_OS", "chrome": "reports_Chrome", "edge": "reports_Edge"}


def report_dir(product: str, out: Path | None, base: Path) -> Path:
    """報告資料夾：未指定 --out 時依類別分開存放。"""
    return out or base / REPORT_DIR.get(product, "reports")


def product_version(host, product: str) -> str:
    return {"chrome": host.chrome_version, "edge": host.edge_version,
            "windows10": host.os_release, "windows11": host.os_release}.get(product, "")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="GCBChecker", description="TWGCB 政府組態基準檢測")
    ap.add_argument("--rules", type=Path, help="規則包資料夾（預設為程式旁的 rules 資料夾）")
    ap.add_argument("--out", type=Path, help="報告輸出資料夾；指定時不分類（預設依類別存到程式旁的 reports_OS、reports_Chrome、reports_Edge）")
    ap.add_argument("--pack", action="append", help="只執行指定的 TWGCB 編號，可重複指定")
    ap.add_argument("--offline", action="store_true", help=argparse.SUPPRESS)  # 舊版參數，保留相容；本程式一律離線
    ap.add_argument("--all", action="store_true", help="不詢問，直接檢查所有適用項目")
    ap.add_argument("--force", action="store_true", help="與 --pack 併用：不判斷環境，強制執行指定規則包")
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

    registry = WindowsRegistry()
    host = host_info(registry)
    print(f"GCBChecker {__version__}｜{host.hostname}")
    detected = [PRODUCT_LABEL[p] for p in host.products if p in PRODUCT_LABEL and p not in ("windows11", "windows10")]
    print(f"作業系統：{host.os_name}（組建 {host.os_build}）")
    print(f"瀏覽器：{'、'.join(detected) if detected else '未偵測到 Chrome 或 Edge'}")

    rules_dir = find_rules_dir(args.rules)
    try:
        packs = load_packs(rules_dir)
    except RulePackError as exc:
        print(f"規則檔有誤：{exc}")
        return 3
    requested = args.pack or cfg.packs
    packs, skipped = select_packs(packs, host, requested, force=args.force and bool(args.pack))
    for pack, reason in skipped:
        label = f"{pack.baseline.code} {pack.baseline.name}：" if pack else ""
        print(f"略過 {label}{reason}")
    if not packs:
        print(f"\n此電腦沒有可檢查的項目。本程式支援：{SUPPORTED}。")
        return 3
    if not requested and not args.all and not args.no_pause and sys.stdin and sys.stdin.isatty():
        packs = choose_interactively(packs)

    out_dirs: list[Path] = []
    sources = Sources(registry=registry, secedit=export_secedit, auditpol=export_auditpol)
    scanned_at = datetime.now()
    for pack in packs:
        b = pack.baseline
        engine = Engine(sources, product_version=product_version(host, b.product))
        result = engine.run(pack)
        s = result.summary
        out_dir = report_dir(b.product, args.out, app_dir())
        paths = write_reports(result, host, scanned_at, out_dir)
        if out_dir not in out_dirs:
            out_dirs.append(out_dir)
        print(f"\n{b.code} {b.name}")
        note = install_note(b.product, host)
        if note:
            print(f"  注意：{note}")
        print(f"  全部 {s['total']}｜符合 {s['pass']}｜不符合 {s['fail']}｜異常 {s['error']}"
              + (f"｜人工確認 {s['manual']}" if s["manual"] else "")
              + (f"｜不適用 {s['na']}" if s["na"] else ""))
        print(f"  報告：{paths['html']}")
    print("\n報告已存在：")
    for d in out_dirs:
        print(f"  {d}")
    return 0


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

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
from gcbchecker.upload import check_server, upload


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
    if product in host.products:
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


def product_version(host, product: str) -> str:
    return {"chrome": host.chrome_version, "edge": host.edge_version,
            "windows10": host.os_release, "windows11": host.os_release}.get(product, "")


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="GCBChecker", description="TWGCB 政府組態基準檢測")
    ap.add_argument("--rules", type=Path, help="規則包資料夾（預設為程式旁的 rules 資料夾）")
    ap.add_argument("--out", type=Path, help="報告輸出資料夾（預設為程式旁的 reports 資料夾）")
    ap.add_argument("--pack", action="append", help="只執行指定的 TWGCB 編號，可重複指定")
    ap.add_argument("--offline", action="store_true", help="不回報伺服器，只產生離線報告")
    ap.add_argument("--server", help="回報伺服器網址")
    ap.add_argument("--key", help="單位回報金鑰（測試用；一般請用下載時附的 config.json）")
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
    server = args.server or cfg.server
    unit_key = args.key or cfg.unit_key
    online = not args.offline and cfg.upload and bool(unit_key)
    if online and check_server(server):
        print(f"{check_server(server)}，改為離線模式。")
        online = False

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

    out_dir = args.out or app_dir() / "reports"
    sources = Sources(registry=registry, secedit=export_secedit, auditpol=export_auditpol)
    scanned_at = datetime.now()
    exit_code = 0
    pending = []
    # 先產生全部報告再回報，回報失敗不會影響其他規則包的報告。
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
        pending.append(result)
    if online:
        print()
        for result in pending:
            b = result.pack.baseline
            try:
                res = upload(to_payload(result, host, scanned_at), server, unit_key)
                ok, message = res.ok, res.message
            except Exception as exc:  # 任何意外都不能中斷後續回報
                ok, message = False, f"回報失敗：{exc}"
            print(f"回報 {b.code}：{message}")
            if not ok:
                exit_code = 4
        if exit_code:
            print("部分結果未回報，可將 reports 資料夾內的 .json 檔交給管理者匯入。")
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

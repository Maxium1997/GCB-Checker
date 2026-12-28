"""產出離線報告：CSV、HTML 與上傳用 JSON。"""

from __future__ import annotations

import csv
import json
import re
from datetime import datetime
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from gcbchecker import __version__
from gcbchecker.models import PackResult, Status
from gcbchecker.system import HostInfo

CSV_HEADER = ["項次", "TWGCB-ID", "類別", "原則設定名稱", "GCB設定值", "目前設定值", "檢測結果", "備註"]

# 以檔案路徑載入範本，打包成 EXE 後同樣可用
_env = Environment(loader=FileSystemLoader(Path(__file__).resolve().parent / "templates"),
                   autoescape=select_autoescape(["html"]))


_RESERVED = {"CON", "PRN", "AUX", "NUL", *(f"COM{i}" for i in range(1, 10)), *(f"LPT{i}" for i in range(1, 10))}


def safe_name(text: str) -> str:
    """Windows 檔名不可含的字元、控制字元與結尾的點或空白都換掉；保留名稱前加底線。"""
    name = re.sub(r'[\\/:*?"<>|\x00-\x1f]+', "-", text).strip().rstrip(". ")
    if name.split(".")[0].upper() in _RESERVED:
        name = "_" + name
    return name or "_"


def csv_cell(value):
    """避免 Excel 把以 = + - @ 開頭的文字當成公式；純數字（例如 -1）照原樣保留。"""
    if not isinstance(value, str) or not value or value[0] not in "=+-@\t\r":
        return value
    if re.fullmatch(r"[-+]?\d+(\.\d+)?", value):
        return value
    return "'" + value


def report_stem(result: PackResult, host: HostInfo) -> str:
    b = result.pack.baseline
    return safe_name(f"Report_{b.code} {b.name}_{safe_name(host.hostname)}")


def write_csv(result: PackResult, path: Path) -> None:
    # utf-8-sig 讓 Excel 直接以 UTF-8 開啟中文。
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        for r in result.results:
            w.writerow([csv_cell(c) for c in (r.rule.seq, r.rule.id, r.rule.category, r.rule.title,
                                              r.rule.expected, r.actual, r.status.label, r.detail)])


def install_note(product: str, host: HostInfo) -> str:
    """未偵測到新版 Edge 仍執行檢查時，說明結果的意義；其他情況回傳空字串。"""
    if product == "edge" and "edge" not in host.products:
        return "未偵測到 Microsoft Edge（Chromium 版），僅檢查原則設定。"
    return ""


def write_html(result: PackResult, host: HostInfo, scanned_at: datetime, path: Path) -> None:
    html = _env.get_template("report.html").render(
        baseline=result.pack.baseline,
        pack=result.pack,
        host=host,
        summary=result.summary,
        results=result.results,
        scanned_at=scanned_at.strftime("%Y-%m-%d %H:%M"),
        version=__version__,
        install_note=install_note(result.pack.baseline.product, host),
        Status=Status,
    )
    path.write_text(html, encoding="utf-8")


def to_payload(result: PackResult, host: HostInfo, scanned_at: datetime) -> dict:
    b = result.pack.baseline
    return {
        "format": "gcbchecker-report/1",
        "agent_version": __version__,
        "scanned_at": scanned_at.astimezone().isoformat(timespec="seconds"),
        "host": host.to_dict(),
        "pack": {"pack_id": result.pack.pack_id, "sha256": result.pack.sha256,
                 "code": b.code, "name": b.name, "doc_version": b.doc_version},
        "summary": result.summary,
        "results": [{"id": r.rule.id, "status": r.status.value, "actual": r.actual, "detail": r.detail}
                    for r in result.results],
    }


def write_json(payload: dict, path: Path) -> None:
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=1), encoding="utf-8")


def write_reports(result: PackResult, host: HostInfo, scanned_at: datetime, out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = report_stem(result, host)
    paths = {"csv": out_dir / f"{stem}.csv", "html": out_dir / f"{stem}.html", "json": out_dir / f"{stem}.json"}
    write_csv(result, paths["csv"])
    write_html(result, host, scanned_at, paths["html"])
    write_json(to_payload(result, host, scanned_at), paths["json"])
    return paths

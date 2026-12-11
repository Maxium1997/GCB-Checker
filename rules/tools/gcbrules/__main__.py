"""python -m gcbrules：產生規則包。"""

from __future__ import annotations

import argparse
import collections
import hashlib
import json
import shutil
import tempfile
import zipfile
from pathlib import Path

from gcbrules.admx import PolicyIndex
from gcbrules.build import convert, to_rule
from gcbrules.docx_items import read_items
from gcbrules.gpo import GpoBackup

ROOT = Path(__file__).resolve().parents[2]
SOURCES = ROOT / "sources.json"


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extract(zip_path: Path, dest: Path) -> Path:
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            name = info.filename
            if not info.flag_bits & 0x800:
                try:
                    name = name.encode("cp437").decode("utf-8")
                except UnicodeError:
                    pass
            target = (dest / name).resolve()
            if not str(target).startswith(str(dest.resolve())):
                raise ValueError(f"壓縮檔路徑不安全：{name}")
            if info.is_dir():
                target.mkdir(parents=True, exist_ok=True)
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(zf.read(info))
    return dest


def build_admx(downloads: Path, admx_dir: Path, templates: list[str], work: Path) -> PolicyIndex:
    combined = work / "PolicyDefinitions"
    (combined / "zh-tw").mkdir(parents=True)
    for f in admx_dir.glob("*.admx"):
        shutil.copy(f, combined / f.name)
    for d in admx_dir.iterdir():
        if d.is_dir() and d.name.lower() == "zh-tw":
            for f in d.glob("*.adml"):
                shutil.copy(f, combined / "zh-tw" / f.name)
    # 資安院政策範本覆蓋微軟原始範本（GCB 以這些範本製作 GPO）
    for name in templates:
        tdir = extract(downloads / name, work / ("tpl-" + hashlib.sha256(name.encode()).hexdigest()[:8]))
        for f in tdir.rglob("*.admx"):
            shutil.copy(f, combined / f.name)
        for f in tdir.rglob("*.adml"):
            if f.parent.name.lower() == "zh-tw":
                shutil.copy(f, combined / "zh-tw" / f.name)
    ix = PolicyIndex()
    ix.load_dir(combined)
    return ix


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="gcbrules", description="由資安院官方文件產生 TWGCB 規則包")
    ap.add_argument("--downloads", type=Path, required=True, help="放置 sources.json 所列官方檔案的資料夾")
    ap.add_argument("--admx", type=Path, required=True, help="微軟 Windows 11 ADMX 的 PolicyDefinitions 資料夾")
    ap.add_argument("--out", type=Path, default=ROOT / "packs")
    ap.add_argument("--only", nargs="*", help="只產生指定的 TWGCB 編號")
    ap.add_argument("--report", action="store_true", help="列出需人工確認的項目")
    args = ap.parse_args(argv)

    sources = json.loads(SOURCES.read_text(encoding="utf-8"))
    for name, meta in sources["files"].items():
        path = args.downloads / name
        if not path.exists():
            raise SystemExit(f"缺少檔案：{name}（{meta['url']}）")
        if sha256(path) != meta["sha256"]:
            raise SystemExit(f"SHA256 不符：{name}")

    args.out.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as tmp:
        work = Path(tmp)
        ix = build_admx(args.downloads, args.admx, sources["templates"], work)
        for pack in sources["packs"]:
            if args.only and pack["code"] not in args.only:
                continue
            gdir = extract(args.downloads / pack["gpo"], work / pack["code"])
            fallback = None
            if pack.get("gpo_subdir"):
                fallback = GpoBackup.load(gdir)
                gdir = next(p for p in gdir.rglob(pack["gpo_subdir"]) if p.is_dir())
            gpo = GpoBackup.load(gdir)
            gpo.fallback = fallback
            items = read_items(args.downloads / pack["doc"])
            rules, stats, manual = [], collections.Counter(), []
            for item in items:
                out = convert(item, ix, gpo)
                stats[out.basis] += 1
                if out.check is None:
                    manual.append((item.id, item.title, out.reason))
                rules.append(to_rule(item, out))
            data = {
                "schema_version": 1,
                "pack_id": f"{pack['code']}_v{pack['doc_version']}",
                "baseline": {
                    "code": pack["code"], "name": pack["name"], "category": pack["category"],
                    "doc_version": pack["doc_version"], "gpo_version": pack["gpo_version"],
                    "product": pack["product"], "platform": "windows",
                },
                "sources": {k: sources["files"][pack[k]]["sha256"] for k in ("doc", "gpo")},
                "rules": rules,
            }
            target = args.out / f"{pack['code']}.json"
            target.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{pack['code']} {pack['name']}：{len(rules)} 條（GPO {stats['gpo']}、推導 {stats['derived']}、人工 {stats['manual']}）→ {target}")
            if args.report:
                for rid, title, reason in manual:
                    print(f"  人工 {rid} {title}：{reason}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

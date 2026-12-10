"""從 TWGCB 說明文件（.docx）讀取「政府組態基準列表」。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import docx
from docx.oxml.ns import qn

LIST_TITLE = "政府組態基準列表"


@dataclass
class DocItem:
    seq: int
    gpo: str
    id: str
    category: str
    title: str
    description: str
    path: str
    expected: str
    note: str = ""


def _clean(text: str) -> str:
    return re.sub(r"[ \t　]+", " ", text.replace("\r", "")).strip()


def _one_line(text: str) -> str:
    return re.sub(r"\s*\n\s*", "", _clean(text))


def _find_list_table(document):
    """回傳緊接在「…政府組態基準列表」標題後的第一個表格。"""
    body = document.element.body
    seen_title = False
    tables = {t._tbl: t for t in document.tables}
    for el in body.iterchildren():
        if el.tag == qn("w:p"):
            text = "".join(x.text or "" for x in el.iter(qn("w:t")))
            if LIST_TITLE in text:
                seen_title = True
        elif el.tag == qn("w:tbl") and seen_title and len(el.findall(qn("w:tr"))) > 3:
            first = el.find(qn("w:tr"))
            text = "".join(x.text or "" for x in first.iter(qn("w:t")))
            if "TWGCB-ID" in text:
                return tables[el]
    raise ValueError("找不到政府組態基準列表")


def read_items(path: Path) -> list[DocItem]:
    document = docx.Document(str(path))
    table = _find_list_table(document)
    header = [_one_line(c.text) for c in table.rows[0].cells]

    def col(*names: str) -> int | None:
        for i, h in enumerate(header):
            if any(n in h for n in names):
                return i
        return None

    ci = {
        "seq": col("項次"), "gpo": col("GPO") if "GPO" in header else 1, "id": col("TWGCB-ID"),
        "category": col("類別"), "title": col("原則設定名稱"), "description": col("說明"),
        "path": col("GPO設定路徑", "設定方法"), "expected": col("GCB設定值"), "note": col("備註"),
    }
    items: list[DocItem] = []
    for row in table.rows[1:]:
        cells = row.cells

        def get(name: str, one_line: bool = True) -> str:
            i = ci[name]
            if i is None:
                return ""
            return _one_line(cells[i].text) if one_line else _clean(cells[i].text)

        rid = get("id")
        if not re.fullmatch(r"TWGCB-\d{2}-\d{3}-\d{4}", rid):
            continue
        items.append(DocItem(
            seq=int(get("seq") or len(items) + 1),
            gpo=get("gpo"),
            id=rid,
            category=get("category"),
            title=get("title"),
            description=get("description", one_line=False),
            path=get("path"),
            expected=get("expected", one_line=False),
            note=get("note", one_line=False),
        ))
    return items

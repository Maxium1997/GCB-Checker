"""解析 ADMX／ADML，建立「類別路徑＋原則名稱 → 登錄位置」索引。"""

from __future__ import annotations

import difflib
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from lxml import etree


def norm(text: str) -> str:
    """比對用正規化：全形轉半形、去空白與標點、轉小寫。"""
    s = unicodedata.normalize("NFKC", text or "")
    s = s.replace("：", ":").lower().replace("發布", "發佈").replace("簽署", "簽章")
    return re.sub(r"[\s\"'「」『』〔〕\[\]【】()（）,，、.。:;；!！?？\-_/\\·•’‘“”]+", "", s)


@dataclass
class RegValue:
    """原則會寫入的一個登錄值。"""
    key: str
    value: str
    kind: str  # main / list / element
    element_type: str = ""
    element_id: str = ""
    enum: dict[str, Any] = field(default_factory=dict)


@dataclass
class Policy:
    ns: str
    name: str
    cls: str
    display: str
    category_path: list[str]
    key: str
    value_name: str
    enabled_value: Any = None
    disabled_value: Any = None
    enabled_list: list[tuple[str, str, Any]] = field(default_factory=list)
    disabled_list: list[tuple[str, str, Any]] = field(default_factory=list)
    elements: list[RegValue] = field(default_factory=list)
    source: str = ""

    def registry_values(self) -> list[RegValue]:
        out: list[RegValue] = []
        if self.value_name:
            out.append(RegValue(self.key, self.value_name, "main"))
        for key, vn, _ in self.enabled_list + self.disabled_list:
            out.append(RegValue(key, vn, "list"))
        out.extend(self.elements)
        return out


def _value_of(node) -> Any:
    if node is None:
        return None
    for child in node:
        if not isinstance(child.tag, str):
            continue
        tag = etree.QName(child).localname
        if tag == "decimal":
            return int(child.get("value"))
        if tag == "longDecimal":
            return int(child.get("value"))
        if tag == "string":
            return child.text or ""
        if tag == "delete":
            return "__delete__"
    return None


class PolicyIndex:
    def __init__(self) -> None:
        self.strings: dict[str, str] = {}
        self.categories: dict[tuple[str, str], tuple[str, str | None]] = {}
        self.policies: list[Policy] = []

    def load_dir(self, admx_dir: Path, lang: str = "zh-tw") -> None:
        langdir = None
        for d in admx_dir.iterdir():
            if d.is_dir() and d.name.lower() == lang.lower():
                langdir = d
        for admx in sorted(admx_dir.glob("*.admx")):
            strings: dict[str, str] = {}
            if langdir is not None:
                for cand in langdir.iterdir():
                    if cand.name.lower() == admx.stem.lower() + ".adml":
                        strings = self._load_adml(cand)
            self._load_admx(admx, strings)
        self._resolve()

    @staticmethod
    def _load_adml(path: Path) -> dict[str, str]:
        tree = etree.parse(str(path), etree.XMLParser(recover=True, huge_tree=True))
        out: dict[str, str] = {}
        for node in tree.iter("{*}string"):
            out[node.get("id")] = (node.text or "").strip()
        return out

    def _load_admx(self, path: Path, strings: dict[str, str]) -> None:
        tree = etree.parse(str(path), etree.XMLParser(recover=True, huge_tree=True))
        root = tree.getroot()
        prefixes: dict[str, str] = {}
        target_ns = ""
        for node in root.iter("{*}target"):
            target_ns = node.get("namespace")
            prefixes[node.get("prefix")] = target_ns
        for node in root.iter("{*}using"):
            prefixes[node.get("prefix")] = node.get("namespace")

        def ref(r: str | None) -> tuple[str, str] | None:
            if not r:
                return None
            if ":" in r:
                p, n = r.split(":", 1)
                return prefixes.get(p, p), n
            return target_ns, r

        def text(s: str | None) -> str:
            if not s:
                return ""
            m = re.fullmatch(r"\$\(string\.(.+)\)", s)
            return strings.get(m.group(1), m.group(1)) if m else s

        for cat in root.iter("{*}category"):
            parent = cat.find("{*}parentCategory")
            self.categories[(target_ns, cat.get("name"))] = (
                text(cat.get("displayName")),
                ref(parent.get("ref")) if parent is not None else None,
            )
        for pol in root.iter("{*}policy"):
            parent = pol.find("{*}parentCategory")
            key = pol.get("key", "")
            p = Policy(
                ns=target_ns,
                name=pol.get("name"),
                cls=pol.get("class", "Machine"),
                display=text(pol.get("displayName")),
                category_path=[],
                key=key,
                value_name=pol.get("valueName", ""),
                source=path.name,
            )
            p.enabled_value = _value_of(pol.find("{*}enabledValue"))
            p.disabled_value = _value_of(pol.find("{*}disabledValue"))
            for lname, target in (("enabledList", p.enabled_list), ("disabledList", p.disabled_list)):
                lst = pol.find("{*}" + lname)
                if lst is not None:
                    dkey = lst.get("defaultKey", key)
                    for item in lst.findall("{*}item"):
                        target.append((item.get("key", dkey), item.get("valueName"), _value_of(item.find("{*}value"))))
            elements = pol.find("{*}elements")
            if elements is not None:
                for el in elements:
                    if not isinstance(el.tag, str):
                        continue
                    etype = etree.QName(el).localname
                    ekey = el.get("key", key)
                    enum: dict[str, Any] = {}
                    if etype == "enum":
                        for item in el.findall("{*}item"):
                            enum[text(item.get("displayName"))] = _value_of(item.find("{*}value"))
                    if etype == "boolean":
                        enum["true"] = _value_of(el.find("{*}trueValue"))
                        enum["false"] = _value_of(el.find("{*}falseValue"))
                    p.elements.append(RegValue(ekey, el.get("valueName", ""), "element", etype, el.get("id", ""), enum))
            p._parent = ref(parent.get("ref")) if parent is not None else None  # type: ignore[attr-defined]
            self.policies.append(p)

    def category_chain(self, ref: tuple[str, str] | None) -> list[str]:
        chain: list[str] = []
        seen = set()
        while ref and ref not in seen:
            seen.add(ref)
            entry = self.categories.get(ref)
            if entry is None:
                # 找不到命名空間時改用名稱比對（各 ADMX 可能用不同前綴）
                cands = [k for k in self.categories if k[1] == ref[1]]
                if not cands:
                    break
                entry = self.categories[cands[0]]
            chain.append(entry[0])
            ref = entry[1]
        return list(reversed(chain))

    def _resolve(self) -> None:
        for p in self.policies:
            p.category_path = self.category_chain(getattr(p, "_parent", None))

    def lookup(self, scope: str, category: list[str], name: str) -> list[Policy]:
        """scope: Machine 或 User。先比對完整路徑，再退而只比對名稱。"""
        ncat = [norm(c) for c in category]
        nname = norm(name)
        ok_cls = {scope, "Both"}
        by_name = [p for p in self.policies if p.cls in ok_cls and norm(p.display) == nname]
        exact = [p for p in by_name if [norm(c) for c in p.category_path] == ncat]
        if exact:
            return exact
        tail = [p for p in by_name if ncat and norm(p.category_path[-1] if p.category_path else "") == ncat[-1]]
        if tail:
            return tail
        if by_name:
            return by_name
        # 名稱有細微差異（錯字、括號、說明文字被截短）時，在同一類別內找最接近的名稱
        same_cat = [p for p in self.policies if p.cls in ok_cls and [norm(c) for c in p.category_path] == ncat]
        scored = []
        for p in same_cat:
            pn = norm(p.display)
            ratio = difflib.SequenceMatcher(None, pn, nname).ratio()
            if pn and (nname.startswith(pn) or pn.startswith(nname)):
                ratio = max(ratio, 0.9)
            scored.append((ratio, p))
        scored.sort(key=lambda x: -x[0])
        if scored and scored[0][0] >= 0.8:
            top = scored[0][0]
            return [p for r, p in scored if r == top]
        return []

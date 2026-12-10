import struct
from pathlib import Path

from gcbrules.admx import PolicyIndex, norm
from gcbrules.build import threshold
from gcbrules.docx_items import DocItem
from gcbrules.gpo import GpoBackup, parse_registry_value
from gcbrules.build import convert
from gcbrules.pol import parse_pol


def _entry(key: str, value: str, rtype: int, data: bytes) -> bytes:
    u = lambda s: s.encode("utf-16-le") + b"\x00\x00"  # noqa: E731
    return (b"[\x00" + u(key) + b";\x00" + u(value) + b";\x00" + struct.pack("<I", rtype) + b";\x00"
            + struct.pack("<I", len(data)) + b";\x00" + data + b"]\x00")


def make_pol(*entries: bytes) -> bytes:
    return b"PReg" + struct.pack("<I", 1) + b"".join(entries)


def test_parse_pol():
    raw = make_pol(
        _entry(r"Software\Policies\Google\Chrome", "SyncDisabled", 4, struct.pack("<I", 1)),
        _entry(r"Software\Policies\Google\Chrome", "AuthSchemes", 1, "negotiate\x00".encode("utf-16-le")),
        _entry(r"Software\Policies\X", "**del.Old", 1, " \x00".encode("utf-16-le")),
    )
    e = parse_pol(raw)
    assert [(x.value, x.data) for x in e] == [("SyncDisabled", 1), ("AuthSchemes", "negotiate"), ("**del.Old", " ")]
    assert e[2].is_delete and e[2].target_value == "Old"


def test_threshold():
    assert threshold("90天以下，但須大於0天", 90) == ("range", {"min": 1, "max": 90})
    assert threshold("16,384KB以上", 16384) == ("gte", 16384)
    assert threshold("2次以下", "2") == ("lte", 2)
    assert threshold("啟用", 1) == ("eq", 1)
    assert threshold("啟用", "negotiate") == ("eq", "negotiate")


def test_registry_value_types():
    assert parse_registry_value("4,1") == (4, 1)
    assert parse_registry_value('1,"2"') == (1, "2")
    assert parse_registry_value("7,") == (7, [])
    assert parse_registry_value("7,a,b") == (7, ["a", "b"])
    assert parse_registry_value("3,0") == (3, "00")


def test_norm():
    assert norm("開啟〔透過HTTP進行Basic摘要認證〕") == norm("開啟 [透過 HTTP 進行 Basic 摘要認證]")
    assert norm("網路存取：允許匿名SID/名稱轉譯") == norm("網路存取: 允許匿名 SID/名稱轉譯")


ADMX = """<?xml version="1.0" encoding="utf-8"?>
<policyDefinitions revision="1.0" schemaVersion="1.0">
  <policyNamespaces><target prefix="t" namespace="Test.Policies"/></policyNamespaces>
  <categories>
    <category name="Root" displayName="$(string.Root)"/>
    <category name="Sub" displayName="$(string.Sub)"><parentCategory ref="Root"/></category>
  </categories>
  <policies>
    <policy name="P1" class="Machine" displayName="$(string.P1)" key="Software\\Policies\\Test" valueName="Flag">
      <parentCategory ref="Sub"/>
      <enabledValue><decimal value="1"/></enabledValue><disabledValue><decimal value="0"/></disabledValue>
    </policy>
    <policy name="P2" class="Machine" displayName="$(string.P2)" key="Software\\Policies\\Test">
      <parentCategory ref="Sub"/>
      <elements><list id="L" key="Software\\Policies\\Test\\List"/></elements>
    </policy>
  </policies>
</policyDefinitions>"""

ADML = """<?xml version="1.0" encoding="utf-8"?>
<policyDefinitionResources revision="1.0" schemaVersion="1.0"><resources><stringTable>
<string id="Root">測試元件</string><string id="Sub">子類別</string>
<string id="P1">關閉測試功能</string><string id="P2">封鎖清單</string>
</stringTable></resources></policyDefinitionResources>"""


def _index(tmp_path: Path) -> PolicyIndex:
    (tmp_path / "zh-TW").mkdir()
    (tmp_path / "test.admx").write_text(ADMX, encoding="utf-8")
    (tmp_path / "zh-TW" / "test.adml").write_text(ADML, encoding="utf-8")
    ix = PolicyIndex()
    ix.load_dir(tmp_path)
    return ix


def _item(title: str, expected: str) -> DocItem:
    return DocItem(1, "GPO", "TWGCB-99-999-0001", "子類別", title, "", 
                   f"電腦設定\\系統管理範本\\測試元件\\子類別\\{title}", expected)


def test_admin_template_from_gpo(tmp_path):
    ix = _index(tmp_path)
    assert ix.lookup("Machine", ["測試元件", "子類別"], "關閉測試功能")[0].name == "P1"
    gpo = GpoBackup()
    gpo.machine_pol = parse_pol(make_pol(
        _entry(r"Software\Policies\Test", "Flag", 4, struct.pack("<I", 1)),
        _entry(r"Software\Policies\Test\List", "**delvals.", 1, " \x00".encode("utf-16-le")),
        _entry(r"Software\Policies\Test\List", "1", 1, "*\x00".encode("utf-16-le")),
    ))
    out = convert(_item("關閉測試功能", "啟用"), ix, gpo)
    assert out.basis == "gpo"
    assert out.check == {"type": "registry", "hive": "HKLM", "key": r"Software\Policies\Test",
                         "value": "Flag", "op": "eq", "data": 1}
    out = convert(_item("封鎖清單", "啟用"), ix, gpo)
    assert out.check["type"] == "registry_list" and out.check["data"] == ["*"]


def test_missing_in_gpo_is_manual_or_derived(tmp_path):
    ix = _index(tmp_path)
    gpo = GpoBackup()
    assert convert(_item("關閉測試功能", "停用"), ix, gpo).basis == "derived"
    assert convert(_item("封鎖清單", "啟用"), ix, gpo).check is None
    assert convert(_item("不存在的原則", "啟用"), ix, gpo).check is None


def test_security_settings():
    gpo = GpoBackup()
    gpo._load_inf("""[System Access]
MaximumPasswordAge = 90
NewAdministratorName = "Renamed_Admin"
[Privilege Rights]
SeTcbPrivilege =
[Registry Values]
MACHINE\\System\\CurrentControlSet\\Control\\Lsa\\LmCompatibilityLevel=4,5
""")
    gpo.secopt_names["網路安全性: LAN Manager 驗證等級"] = r"MACHINE\System\CurrentControlSet\Control\Lsa\LmCompatibilityLevel"
    base = "電腦設定\\Windows設定\\安全性設定\\"
    mk = lambda path, title, exp: DocItem(1, "", "TWGCB-99-999-0001", "", title, "", base + path, exp)  # noqa: E731
    c = convert(mk("帳戶原則\\密碼原則\\密碼最長使用期限", "密碼最長使用期限", "90天以下，但須大於0天"), None, gpo).check
    assert c["op"] == "range" and c["data"] == {"min": 1, "max": 90}
    c = convert(mk("本機原則\\安全性選項\\帳戶：重新命名系統管理員帳戶", "帳戶：重新命名系統管理員帳戶", "Renamed_Admin"), None, gpo).check
    assert c["op"] == "ne" and c["data"] == "Administrator"
    c = convert(mk("本機原則\\使用者權限指派\\當成作業系統的一部分", "當成作業系統的一部分", "No One"), None, gpo).check
    assert c["data"] == [] and c["missing"] == "pass"
    c = convert(mk("本機原則\\安全性選項\\網路安全性：LAN Manager驗證等級", "網路安全性：LAN Manager驗證等級", "只傳送NTLMv2回應"), None, gpo).check
    assert c["key"] == r"System\CurrentControlSet\Control\Lsa" and c["data"] == 5

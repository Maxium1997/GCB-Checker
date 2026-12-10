from gcbchecker.collectors import AuditSource, DictRegistry, SeceditSource, decode_text
from gcbchecker.evaluate import MISSING

INF = """[Unicode]
Unicode=yes
[System Access]
MinimumPasswordAge = 1
NewAdministratorName = "Admin2"
[Privilege Rights]
SeNetworkLogonRight = *S-1-5-32-544
"""

AUDIT = """Machine Name,Policy Target,Subcategory,Subcategory GUID,Inclusion Setting,Exclusion Setting,Setting Value
PC,System,Audit Logon,{0cce9215-69ae-11d9-bed3-505054503030},Success and Failure,,3
"""


def test_secedit_parse():
    src = SeceditSource.from_text(INF)
    assert src.get("System Access", "minimumpasswordage") == 1
    assert src.get("system access", "NewAdministratorName") == "Admin2"
    assert src.get("Privilege Rights", "SeNetworkLogonRight") == "*S-1-5-32-544"
    assert src.get("Privilege Rights", "SeTcbPrivilege") is MISSING
    assert src.get("Registry Values", "x") is MISSING


def test_audit_parse_and_default():
    src = AuditSource.from_text(AUDIT)
    assert src.get("0cce9215-69ae-11d9-bed3-505054503030") == 3
    assert src.get("{0CCE9215-69AE-11D9-BED3-505054503030}") == 3
    assert src.get("{0cce9216-69ae-11d9-bed3-505054503030}") == 0


def test_decode_text_utf16():
    raw = "﻿[Unicode]".encode("utf-16-le")
    assert decode_text(b"\xff\xfe" + "[Unicode]".encode("utf-16-le")) == "[Unicode]"
    assert "[Unicode]" in decode_text(raw)


def test_dict_registry_case_insensitive_and_lists():
    reg = DictRegistry({
        ("HKLM", r"Software\Policies\Google\Chrome", "SyncDisabled"): 1,
        ("HKLM", r"Software\Policies\Google\Chrome\ExtensionInstallBlocklist", "1"): "*",
    })
    assert reg.get("hklm", r"software\policies\google\chrome", "syncdisabled") == 1
    assert reg.get("HKLM", r"Software\Policies\Google\Chrome", "Missing") is MISSING
    assert reg.list_values("HKLM", r"Software\Policies\Google\Chrome\ExtensionInstallBlocklist") == ["*"]
    assert reg.list_values("HKLM", r"Software\Nope") is MISSING

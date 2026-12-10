import pytest

from gcbchecker.evaluate import MISSING, EvaluationError, compare, display


def test_eq_numbers_and_strings():
    assert compare("eq", 1, 1)
    assert compare("eq", "1", 1)
    assert compare("eq", "Negotiate", "negotiate")
    assert not compare("eq", 0, 1)


def test_missing_defaults_to_fail():
    assert not compare("eq", MISSING, 1)
    assert compare("set_eq", MISSING, [], missing="pass")


def test_thresholds():
    assert compare("gte", 16384, 16384)
    assert not compare("gte", 4096, 16384)
    assert compare("lte", 2, 2)
    assert compare("range", 90, {"min": 1, "max": 90})
    assert not compare("range", 0, {"min": 1, "max": 90})


def test_sid_sets_ignore_order_and_star():
    assert compare("set_eq", "*S-1-5-32-546,*S-1-5-113", ["*S-1-5-113", "*s-1-5-32-546"])
    assert not compare("set_eq", "*S-1-5-32-544,*S-1-5-32-545", ["*S-1-5-32-544"])


def test_audit_includes_bitmask():
    assert compare("includes", 3, 2)
    assert compare("includes", 3, 1)
    assert not compare("includes", 1, 3)


def test_exists_and_regex():
    assert compare("exists", "", None)
    assert not compare("exists", MISSING, None)
    assert compare("not_exists", MISSING, None)
    assert compare("regex", "abc123", r"[a-z]+\d+")


def test_bad_number_raises():
    with pytest.raises(EvaluationError):
        compare("gte", "abc", 1)


def test_display():
    assert display(MISSING) == "未設定"
    assert display([]) == "（空白）"
    assert display(["a", "b"]) == "a, b"

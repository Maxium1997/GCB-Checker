import io

from gcbchecker.cli import setup_console


def test_redirected_output_handles_chinese_symbols():
    raw = io.BytesIO()
    stream = io.TextIOWrapper(raw, encoding="cp1252")
    setup_console([stream])
    stream.write("全部 431｜符合 400")
    stream.flush()
    assert raw.getvalue().decode("utf-8") == "全部 431｜符合 400"

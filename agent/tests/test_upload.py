

def test_upload_does_not_follow_redirects():
    """重新導向時不能把回報金鑰帶到別的網址。"""
    import ssl
    import urllib.request

    from gcbchecker.upload import _NoRedirect, _opener

    req = urllib.request.Request("https://twgcb.dotwebsite.cc/api/v1/reports", headers={"Authorization": "Bearer k"})
    assert _NoRedirect().redirect_request(req, None, 302, "Found", {}, "https://evil.example/") is None
    assert any(isinstance(h, _NoRedirect) for h in _opener(ssl.create_default_context()).handlers)

"""連網時把檢測結果回報到伺服器（twgcb.dotwebsite.cc）。"""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass

from gcbchecker import __version__

DEFAULT_SERVER = "https://twgcb.dotwebsite.cc"
REPORT_PATH = "/api/v1/reports"


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """不跟隨重新導向：urllib 預設會把 Authorization（回報金鑰）一併帶到新網址。"""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _opener(ctx: ssl.SSLContext) -> urllib.request.OpenerDirector:
    return urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx), _NoRedirect)


@dataclass
class UploadResult:
    ok: bool
    message: str
    report_id: str = ""


def check_server(server: str) -> str:
    """回報金鑰會放在標頭中送出，只允許 HTTPS。回傳錯誤訊息，正確時回傳空字串。"""
    if not server.lower().startswith("https://"):
        return f"回報伺服器必須使用 https：{server}"
    return ""


def upload(payload: dict, server: str, unit_key: str, timeout: float = 20) -> UploadResult:
    """上傳單一規則包的結果。unit_key 是單位的回報金鑰，隨下載連結提供。"""
    err = check_server(server)
    if err:
        return UploadResult(False, err)
    url = server.rstrip("/") + REPORT_PATH
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {unit_key}",
        "User-Agent": f"GCBChecker/{__version__}",
    })
    try:
        # check_server 已限制網址必須是 https
        with _opener(ssl.create_default_context()).open(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
            return UploadResult(True, "已回報", str(data.get("id", "")))
    except ValueError:
        # 伺服器回應不是 JSON（例如代理伺服器的錯誤頁），不能當成已回報。
        return UploadResult(False, "伺服器回應格式不正確")
    except urllib.error.HTTPError as exc:
        detail = ""
        try:
            detail = json.loads(exc.read().decode("utf-8")).get("error", "")
        except (ValueError, OSError):
            pass
        return UploadResult(False, f"伺服器拒絕（{exc.code}）{detail}".strip())
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        reason = getattr(exc, "reason", exc)
        return UploadResult(False, f"無法連線：{reason}")

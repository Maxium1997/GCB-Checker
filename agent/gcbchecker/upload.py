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


@dataclass
class UploadResult:
    ok: bool
    message: str
    report_id: str = ""


def upload(payload: dict, server: str, unit_key: str, timeout: float = 20) -> UploadResult:
    """上傳單一規則包的結果。unit_key 是單位的回報金鑰，隨下載連結提供。"""
    url = server.rstrip("/") + REPORT_PATH
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json; charset=utf-8",
        "Authorization": f"Bearer {unit_key}",
        "User-Agent": f"GCBChecker/{__version__}",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl.create_default_context()) as resp:
            data = json.loads(resp.read().decode("utf-8") or "{}")
            return UploadResult(True, "已回報", str(data.get("id", "")))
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

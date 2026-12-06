# -*- coding: utf-8 -*-
"""pindou 网页服务：标准库 http.server，零第三方依赖。"""
from __future__ import annotations

import json
import mimetypes
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from .. import palette
from . import jobs

ROOT = Path(__file__).resolve().parents[2]      # 仓库根（含 presets/）
STATIC = Path(__file__).with_name("static")
ALLOWED_EXT = {".png", ".jpg", ".csv", ".txt"}
MAX_BODY = 12 * 1024 * 1024


def _json(handler, payload, status=HTTPStatus.OK):
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.send_header("Cache-Control", "no-store")
    handler.end_headers()
    handler.wfile.write(body)


def _bytes(handler, data: bytes, content_type: str, status=HTTPStatus.OK):
    handler.send_response(status)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(data)))
    handler.send_header("Cache-Control", "no-cache")
    handler.end_headers()
    handler.wfile.write(data)


class Handler(BaseHTTPRequestHandler):
    server_version = "pindou-web/1.0"
    out_root: Path = ROOT / "out" / "web"

    # ------------------------------------------------------------ 路由
    def do_GET(self):  # noqa: N802
        try:
            self._get()
        except Exception as exc:  # noqa: BLE001
            self._fail(exc)

    def do_POST(self):  # noqa: N802
        try:
            self._post()
        except jobs.BadRequest as exc:
            _json(self, {"error": str(exc)}, HTTPStatus.BAD_REQUEST)
        except Exception as exc:  # noqa: BLE001
            self._fail(exc)

    def _fail(self, exc: Exception):
        self.log_error("%s", exc)
        _json(self, {"error": f"服务器错误：{exc}"}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def _get(self):
        parsed = urlparse(self.path)
        path = unquote(parsed.path)

        if path in ("/", "/index.html"):
            return self._static("index.html")
        if path.startswith("/static/"):
            return self._static(path[len("/static/"):])
        if path == "/api/health":
            return _json(self, {"ok": True, "version": "1.1.0"})
        if path == "/api/presets":
            return _json(self, {"presets": jobs.list_presets(ROOT, self.out_root)})
        if path == "/api/brands":
            return _json(self, {"brands": list(palette.BRANDS), "default": palette.DEFAULT_BRAND})
        if path == "/api/palette":
            raw = parse_qs(parsed.query).get("brand", [palette.DEFAULT_BRAND])[0]
            brand = raw if raw in palette.BRANDS else palette.DEFAULT_BRAND
            return _json(self, {"brand": brand, "colors": [
                {"code": c.code, "hex": c.hex, "rgb": list(c.rgb)}
                for c in palette.brand(brand).colors
            ]})
        if path.startswith("/files/"):
            return self._file(path[len("/files/"):])
        return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)

    def _post(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        if length > MAX_BODY:
            raise jobs.BadRequest("请求体太大")
        raw = self.rfile.read(length) if length else b"{}"
        try:
            payload = json.loads(raw or b"{}")
        except json.JSONDecodeError as exc:
            raise jobs.BadRequest("请求不是合法 JSON") from exc

        if parsed.path == "/api/generate":
            result = jobs.generate(payload, ROOT, self.out_root)
            return _json(self, result)
        if parsed.path == "/api/tiles":
            return _json(self, {"error": "请直接带 tile 参数调用 /api/generate"}, HTTPStatus.BAD_REQUEST)
        return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)

    # ------------------------------------------------------------ 静态与文件
    def _static(self, name: str):
        if "/" in name or name.startswith("."):
            return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)
        path = STATIC / name
        if not path.exists():
            return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)
        ctype = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if ctype.startswith("text/") or ctype in ("application/javascript",):
            ctype += "; charset=utf-8"
        _bytes(self, path.read_bytes(), ctype)

    def _file(self, relative: str):
        parts = [p for p in relative.split("/") if p not in ("", ".", "..")]
        if len(parts) != 2:
            return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)
        job, name = parts
        if Path(name).suffix.lower() not in ALLOWED_EXT:
            return _json(self, {"error": "forbidden"}, HTTPStatus.FORBIDDEN)
        base = Path(self.out_root).resolve()
        target = (base / job / name).resolve()
        if not str(target).startswith(str(base)) or not target.is_file():
            return _json(self, {"error": "not found"}, HTTPStatus.NOT_FOUND)
        ctype = mimetypes.guess_type(target.name)[0] or "application/octet-stream"
        _bytes(self, target.read_bytes(), ctype)

    # ------------------------------------------------------------ 日志
    def log_message(self, fmt, *args):  # noqa: A003
        print(f"[web] {self.address_string()} {fmt % args}")


def create_server(host: str = "127.0.0.1", port: int = 8765,
                  out_root: Path | None = None) -> ThreadingHTTPServer:
    Handler.out_root = Path(out_root) if out_root else ROOT / "out" / "web"
    Handler.out_root.mkdir(parents=True, exist_ok=True)
    httpd = ThreadingHTTPServer((host, port), Handler)
    httpd.daemon_threads = True
    return httpd

"""Web server: studio dashboard at / and JSON API for ad-copy generation.

Run:  python app.py            (then open http://localhost:8000)
Env:  HOST (default 0.0.0.0), PORT (default 8000).

Privacy note: by default garment/model photos are handled entirely in
the browser (canvas) and never uploaded. Only if REPLICATE_API_TOKEN is
configured and the user explicitly clicks an AI action are photos sent
via this server to Replicate for inference.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from tryon_studio import providers  # noqa: E402
from tryon_studio.copygen import generate_adcopy  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(message)s")
LOGGER = logging.getLogger(__name__)
MAX_BODY = int(os.environ.get("MAX_BODY_BYTES", str(64 * 1024)))
MAX_IMAGE_BODY = int(os.environ.get("MAX_IMAGE_BODY_BYTES", str(16 * 1024 * 1024)))


def _log(event: str, **fields) -> None:
    LOGGER.info(json.dumps({"event": event, **fields}))


def load_demo() -> dict:
    data = json.loads((ROOT / "data" / "sample_products.json")
                      .read_text(encoding="utf-8"))
    first = data["products"][0]
    return {"sample_products": data["products"], "scenes": data["scenes"],
            "relight_presets": data["relight_presets"],
            "demo_adcopy": generate_adcopy(first),
            "note": "Photos stay in the browser; demo uses sample text only."}


class Handler(BaseHTTPRequestHandler):
    server_version = "TryOnStudio/0.1"

    def _send(self, status: int, body: bytes, ctype: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, obj: dict) -> None:
        self._send(status, json.dumps(obj, ensure_ascii=False).encode(),
                   "application/json; charset=utf-8")

    def do_GET(self) -> None:  # noqa: N802
        path = self.path.split("?")[0]
        if path in ("/", "/index.html", "/dashboard.html"):
            page = ROOT / "dashboard.html"
            if page.exists():
                self._send(200, page.read_bytes(),
                           "text/html; charset=utf-8")
            else:
                self._json(500, {"error": "dashboard.html missing"})
        elif path in ("/health", "/api/health"):
            self._json(200, {"status": "ok", "service": "virtual-tryon-studio"})
        elif path == "/api/status":
            self._json(200, providers.status())
        elif path == "/api/demo":
            try:
                self._json(200, load_demo())
            except Exception as exc:  # pragma: no cover
                _log("demo_error", error=str(exc))
                self._json(500, {"error": "demo unavailable"})
        else:
            self._json(404, {"error": "not found", "path": path})

    def do_POST(self) -> None:  # noqa: N802
        try:
            path = self.path.split("?")[0]
            if path not in ("/api/adcopy", "/api/tryon", "/api/remove-bg"):
                self._json(404, {"error": "not found", "path": path})
                return
            limit = MAX_BODY if path == "/api/adcopy" else MAX_IMAGE_BODY
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = 0
            if length <= 0 or length > limit:
                self._json(413, {"error": f"body must be 1..{limit} bytes"})
                return
            try:
                payload = json.loads(self.rfile.read(length).decode("utf-8"))
            except (ValueError, UnicodeDecodeError):
                self._json(400, {"error": "invalid JSON body"})
                return
            try:
                if path == "/api/adcopy":
                    result = generate_adcopy(payload)
                    _log("adcopy", product=result["product"],
                         lang=result["lang"], platform=result["platform"])
                elif path == "/api/tryon":
                    # Explicit user action: photos go to Replicate (see README).
                    result = providers.run_tryon(
                        payload.get("human_image"), payload.get("garment_image"),
                        str(payload.get("category") or "upper_body"))
                    _log("tryon", status=result["status"])
                else:
                    result = providers.run_remove_background(payload.get("image"))
                    _log("remove_bg", status=result["status"])
            except ValueError as exc:
                self._json(400, {"error": str(exc)})
                return
            except providers.ProviderError as exc:
                code = 503 if "not configured" in str(exc) else 502
                self._json(code, {"error": str(exc),
                                  "fallback": "canvas-simulation"})
                return
            self._json(200, result)
        except Exception as exc:
            LOGGER.exception("unhandled error in do_POST: %s", exc)
            try:
                self._json(500, {"error": "internal server error"})
            except Exception:
                pass

    def log_message(self, fmt, *args):  # quieter default access log
        _log("http", message=fmt % args)


def main() -> None:
    host = os.environ.get("HOST", "0.0.0.0")
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer((host, port), Handler)
    _log("startup", host=host, port=port)
    print(f"Virtual Try-On Studio: http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()


if __name__ == "__main__":
    main()

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))

import app as app_module  # noqa: E402


class TestApp(unittest.TestCase):
    def setUp(self):
        # Ensure no real token leaks into tests: fallback mode.
        patcher = mock.patch.dict(os.environ, {}, clear=False)
        patcher.start()
        os.environ.pop("REPLICATE_API_TOKEN", None)
        self.addCleanup(patcher.stop)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0),
                                          app_module.Handler)
        threading.Thread(target=self.server.serve_forever,
                         daemon=True).start()
        self.base = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)

    def get(self, path):
        with urllib.request.urlopen(self.base + path) as r:
            return r.status, r.read().decode()

    def post(self, path, payload):
        req = urllib.request.Request(
            self.base + path, method="POST",
            headers={"Content-Type": "application/json"},
            data=json.dumps(payload).encode())
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as exc:
            return exc.code, json.load(exc)

    def test_health_dashboard_demo_status(self):
        self.assertEqual(json.loads(self.get("/api/health")[1])["status"],
                         "ok")
        self.assertEqual(self.get("/health")[0], 200)
        html = self.get("/")[1]
        self.assertIn("Try-On", html)
        self.assertIn("never uploaded", html)
        self.assertIn("Replicate", html)
        demo = json.loads(self.get("/api/demo")[1])
        self.assertTrue(demo["sample_products"])
        self.assertTrue(demo["demo_adcopy"]["caption"])
        status = json.loads(self.get("/api/status")[1])
        self.assertFalse(status["replicate_configured"])
        self.assertEqual(status["mode"], "canvas-simulation-fallback")

    def test_adcopy_ok_and_validation_400(self):
        code, out = self.post("/api/adcopy",
                              {"product": "Cotton Kurti", "price": 799,
                               "lang": "mix"})
        self.assertEqual(code, 200)
        self.assertEqual(out["category"], "ethnic")
        self.assertIn("₹799", out["caption"])
        code, out = self.post("/api/adcopy", {"product": "", "price": 0})
        self.assertEqual(code, 400)
        self.assertIn("error", out)

    def test_tryon_no_token_503_fallback(self):
        png = "data:image/png;base64,iVBORw0KGgo="
        code, out = self.post("/api/tryon",
                              {"human_image": png, "garment_image": png})
        self.assertEqual(code, 503)
        self.assertEqual(out["fallback"], "canvas-simulation")

    def test_unknown_route_404(self):
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(self.base + "/nope")
        self.assertEqual(ctx.exception.code, 404)


if __name__ == "__main__":
    unittest.main()

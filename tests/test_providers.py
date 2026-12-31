import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tryon_studio import providers  # noqa: E402

PNG = "data:image/png;base64,iVBORw0KGgo="


class TestParsePrediction(unittest.TestCase):
    def test_string_output(self):
        out = providers.parse_prediction(
            {"id": "p1", "status": "succeeded",
             "output": "https://replicate.delivery/x.png"})
        self.assertEqual(out["result_url"], "https://replicate.delivery/x.png")
        self.assertEqual(out["status"], "succeeded")

    def test_list_and_dict_output(self):
        out = providers.parse_prediction({"output": ["https://a/1.png", 3]})
        self.assertEqual(out["output_urls"], ["https://a/1.png"])
        out = providers.parse_prediction(
            {"output": {"image": "https://a/2.png", "seed": 7}})
        self.assertEqual(out["result_url"], "https://a/2.png")

    def test_empty_and_error(self):
        out = providers.parse_prediction({"status": "failed", "error": "boom"})
        self.assertIsNone(out["result_url"])
        self.assertEqual(out["error"], "boom")
        with self.assertRaises(providers.ProviderError):
            providers.parse_prediction("not-a-dict")


class TestNoTokenFallback(unittest.TestCase):
    def test_status_booleans_only_no_token_leak(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            s = providers.status()
        self.assertFalse(s["replicate_configured"])
        self.assertEqual(s["mode"], "canvas-simulation-fallback")
        self.assertNotIn("token", {k.lower() for k in s})

    def test_tryon_without_token_raises_fallback(self):
        with mock.patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(providers.ProviderError) as ctx:
                providers.run_tryon(PNG, PNG)
        self.assertIn("not configured", str(ctx.exception))


class TestMockedTransport(unittest.TestCase):
    def test_tryon_request_shape_and_parsing(self):
        seen = {}

        def fake_transport(url, headers, payload):
            seen.update(url=url, headers=headers, payload=payload)
            return {"id": "pred1", "status": "succeeded",
                    "output": "https://replicate.delivery/tryon.png"}

        env = {"REPLICATE_API_TOKEN": "test-token-not-real"}
        with mock.patch.dict(os.environ, env, clear=True):
            out = providers.run_tryon(PNG, "https://example.com/g.jpg",
                                      "dresses", transport=fake_transport)
        self.assertEqual(out["result_url"],
                         "https://replicate.delivery/tryon.png")
        self.assertIn("cuuupid/idm-vton", seen["url"])
        self.assertEqual(seen["headers"]["Authorization"],
                         "Bearer test-token-not-real")
        self.assertEqual(seen["payload"]["input"]["category"], "dresses")
        self.assertEqual(seen["payload"]["input"]["human_img"], PNG)

    def test_remove_background_mocked(self):
        def fake(url, headers, payload):
            self.assertIn("cjwbw/rembg", url)
            return {"status": "succeeded", "output": ["https://a/bg.png"]}

        with mock.patch.dict(os.environ,
                             {"REPLICATE_API_TOKEN": "t"}, clear=True):
            out = providers.run_remove_background(PNG, transport=fake)
        self.assertEqual(out["kind"], "background-removal")
        self.assertEqual(out["result_url"], "https://a/bg.png")

    def test_status_configured_hides_token_value(self):
        with mock.patch.dict(os.environ,
                             {"REPLICATE_API_TOKEN": "secret-value"},
                             clear=True):
            s = providers.status()
        self.assertTrue(s["replicate_configured"])
        self.assertNotIn("secret-value", str(s))

    def test_validate_image_ref(self):
        self.assertEqual(providers.validate_image_ref(PNG, "x"), PNG)
        for bad in ["http://insecure/x.png", "file:///etc/passwd", "", None,
                    "data:text/html;base64,PHNjcmlwdD4="]:
            with self.assertRaises(ValueError):
                providers.validate_image_ref(bad, "x")

    def test_bad_category_rejected(self):
        with mock.patch.dict(os.environ,
                             {"REPLICATE_API_TOKEN": "t"}, clear=True):
            with self.assertRaises(ValueError):
                providers.run_tryon(PNG, PNG, "hats",
                                    transport=lambda *a: {})


if __name__ == "__main__":
    unittest.main()

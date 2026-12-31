import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from tryon_studio.copygen import generate_adcopy, split_features, validate_request  # noqa: E402
from tryon_studio.hashtags import build_hashtags, detect_category, extract_keywords  # noqa: E402
from tryon_studio.pricing import discount_percent, format_inr, promo_breakdown  # noqa: E402

BASE = {"product": "Banarasi Silk Saree", "price": 2499, "mrp": 4999,
        "features": "Gold zari border, Blouse piece included",
        "lang": "mix", "platform": "instagram",
        "location": "Kolhapur", "shop": "Prince Fashion Studio"}


class TestPricing(unittest.TestCase):
    def test_format_inr_indian_grouping(self):
        self.assertEqual(format_inr(799), "₹799")
        self.assertEqual(format_inr(2499), "₹2,499")
        self.assertEqual(format_inr(123456), "₹1,23,456")
        self.assertEqual(format_inr(10000000), "₹1,00,00,000")

    def test_format_inr_rejects_negative(self):
        with self.assertRaises(ValueError):
            format_inr(-5)

    def test_discount_and_promo(self):
        self.assertEqual(discount_percent(2499, 4999), 50)
        self.assertEqual(discount_percent(1000, 1000), 0)
        self.assertEqual(discount_percent(1000, None), 0)
        promo = promo_breakdown(2499, 4999)
        self.assertEqual(promo["price_display"], "₹2,499")
        self.assertEqual(promo["delivery_display"], "FREE delivery")
        self.assertEqual(promo["you_save"], "₹2,500")

    def test_promo_rejects_bad_price(self):
        with self.assertRaises(ValueError):
            promo_breakdown(0)


class TestKeywordsHashtags(unittest.TestCase):
    def test_keywords_product_first_stopwords_removed(self):
        kw = extract_keywords("Banarasi Silk Saree", "the best silk with gold zari")
        self.assertEqual(kw[:3], ["banarasi", "silk", "saree"])
        self.assertNotIn("the", kw)
        self.assertNotIn("best", kw)

    def test_detect_category(self):
        self.assertEqual(detect_category("Cotton Kurti"), "ethnic")
        self.assertEqual(detect_category("Running Sneakers"), "footwear")
        self.assertEqual(detect_category("Plain Widget"), "fashion")

    def test_hashtags_platform_caps_and_dedupe(self):
        insta = build_hashtags("Banarasi Silk Saree", "gold zari", "mix",
                               "instagram", "Kolhapur")
        whats = build_hashtags("Banarasi Silk Saree", "gold zari", "mix",
                               "whatsapp", "Kolhapur")
        self.assertLessEqual(len(insta), 15)
        self.assertLessEqual(len(whats), 5)
        self.assertTrue(all(t.startswith("#") for t in insta))
        self.assertEqual(len({t.lower() for t in insta}), len(insta))
        self.assertTrue(any("Saree" in t for t in insta))


class TestCopygen(unittest.TestCase):
    def test_split_features(self):
        self.assertEqual(split_features("a, b\nc"), ["a", "b", "c"])
        self.assertEqual(split_features([" x ", ""]), ["x"])
        self.assertEqual(split_features(None), [])

    def test_generate_mix_instagram(self):
        out = generate_adcopy(BASE)
        self.assertEqual(out["category"], "ethnic")
        self.assertIn("₹2,499", out["caption"])
        self.assertIn("50% OFF", out["caption"])
        self.assertIn("DM kara", out["caption"])
        self.assertIn("#", out["caption"])
        self.assertEqual(set(out["variants"]), {"instagram", "whatsapp"})
        self.assertIn("*", out["variants"]["whatsapp"])

    def test_generate_english_whatsapp(self):
        out = generate_adcopy({**BASE, "lang": "en", "platform": "whatsapp"})
        self.assertIn("DM to order", out["caption"])
        self.assertLessEqual(len(out["hashtags"]), 5)

    def test_validate_rejects_bad_input(self):
        for bad in [{**BASE, "product": ""}, {**BASE, "price": -1},
                    {**BASE, "price": "abc"}, {**BASE, "mrp": 100},
                    {**BASE, "lang": "fr"}, {**BASE, "platform": "tv"}]:
            with self.assertRaises(ValueError):
                validate_request(bad)

    def test_deterministic(self):
        self.assertEqual(generate_adcopy(BASE), generate_adcopy(BASE))


if __name__ == "__main__":
    unittest.main()

"""Ad-copy generation: templates + keyword extraction, EN / MR / mix.

Honest scope: this is a rule/template engine, not an LLM. It picks a
headline pattern by category, weaves in the seller's own feature phrases,
price/promo facts and a call to action, and renders platform variants
(Instagram caption vs short WhatsApp broadcast text). Deterministic for
a given input so a seller can preview, edit and reuse it.
"""
from __future__ import annotations

import re

from .hashtags import build_hashtags, detect_category, extract_keywords
from .pricing import promo_breakdown

LANGS = ("en", "mr", "mix")
PLATFORMS = ("instagram", "whatsapp")

HEADLINES = {
    "en": {
        "ethnic": "Grace that turns every head",
        "western": "Your next favourite look is here",
        "footwear": "Step out in style",
        "accessory": "The finishing touch your outfit needs",
        "fashion": "New arrival, ready to wear",
    },
    "mr": {
        "ethnic": "Paramparik look, aajchya style sobat",
        "western": "Navin look, ekdam fresh feel",
        "footwear": "Style sobat aaram pan",
        "accessory": "Outfit la perfect finishing touch",
        "fashion": "Navin collection aala ahe",
    },
}
CTA = {
    "en": "DM to order - limited stock!",
    "mr": "Order sathi DM kara - stock maryadit ahe!",
    "mix": "Order sathi DM kara, limited stock ahe!",
}
URGENCY = {
    "en": "Festive offer - grab yours before it sells out.",
    "mr": "Sana-sudicha offer - stock sampel tyapurvi ghya.",
    "mix": "Festive offer chalu ahe, stock sampel tyapurvi ghya!",
}


def _clean(text, limit: int) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()[:limit]


def split_features(features) -> list[str]:
    """Accept a comma/newline string or a list; return tidy phrases."""
    if isinstance(features, (list, tuple)):
        items = [str(f) for f in features]
    else:
        items = re.split(r"[,\n;•·]+", str(features or ""))
    return [_clean(i, 80) for i in items if _clean(i, 80)][:6]


def validate_request(payload: dict) -> dict:
    """Validate/normalise an /api/adcopy payload or raise ValueError."""
    if not isinstance(payload, dict):
        raise ValueError("JSON object expected")
    product = _clean(payload.get("product"), 120)
    if len(product) < 3:
        raise ValueError("product is required (min 3 characters)")
    try:
        price = float(payload.get("price"))
    except (TypeError, ValueError):
        raise ValueError("price must be a number") from None
    if price <= 0 or price > 10_000_000:
        raise ValueError("price must be between 1 and 10000000")
    mrp = payload.get("mrp")
    if mrp not in (None, ""):
        try:
            mrp = float(mrp)
        except (TypeError, ValueError):
            raise ValueError("mrp must be a number") from None
        if mrp < price:
            raise ValueError("mrp must be >= price")
    else:
        mrp = None
    lang = str(payload.get("lang") or "mix").lower()
    if lang not in LANGS:
        raise ValueError(f"lang must be one of {LANGS}")
    platform = str(payload.get("platform") or "instagram").lower()
    if platform not in PLATFORMS:
        raise ValueError(f"platform must be one of {PLATFORMS}")
    delivery = payload.get("delivery_fee") or 0
    try:
        delivery = float(delivery)
    except (TypeError, ValueError):
        raise ValueError("delivery_fee must be a number") from None
    if delivery < 0:
        raise ValueError("delivery_fee must not be negative")
    return {
        "product": product, "price": price, "mrp": mrp, "lang": lang,
        "platform": platform, "delivery_fee": delivery,
        "features": split_features(payload.get("features")),
        "location": _clean(payload.get("location"), 60),
        "shop": _clean(payload.get("shop"), 80),
    }


def _headline(category: str, lang: str) -> str:
    bank = HEADLINES["mr" if lang in ("mr", "mix") else "en"]
    return bank.get(category, bank["fashion"])


def generate_adcopy(payload: dict) -> dict:
    """Generate headline, body, platform variants and hashtags."""
    req = validate_request(payload)
    feature_text = ", ".join(req["features"])
    category = detect_category(req["product"], feature_text)
    keywords = extract_keywords(req["product"], feature_text)
    promo = promo_breakdown(req["price"], req["mrp"], req["delivery_fee"])
    headline = _headline(category, req["lang"])
    price_line = promo["price_display"]
    if promo["discount_percent"]:
        price_line += (f" (MRP {promo['mrp_display']}, "
                       f"{promo['discount_percent']}% OFF, "
                       f"save {promo['you_save']})")
    price_line += f" | {promo['delivery_display']}"
    bullets = "\n".join(f"✓ {f}" for f in req["features"]) or \
        "✓ " + ("Premium fabric, perfect fitting"
                 if req["lang"] == "en" else "Changla kapad, perfect fitting")
    shop_line = f"\n— {req['shop']}" if req["shop"] else ""
    if req["location"]:
        shop_line += f", {req['location']}"
    instagram = (
        f"{headline} ✨\n{req['product']}\n\n{bullets}\n\n"
        f"💰 {price_line}\n{URGENCY[req['lang']]}\n{CTA[req['lang']]}"
        f"{shop_line}")
    whatsapp = (
        f"*{headline}*\n{req['product']}\n{bullets}\n"
        f"Price: *{price_line}*\n{CTA[req['lang']]}{shop_line}")
    hashtags = build_hashtags(req["product"], feature_text, req["lang"],
                              req["platform"], req["location"])
    selected = instagram if req["platform"] == "instagram" else whatsapp
    return {
        "product": req["product"], "category": category,
        "keywords": keywords, "headline": headline,
        "lang": req["lang"], "platform": req["platform"],
        "promo": promo, "hashtags": hashtags,
        "caption": selected + "\n\n" + " ".join(hashtags),
        "variants": {"instagram": instagram + "\n\n" + " ".join(
            build_hashtags(req["product"], feature_text, req["lang"],
                           "instagram", req["location"])),
                     "whatsapp": whatsapp},
        "engine": "template+keyword (no LLM call)",
    }

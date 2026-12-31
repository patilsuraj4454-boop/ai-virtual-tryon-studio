"""Keyword extraction and hashtag generation.

Deliberately transparent: stop-word removal + frequency ranking over the
product name and feature text, then category/location tag banks. No LLM,
no network - every tag can be traced back to an input word or a bank entry.
"""
from __future__ import annotations

import re
from collections import Counter

STOP_WORDS = {
    "the", "a", "an", "and", "or", "for", "with", "of", "to", "in", "on",
    "is", "are", "this", "that", "it", "its", "you", "your", "our", "we",
    "all", "any", "very", "more", "most", "new", "best", "premium",
    "quality", "good", "great", "perfect", "ideal", "made", "from",
    "ani", "ahe", "aahe", "sathi", "khup", "chan", "navin",
}

# Category detection: keyword fragments -> (category, extra tags)
CATEGORIES = {
    "saree": ("ethnic", ["SareeLove", "EthnicWear", "TraditionalLook"]),
    "kurti": ("ethnic", ["KurtiStyle", "EthnicWear", "DesiLook"]),
    "kurta": ("ethnic", ["KurtaStyle", "EthnicWear", "DesiLook"]),
    "lehenga": ("ethnic", ["LehengaLove", "WeddingSeason", "EthnicWear"]),
    "dress": ("western", ["DressOfTheDay", "OOTD", "FashionDaily"]),
    "shirt": ("western", ["ShirtStyle", "MensFashion", "OOTD"]),
    "tshirt": ("western", ["TshirtStyle", "CasualWear", "StreetStyle"]),
    "jeans": ("western", ["DenimStyle", "CasualWear", "OOTD"]),
    "jacket": ("western", ["JacketSeason", "WinterStyle", "OOTD"]),
    "shoes": ("footwear", ["ShoeLove", "SneakerHead", "Footwear"]),
    "sneaker": ("footwear", ["SneakerHead", "ShoeLove", "StreetStyle"]),
    "bag": ("accessory", ["BagLove", "AccessoryOfTheDay", "StyleEssentials"]),
    "watch": ("accessory", ["WatchStyle", "AccessoryOfTheDay"]),
    "jewellery": ("accessory", ["JewelleryLove", "TraditionalLook"]),
    "jewelry": ("accessory", ["JewelleryLove", "TraditionalLook"]),
}

BASE_TAGS = ["ShopLocal", "SmallBusinessIndia", "FashionSale", "NewArrival"]
MARATHI_TAGS = ["MarathiFashion", "KolhapurShopping", "MaharashtraStyle"]
PLATFORM_LIMITS = {"instagram": 15, "whatsapp": 5, "generic": 10}


def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric tokens, length >= 3."""
    return [t for t in re.findall(r"[a-z0-9]+", (text or "").lower())
            if len(t) >= 3]


def extract_keywords(product: str, features: str = "",
                     limit: int = 8) -> list[str]:
    """Rank meaningful words: product words first, then feature frequency."""
    ordered: list[str] = []
    for tok in tokenize(product):
        if tok not in STOP_WORDS and tok not in ordered:
            ordered.append(tok)
    counts = Counter(t for t in tokenize(features) if t not in STOP_WORDS)
    for tok, _ in counts.most_common():
        if tok not in ordered:
            ordered.append(tok)
    return ordered[:limit]


def detect_category(product: str, features: str = "") -> str:
    text = f"{product} {features}".lower().replace("-", "").replace(" ", "")
    for fragment, (category, _tags) in CATEGORIES.items():
        if fragment in text:
            return category
    return "fashion"


def _camel(words: list[str]) -> str:
    return "".join(w.capitalize() for w in words if w)


def build_hashtags(product: str, features: str = "", lang: str = "en",
                   platform: str = "instagram",
                   location: str = "") -> list[str]:
    """Build a de-duplicated hashtag list capped for the platform."""
    keywords = extract_keywords(product, features)
    tags: list[str] = []

    def add(tag: str) -> None:
        clean = re.sub(r"[^A-Za-z0-9]", "", tag)
        if clean and clean.lower() not in {t.lower() for t in tags}:
            tags.append(clean)

    if keywords:
        add(_camel(keywords[:3]))          # e.g. BanarasiSilkSaree
        add(_camel(keywords[:2]))
    for kw in keywords[:4]:
        add(kw.capitalize())
    text = f"{product} {features}".lower().replace("-", "").replace(" ", "")
    for fragment, (_cat, extra) in CATEGORIES.items():
        if fragment in text:
            for tag in extra:
                add(tag)
            break
    if location:
        add(_camel(tokenize(location)) + "Shopping")
    if lang in ("mr", "mix"):
        for tag in MARATHI_TAGS:
            add(tag)
    for tag in BASE_TAGS:
        add(tag)
    limit = PLATFORM_LIMITS.get(platform, PLATFORM_LIMITS["generic"])
    return ["#" + t for t in tags[:limit]]

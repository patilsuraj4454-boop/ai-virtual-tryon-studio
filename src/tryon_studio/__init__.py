"""Virtual try-on studio: ad-copy, hashtag and promo logic (stdlib only)."""
from .copygen import generate_adcopy, validate_request
from .hashtags import build_hashtags, extract_keywords
from .pricing import format_inr, promo_breakdown
from .providers import status as provider_status

__all__ = ["generate_adcopy", "validate_request", "build_hashtags",
           "extract_keywords", "format_inr", "promo_breakdown", "provider_status"]
__version__ = "0.1.0"

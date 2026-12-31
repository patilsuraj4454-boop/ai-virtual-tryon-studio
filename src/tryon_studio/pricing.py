"""Price formatting and promo arithmetic (Indian numbering, discounts)."""
from __future__ import annotations


def format_inr(amount: float) -> str:
    """Format rupees with Indian digit grouping: 123456 -> ₹1,23,456."""
    if amount is None:
        raise ValueError("amount is required")
    value = float(amount)
    if value < 0:
        raise ValueError("amount must not be negative")
    whole = int(round(value))
    digits = str(whole)
    if len(digits) <= 3:
        grouped = digits
    else:
        head, tail = digits[:-3], digits[-3:]
        parts = []
        while len(head) > 2:
            parts.insert(0, head[-2:])
            head = head[:-2]
        if head:
            parts.insert(0, head)
        grouped = ",".join(parts + [tail])
    return "₹" + grouped


def discount_percent(price: float, mrp: float | None) -> int:
    """Whole-percent discount of price vs MRP; 0 when not meaningful."""
    if not mrp or float(mrp) <= float(price) or float(mrp) <= 0:
        return 0
    return int(round((float(mrp) - float(price)) / float(mrp) * 100))


def promo_breakdown(price: float, mrp: float | None = None,
                    delivery_fee: float = 0) -> dict:
    """Return display-ready price fields for ad copy and the dashboard."""
    price = float(price)
    if price <= 0:
        raise ValueError("price must be positive")
    delivery_fee = float(delivery_fee or 0)
    if delivery_fee < 0:
        raise ValueError("delivery_fee must not be negative")
    pct = discount_percent(price, mrp)
    return {
        "price": price,
        "price_display": format_inr(price),
        "mrp": float(mrp) if mrp else None,
        "mrp_display": format_inr(mrp) if mrp else None,
        "discount_percent": pct,
        "you_save": format_inr(float(mrp) - price) if pct else None,
        "delivery_fee": delivery_fee,
        "delivery_display": "FREE delivery" if delivery_fee == 0
                            else f"+ {format_inr(delivery_fee)} delivery",
        "total_display": format_inr(price + delivery_fee),
        "emi_hint": format_inr(price / 6) + "/month x 6 (indicative)"
                    if price >= 3000 else None,
    }

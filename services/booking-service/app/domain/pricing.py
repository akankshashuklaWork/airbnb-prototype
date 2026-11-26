"""BR-04: the price of a stay, taken from the property at processing time (never from the client).

    subtotal    = nights x nightly_price
    service_fee = round(0.10 x subtotal, 2)          # half-up, like money, not Python's banker's round()
    total       = subtotal + cleaning_fee + service_fee
"""
from __future__ import annotations

from decimal import ROUND_HALF_UP, Decimal
from typing import Any

CENT = Decimal("0.01")
SERVICE_FEE_RATE = Decimal("0.10")


def price_breakdown(nights: int, nightly_price: Decimal, cleaning_fee: Decimal) -> dict[str, Any]:
    subtotal = (nights * nightly_price).quantize(CENT, ROUND_HALF_UP)
    service_fee = (SERVICE_FEE_RATE * subtotal).quantize(CENT, ROUND_HALF_UP)
    total = subtotal + cleaning_fee.quantize(CENT, ROUND_HALF_UP) + service_fee
    return {
        "nights": nights,
        "nightly_price": float(nightly_price.quantize(CENT, ROUND_HALF_UP)),
        "subtotal": float(subtotal),
        "cleaning_fee": float(cleaning_fee.quantize(CENT, ROUND_HALF_UP)),
        "service_fee": float(service_fee),
        "total": float(total),
        "currency": "USD",
    }

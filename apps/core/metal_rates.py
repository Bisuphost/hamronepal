"""Gold/silver rate math and FENEGOSIDA rateType parsing. Pure, Django-free:
no DB or network access here, so it can be unit tested directly against
plain data.
"""

import datetime as dt
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

GOLD = "gold"
SILVER = "silver"

GRAM = "gram"
TOLA = "tola"
TEN_GRAM = "10g"

STALE_AFTER_DAYS = 3

# A tola is traditionally ~11.664g; this constant is cross-checked against
# FENEGOSIDA's own per-tola vs per-10g rates in the fetch command (see
# apps/core/fenegosida_client.py) rather than assumed.
TOLA_GRAMS = Decimal("11.6638")

AMOUNT_QUANTIZE = Decimal("0.01")
PCT_QUANTIZE = Decimal("0.01")

MISSING_VALUE_THRESHOLD = Decimal("1")

# FENEGOSIDA's rateType (Nepali text) -> (metal, grade, unit). Any rateType
# not in this map is unknown and ignored, per the task's explicit rule.
RATE_TYPE_MAP = {
    "छापावाल सुन (१० ग्राम)": (GOLD, "hallmark", "g10"),
    "छापावाल सुन (१ तोला)": (GOLD, "hallmark", "tola"),
    "असली चाँदी दर (१० ग्राम)": (SILVER, "fine", "g10"),
    "असली चाँदी दर (१ तोला)": (SILVER, "fine", "tola"),
}


def parse_rate_type(rate_type, value):
    """Map one FENEGOSIDA row to (metal, grade, unit), or None if the
    rateType is unrecognised or the value is a missing-data placeholder
    (FENEGOSIDA returns 1.00 for rows it hasn't published, e.g. tejabi gold).
    """
    mapped = RATE_TYPE_MAP.get((rate_type or "").strip())
    if mapped is None:
        return None
    if value is None:
        return None
    try:
        decimal_value = Decimal(str(value))
    except (TypeError, ValueError):
        return None
    if decimal_value <= MISSING_VALUE_THRESHOLD:
        return None
    return mapped


@dataclass
class MetalPriceRate:
    """One metal/grade's rate on one date, both units, with yesterday's
    values for computing day-over-day change."""

    metal: str
    grade: str
    price_tola: Decimal
    price_g10: Decimal
    rate_date: dt.date
    prev_price_tola: Decimal | None = None
    prev_price_g10: Decimal | None = None


@dataclass
class ChangeResult:
    abs_change: Decimal
    pct_change: Decimal
    direction: str  # "up" | "down" | "flat"


def compute_change(today, yesterday):
    """Day-over-day change, or None if there's nothing to compare against."""
    if today is None or yesterday is None or yesterday == 0:
        return None
    diff = today - yesterday
    pct = (abs(diff) / yesterday * 100).quantize(PCT_QUANTIZE, rounding=ROUND_HALF_UP)
    direction = "up" if diff > 0 else "down" if diff < 0 else "flat"
    return ChangeResult(abs_change=abs(diff), pct_change=pct, direction=direction)


def price_for_weight(rate, weight, unit):
    """The NPR value of `weight` (in `unit`) of `rate`'s metal/grade, at
    today's price. unit is one of GRAM, TOLA, TEN_GRAM.
    """
    if weight < 0:
        raise ValueError("weight must not be negative")

    if unit == GRAM:
        value = rate.price_g10 / 10 * weight
    elif unit == TOLA:
        value = rate.price_tola * weight
    elif unit == TEN_GRAM:
        value = rate.price_g10 * weight
    else:
        raise ValueError(f"Unknown unit: {unit!r}")

    return value.quantize(AMOUNT_QUANTIZE, rounding=ROUND_HALF_UP)


def is_stale(rate_date, as_of, threshold_days=STALE_AFTER_DAYS):
    return (as_of - rate_date).days > threshold_days


def sparkline_points(values, width=100, height=40, padding=4):
    """Map a list of numeric values (oldest first) to (x, y) coordinates for
    an SVG polyline, scaled to fit width x height. Returns [] for fewer than
    2 values, since there's nothing to draw a line between.
    """
    if len(values) < 2:
        return []
    numeric = [float(v) for v in values]
    lo, hi = min(numeric), max(numeric)
    span = hi - lo or 1
    n = len(numeric)
    points = []
    for i, v in enumerate(numeric):
        x = padding + (width - 2 * padding) * i / (n - 1)
        y = padding + (height - 2 * padding) * (1 - (v - lo) / span)
        points.append((round(x, 2), round(y, 2)))
    return points

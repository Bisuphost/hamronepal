"""Currency conversion. Pure, Django-free: no DB or network access here,
so it can be unit tested directly against plain data.
"""

import datetime as dt
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

TO_NPR = "to_npr"
FROM_NPR = "from_npr"

STALE_AFTER_DAYS = 4

AMOUNT_QUANTIZE = Decimal("0.01")
RATE_QUANTIZE = Decimal("0.0001")


class ConversionError(Exception):
    pass


@dataclass
class Rate:
    """One currency's published buy/sell rate for a single date.

    buy/sell are NPR per `unit` units of the foreign currency (e.g. unit=100
    for INR means buy/sell are NPR per 100 Indian Rupees).
    """

    iso3: str
    name: str
    unit: int
    buy: Decimal
    sell: Decimal
    rate_date: dt.date


@dataclass
class ConversionResult:
    amount: Decimal
    direction: str
    result: Decimal
    rate: Rate


def parse_amount(raw):
    """Parse a user-supplied amount string into a Decimal, or None if invalid."""
    if raw is None:
        return None
    raw = raw.strip()
    if not raw:
        return None
    try:
        amount = Decimal(raw)
    except InvalidOperation:
        return None
    if not amount.is_finite():
        return None
    return amount


def convert(amount, rate, direction):
    """Convert `amount` using `rate`, in the given direction.

    to_npr: foreign currency -> NPR, using the buy rate.
    from_npr: NPR -> foreign currency, using the sell rate.
    """
    if amount < 0:
        raise ConversionError("Amount must not be negative.")

    if direction == TO_NPR:
        result = (amount * rate.buy / rate.unit).quantize(AMOUNT_QUANTIZE, rounding=ROUND_HALF_UP)
    elif direction == FROM_NPR:
        if rate.sell == 0:
            raise ConversionError("This currency has no sell rate published.")
        result = (amount * rate.unit / rate.sell).quantize(AMOUNT_QUANTIZE, rounding=ROUND_HALF_UP)
    else:
        raise ConversionError(f"Unknown direction: {direction!r}")

    return ConversionResult(amount=amount, direction=direction, result=result, rate=rate)


def is_stale(rate_date, as_of, threshold_days=STALE_AFTER_DAYS):
    return (as_of - rate_date).days > threshold_days

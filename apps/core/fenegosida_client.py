"""Fetches gold/silver rates from FENEGOSIDA's own (undocumented but public)
dashboard API and stores them. Called from the `fetch_fenegosida_rates`
management command (3x daily, via cron) and, as a lazy fallback, from the
gold/silver price view when stored data is more than 6 hours old. The
browser never talks to FENEGOSIDA; every page read comes from our own DB.
"""

import datetime as dt
import logging
from decimal import Decimal

import requests
from django.core.cache import cache
from django.utils import timezone

from . import metal_rates
from .models import MetalRate

logger = logging.getLogger(__name__)

TODAY_URL = "https://api.fenegosida.org/api/website/v1/Dashboard/today"
WEEKLY_URL = "https://api.fenegosida.org/api/website/v1/Dashboard/WeeklyChartRate"
USER_AGENT = "HamroNepal/1.0 (+https://hamronepal.com)"

REQUEST_TIMEOUT_SECONDS = 10
MAX_RETRIES = 2

REFRESH_LOCK_KEY = "fenegosida_rates_refresh_lock"
REFRESH_LOCK_SECONDS = 120
STALE_AFTER = dt.timedelta(hours=6)

MONTH_ABBR = {
    "Jan": 1, "Feb": 2, "Mar": 3, "Apr": 4, "May": 5, "Jun": 6,
    "Jul": 7, "Aug": 8, "Sep": 9, "Oct": 10, "Nov": 11, "Dec": 12,
}


def _request(url, params=None):
    headers = {"User-Agent": USER_AGENT}
    last_error = None
    for attempt in range(1 + MAX_RETRIES):
        try:
            response = requests.get(url, params=params, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            logger.warning("FENEGOSIDA request to %s failed (attempt %s/%s): %s", url, attempt + 1, MAX_RETRIES + 1, exc)
    raise RuntimeError(f"FENEGOSIDA request to {url} failed after {MAX_RETRIES + 1} attempts: {last_error}")


def fetch_today():
    return _request(TODAY_URL)


def fetch_weekly():
    return _request(WEEKLY_URL, params={"weekmonthyear": 7})


def store_today_entries(entries):
    """Upsert MetalRate rows from the /Dashboard/today payload.

    FENEGOSIDA's own `todayDate` field on this endpoint is the last time the
    rate was *changed*, not the calendar date - when a rate holds steady it
    can lag a day behind what the weekly endpoint already calls "today" for
    the same price (observed live: /today said 2026-12-18 while the weekly
    series' last day was already 2026-12-19, both at the same price). Since
    this endpoint represents "the rate as of right now" by definition, we
    bucket it under our own server's current Nepal-local date instead of
    trusting that field, so it always lines up with the weekly history.
    """
    rate_date = timezone.localdate()
    by_key = {}
    for entry in entries:
        mapped = metal_rates.parse_rate_type(entry.get("rateType"), entry.get("todayBaseRatePerGram"))
        if mapped is None:
            continue
        metal, grade, unit = mapped

        prev_raw = entry.get("yestardayBaseRatePerGram")
        prev_price = None
        if prev_raw is not None:
            try:
                prev_decimal = Decimal(str(prev_raw))
                if prev_decimal > metal_rates.MISSING_VALUE_THRESHOLD:
                    prev_price = prev_decimal
            except (TypeError, ValueError):
                prev_price = None

        by_key[(metal, grade, unit)] = {
            "price": Decimal(str(entry["todayBaseRatePerGram"])),
            "prev_price": prev_price,
            "rate_date": rate_date,
        }

    stored = 0
    for (metal, grade, unit), values in by_key.items():
        MetalRate.objects.update_or_create(
            metal=metal, grade=grade, unit=unit, rate_date=values["rate_date"],
            defaults={"price": values["price"], "prev_price": values["prev_price"]},
        )
        stored += 1
    return stored


def store_weekly_entries(gold_data, silver_data):
    """Upsert history rows from /Dashboard/WeeklyChartRate. Only fills in
    price (not prev_price, which /today already sets for the latest date);
    never overwrites an existing row's prev_price with None.
    """
    stored = 0
    for metal, grade, series in ((metal_rates.GOLD, "hallmark", gold_data), (metal_rates.SILVER, "fine", silver_data)):
        for day in series:
            try:
                month = MONTH_ABBR[day["month"]]
                rate_date = dt.date(int(day["year"]), month, int(day["date"]))
            except (KeyError, ValueError):
                logger.warning("Skipping weekly row with unparseable date: %r", day)
                continue

            for unit, value in (("g10", day.get("gm")), ("tola", day.get("tola"))):
                if value is None:
                    continue
                try:
                    decimal_value = Decimal(str(value))
                except (TypeError, ValueError):
                    continue
                if decimal_value <= metal_rates.MISSING_VALUE_THRESHOLD:
                    continue
                _, created = MetalRate.objects.update_or_create(
                    metal=metal, grade=grade, unit=unit, rate_date=rate_date,
                    defaults={"price": decimal_value},
                )
                stored += 1
    return stored


def fetch_and_store_recent():
    """Fetch and store both endpoints. Returns (ok, stored_count, error).
    Never raises: a network/API failure just means stored data is untouched
    and the caller gets ok=False.
    """
    try:
        today_entries = fetch_today()
        weekly = fetch_weekly()
    except Exception as exc:  # noqa: BLE001 - this is the single catch-all boundary
        logger.error("fetch_and_store_recent (fenegosida) failed: %s", exc)
        return False, 0, str(exc)

    stored = store_today_entries(today_entries)
    stored += store_weekly_entries(weekly.get("goldData", []), weekly.get("silverData", []))
    return True, stored, None


def get_latest_rate_date():
    return MetalRate.objects.order_by("-rate_date").values_list("rate_date", flat=True).first()


def get_latest_fetched_at():
    return MetalRate.objects.order_by("-fetched_at").values_list("fetched_at", flat=True).first()


def get_rate(metal, grade="hallmark"):
    """The latest MetalPriceRate for one metal/grade, or None if we don't
    have both units (g10 and tola) for the latest date.
    """
    latest_date = get_latest_rate_date()
    if latest_date is None:
        return None

    rows = {
        row.unit: row
        for row in MetalRate.objects.filter(metal=metal, grade=grade, rate_date=latest_date)
    }
    tola_row = rows.get("tola")
    g10_row = rows.get("g10")
    if tola_row is None or g10_row is None:
        return None

    return metal_rates.MetalPriceRate(
        metal=metal,
        grade=grade,
        price_tola=tola_row.price,
        price_g10=g10_row.price,
        rate_date=latest_date,
        prev_price_tola=tola_row.prev_price,
        prev_price_g10=g10_row.prev_price,
    )


def get_week_history(metal, grade="hallmark", unit="tola", days=7):
    """The last `days` distinct rate_dates' prices for one metal/grade/unit,
    oldest first.
    """
    rows = (
        MetalRate.objects.filter(metal=metal, grade=grade, unit=unit)
        .order_by("-rate_date")[:days]
    )
    return list(reversed(rows))


def ensure_fresh():
    """If the newest fetch is more than 6 hours old, try to refresh - guarded
    by a cache lock so concurrent requests don't all fetch at once. Best
    effort: failures are logged and swallowed, never raised to the view.
    """
    latest_fetched_at = get_latest_fetched_at()
    now = timezone.now()
    if latest_fetched_at is not None and now - latest_fetched_at <= STALE_AFTER:
        return

    if not cache.add(REFRESH_LOCK_KEY, True, timeout=REFRESH_LOCK_SECONDS):
        return

    try:
        fetch_and_store_recent()
    except Exception:  # noqa: BLE001 - lazy refresh must never break the page
        logger.exception("Lazy FENEGOSIDA refresh failed")

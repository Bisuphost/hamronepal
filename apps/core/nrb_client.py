"""Fetches official forex rates from the Nepal Rastra Bank API and stores them.

Called from the `fetch_nrb_rates` management command (daily, via cron/systemd
timer) and, as a lazy fallback, from the currency converter view when the
stored data is more than a day old. The browser never talks to the NRB; every
page read comes from our own DB.
"""

import datetime as dt
import logging

import requests
from django.core.cache import cache
from django.utils import timezone

from . import currency
from .models import ExchangeRate

logger = logging.getLogger(__name__)

NRB_API_URL = "https://www.nrb.org.np/api/forex/v1/rates"
REQUEST_TIMEOUT_SECONDS = 10
MAX_RETRIES = 2
DEFAULT_LOOKBACK_DAYS = 7

REFRESH_LOCK_KEY = "nrb_rates_refresh_lock"
REFRESH_LOCK_SECONDS = 120
STALE_AFTER = dt.timedelta(hours=24)


def _request_page(from_date, to_date, page, per_page=100):
    params = {"from": from_date.isoformat(), "to": to_date.isoformat(), "page": page, "per_page": per_page}
    last_error = None
    for attempt in range(1 + MAX_RETRIES):
        try:
            response = requests.get(NRB_API_URL, params=params, timeout=REQUEST_TIMEOUT_SECONDS)
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            logger.warning("NRB forex request failed (attempt %s/%s): %s", attempt + 1, MAX_RETRIES + 1, exc)
    raise RuntimeError(f"NRB forex request failed after {MAX_RETRIES + 1} attempts: {last_error}")


def fetch_recent_rates(days=DEFAULT_LOOKBACK_DAYS):
    """Fetch the last `days` days of rates from NRB, across pages. Returns the
    list of {date, rates: [...]} payload entries. Raises on failure; callers
    decide whether to swallow it so stored data is never wiped on a bad fetch.
    """
    to_date = timezone.localdate()
    from_date = to_date - dt.timedelta(days=days)

    entries = []
    page = 1
    while True:
        data = _request_page(from_date, to_date, page)
        payload = data.get("data", {}).get("payload", [])
        entries.extend(payload)

        pagination = data.get("pagination", {})
        total_pages = pagination.get("pages", 1)
        if page >= total_pages:
            break
        page += 1

    return entries


def store_rate_entries(entries):
    """Upsert ExchangeRate rows from parsed NRB payload entries. Never deletes
    existing rows, so a partial/odd response only ever adds or refreshes data.
    """
    stored = 0
    for entry in entries:
        rate_date_raw = entry.get("date")
        if not rate_date_raw:
            continue
        try:
            rate_date = dt.date.fromisoformat(rate_date_raw)
        except ValueError:
            logger.warning("Skipping NRB entry with unparseable date: %r", rate_date_raw)
            continue

        for rate in entry.get("rates", []):
            currency = rate.get("currency", {})
            iso3 = currency.get("iso3")
            buy = rate.get("buy")
            sell = rate.get("sell")
            if not iso3 or buy is None or sell is None:
                continue
            try:
                ExchangeRate.objects.update_or_create(
                    iso3=iso3,
                    rate_date=rate_date,
                    defaults={
                        "name": currency.get("name", iso3),
                        "unit": currency.get("unit") or 1,
                        "buy": buy,
                        "sell": sell,
                    },
                )
                stored += 1
            except (TypeError, ValueError) as exc:
                logger.warning("Skipping unparseable NRB rate for %s on %s: %s", iso3, rate_date, exc)

    return stored


def fetch_and_store_recent(days=DEFAULT_LOOKBACK_DAYS):
    """Fetch and store the last `days` days of rates. Returns (ok, stored_count,
    error). Never raises: a network/API failure just means stored data is
    untouched and the caller gets ok=False.
    """
    try:
        entries = fetch_recent_rates(days=days)
    except Exception as exc:  # noqa: BLE001 - this is the single catch-all boundary
        logger.error("fetch_and_store_recent failed: %s", exc)
        return False, 0, str(exc)

    stored = store_rate_entries(entries)
    return True, stored, None


def get_latest_rate_date():
    return ExchangeRate.objects.order_by("-rate_date").values_list("rate_date", flat=True).first()


def _to_rate(row):
    return currency.Rate(
        iso3=row.iso3,
        name=row.name,
        unit=row.unit,
        buy=row.buy,
        sell=row.sell,
        rate_date=row.rate_date,
    )


def get_latest_rates():
    """All currencies' rates for the latest stored date, as {iso3: Rate}."""
    latest_date = get_latest_rate_date()
    if latest_date is None:
        return {}
    rows = ExchangeRate.objects.filter(rate_date=latest_date)
    return {row.iso3: _to_rate(row) for row in rows}


def get_rate(iso3):
    """The latest rate for one currency, or None if we don't carry it."""
    return get_latest_rates().get(iso3)


def ensure_fresh():
    """If the newest stored rate is more than a day old, try to refresh it -
    guarded by a cache lock so concurrent requests don't all fetch at once.
    Best-effort: failures are logged and swallowed, never raised to the view.
    """
    latest_date = get_latest_rate_date()
    today = timezone.localdate()
    if latest_date is not None and latest_date >= today:
        return

    if not cache.add(REFRESH_LOCK_KEY, True, timeout=REFRESH_LOCK_SECONDS):
        return

    try:
        fetch_and_store_recent()
    except Exception:  # noqa: BLE001 - lazy refresh must never break the page
        logger.exception("Lazy NRB refresh failed")

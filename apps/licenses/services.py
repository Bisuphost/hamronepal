import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass

from django.core.cache import cache
from django.utils.dateparse import parse_datetime

from .models import LicenseWatch

API_BASE_URL = "https://license-checker.acharyanischal.com.np/api/license"
META_URL = "https://license-checker.acharyanischal.com.np/api/meta"
REQUEST_TIMEOUT_SECONDS = 10
META_CACHE_KEY = "licenses:api_meta"
META_CACHE_SECONDS = 15 * 60

NEPAL_DIGITS_TO_ASCII = {
    "०": "0", "१": "1", "२": "2", "३": "3", "४": "4",
    "५": "5", "६": "6", "७": "7", "८": "8", "९": "9",
}

LICENSE_NUMBER_PATTERN = re.compile(r"^[0-9]{2}-[0-9]{2}-[0-9]{8}$")


def devanagari_to_ascii_digits(value):
    if not value:
        return ""
    return "".join(NEPAL_DIGITS_TO_ASCII.get(char, char) for char in value)


def validate_license_number(value):
    if not value:
        return False
    return bool(LICENSE_NUMBER_PATTERN.match(devanagari_to_ascii_digits(value).strip()))


def format_license_number(value):
    if not value:
        return ""
    digits = re.sub(r"\D", "", devanagari_to_ascii_digits(value))[:12]
    if len(digits) > 4:
        return f"{digits[:2]}-{digits[2:4]}-{digits[4:]}"
    if len(digits) > 2:
        return f"{digits[:2]}-{digits[2:]}"
    return digits


@dataclass
class LicenseCheckResult:
    ok: bool
    is_ready: bool
    data: dict | None
    error: str = ""


def check_license(license_number):
    normalized = devanagari_to_ascii_digits(license_number or "").strip().upper()
    if not validate_license_number(normalized):
        return LicenseCheckResult(
            ok=False,
            is_ready=False,
            data=None,
            error="Invalid license number format. Expected XX-XX-XXXXXXXX (e.g. 01-01-12345678).",
        )

    url = f"{API_BASE_URL}?{urllib.parse.urlencode({'number': normalized})}"
    request = urllib.request.Request(url, headers={"Accept": "application/json"})

    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        try:
            payload = json.loads(exc.read().decode("utf-8"))
        except (ValueError, json.JSONDecodeError):
            payload = {}
        return LicenseCheckResult(
            ok=False,
            is_ready=False,
            data=None,
            error=payload.get("error") or f"Request failed with status {exc.code}.",
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError):
        return LicenseCheckResult(
            ok=False,
            is_ready=False,
            data=None,
            error="Could not reach the license lookup service. Please try again shortly.",
        )

    data = payload.get("data")
    return LicenseCheckResult(ok=True, is_ready=bool(data), data=data)


def get_meta():
    cached = cache.get(META_CACHE_KEY)
    if cached is not None:
        return cached

    request = urllib.request.Request(META_URL, headers={"Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT_SECONDS) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None

    data = payload.get("data") or {}
    meta = {
        "last_updated": parse_datetime(data["lastUpdated"]) if data.get("lastUpdated") else None,
        "next_scheduled_run": parse_datetime(data["nextScheduledRun"]) if data.get("nextScheduledRun") else None,
        "total_records": data.get("totalRecords"),
    }
    cache.set(META_CACHE_KEY, meta, META_CACHE_SECONDS)
    return meta


def get_active_watches(user):
    return LicenseWatch.objects.filter(user=user, is_active=True)


def is_watching(user, license_number):
    return get_active_watches(user).filter(license_number=license_number).exists()

"""BS <-> AD date conversion.

All calendar arithmetic (month lengths, which years are "longer", the AD<->BS
offset) comes from the `nepali-datetime` package, pinned in
requirements/base.txt, via its public API only (date(), to_datetime_date(),
from_datetime_date(), weekday()). None of that is hand-written or recalled
here - the one thing this module deliberately hard-codes is calendar *labels*
(month/weekday names), which are fixed strings with no computation involved.
"""
import datetime as dt
from dataclasses import dataclass

import nepali_datetime
from django.utils.translation import get_language
from django.utils.translation import gettext as _

MIN_BS_YEAR = nepali_datetime.MINYEAR
MAX_BS_YEAR = nepali_datetime.MAXYEAR
MIN_AD_DATE = nepali_datetime.date(MIN_BS_YEAR, 1, 1).to_datetime_date()
MAX_AD_DATE = nepali_datetime.date(MAX_BS_YEAR, 12, 30).to_datetime_date()

BS_MONTH_NAMES_EN = [
    "Baishakh", "Jestha", "Asar", "Shrawan", "Bhadau", "Aswin",
    "Kartik", "Mangsir", "Poush", "Magh", "Falgun", "Chaitra",
]
BS_MONTH_NAMES_NP = [
    "वैशाख", "जेष्ठ", "असार", "श्रावण", "भदौ", "आश्विन",
    "कार्तिक", "मंसिर", "पौष", "माघ", "फाल्गुण", "चैत्र",
]
WEEKDAY_NAMES_EN = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
WEEKDAY_NAMES_NP = ["सोमबार", "मंगलबार", "बुधवार", "बिहिबार", "शुक्रबार", "शनिबार", "आइतबार"]

# Gregorian month names in Nepali are plain language labels, not calendar
# arithmetic, so they need no library/source verification the way BS month
# lengths do.
AD_MONTH_NAMES_NP = [
    "जनवरी", "फेब्रुअरी", "मार्च", "अप्रिल", "मे", "जुन",
    "जुलाई", "अगस्ट", "सेप्टेम्बर", "अक्टोबर", "नोभेम्बर", "डिसेम्बर",
]


_ASCII_TO_NEPALI_DIGITS = str.maketrans("0123456789", "०१२३४५६७८९")


def to_nepali_numerals(value):
    return str(value).translate(_ASCII_TO_NEPALI_DIGITS)


class DateConversionError(ValueError):
    pass


@dataclass
class ConvertedDate:
    bs_year: int
    bs_month: int
    bs_day: int
    bs_month_name_en: str
    bs_month_name_np: str
    ad_date: dt.date
    weekday_en: str
    weekday_np: str
    ad_month_name_np: str


def _bs_month_name(month):
    names = BS_MONTH_NAMES_NP if get_language() == "np" else BS_MONTH_NAMES_EN
    return names[month - 1]


def _range_message():
    return _("Supported range: BS %(min_bs)s-01-01 to %(max_bs)s-12-30 / AD %(min_ad)s to %(max_ad)s") % {
        "min_bs": MIN_BS_YEAR,
        "max_bs": MAX_BS_YEAR,
        "min_ad": MIN_AD_DATE.isoformat(),
        "max_ad": MAX_AD_DATE.isoformat(),
    }


def days_in_bs_month(year, month):
    """The real number of days in a BS month, derived from the library (never
    a hand-written table): the highest day the library accepts for it."""
    for day in (32, 31, 30, 29):
        try:
            nepali_datetime.date(year, month, day)
            return day
        except ValueError:
            continue
    raise DateConversionError(_range_message())


def _describe(bs_date, ad_date):
    weekday_index = bs_date.weekday()  # 1=Monday..7=Sunday
    return ConvertedDate(
        bs_year=bs_date.year,
        bs_month=bs_date.month,
        bs_day=bs_date.day,
        bs_month_name_en=BS_MONTH_NAMES_EN[bs_date.month - 1],
        bs_month_name_np=BS_MONTH_NAMES_NP[bs_date.month - 1],
        ad_date=ad_date,
        weekday_en=WEEKDAY_NAMES_EN[weekday_index - 1],
        weekday_np=WEEKDAY_NAMES_NP[weekday_index - 1],
        ad_month_name_np=AD_MONTH_NAMES_NP[ad_date.month - 1],
    )


def bs_to_ad(year, month, day):
    if not (MIN_BS_YEAR <= year <= MAX_BS_YEAR):
        raise DateConversionError(_range_message())
    if not (1 <= month <= 12):
        raise DateConversionError(_("Month must be between 1 and 12."))
    max_day = days_in_bs_month(year, month)
    if not (1 <= day <= max_day):
        raise DateConversionError(
            _("%(month)s %(year)s BS has only %(max_day)s days.")
            % {"month": _bs_month_name(month), "year": year, "max_day": max_day}
        )
    bs_date = nepali_datetime.date(year, month, day)
    return _describe(bs_date, bs_date.to_datetime_date())


def ad_to_bs(ad_date):
    if not (MIN_AD_DATE <= ad_date <= MAX_AD_DATE):
        raise DateConversionError(_range_message())
    try:
        bs_date = nepali_datetime.date.from_datetime_date(ad_date)
    except OverflowError as exc:
        raise DateConversionError(_range_message()) from exc
    return _describe(bs_date, ad_date)


def today_bs():
    return ad_to_bs(dt.date.today())

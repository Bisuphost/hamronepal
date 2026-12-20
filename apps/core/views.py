import datetime as dt
from decimal import Decimal, InvalidOperation

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import NoReverseMatch, reverse
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _
from django.views.decorators.http import require_GET

from apps.core import currency, date_convert, fenegosida_client, metal_rates, nrb_client
from apps.core.seo import (
    build_faq_json_ld,
    build_web_application_json_ld,
    build_webpage_json_ld,
    build_website_json_ld,
    to_json_ld_script,
)
from apps.dashboard import services as dashboard_services
from apps.dashboard.forms import UserDocumentForm
from apps.processes import services as process_services
from apps.tasks.forms import TaskForm
from apps.tourism import services as tourism_services


def _home_band_tint(**sections):
    """Decides, for each conditionally-rendered home section, whether its band
    should be tinted. The map band above is always tinted and where_to_go
    (when it renders) is always the first white band, so the chain below just
    keeps flipping across whichever sections actually have content -
    skipping an empty one doesn't flip the chain, so two visible bands never
    end up sharing a background no matter which optional sections are empty.
    """
    band_tint = {}
    is_tint = False
    for name, will_render in sections.items():
        if will_render:
            band_tint[name] = is_tint
            is_tint = not is_tint
        else:
            band_tint[name] = False
    return band_tint


def home_view(request):
    website_json_ld = build_website_json_ld(
        request.build_absolute_uri(reverse("core:home")),
        request.build_absolute_uri(reverse("tourism:destination_list")),
    )
    featured_destinations = tourism_services.get_featured_destinations(limit=8)
    interest_tags = tourism_services.get_interest_tags_with_published_places()
    month_strip = tourism_services.get_month_strip()
    itinerary_duration_cards = tourism_services.get_itinerary_duration_cards()
    itineraries = tourism_services.get_published_itineraries()
    trek_permits = tourism_services.get_published_trek_permits()
    visa_fees = tourism_services.get_published_visa_fees()
    festivals = tourism_services.get_upcoming_festivals()
    emergency_numbers = tourism_services.get_published_emergency_numbers()

    # feature_band is a full-bleed photo and sits outside this white/tint
    # rhythm, so it isn't part of the chain below.
    band_tint = _home_band_tint(
        where_to_go=bool(featured_destinations),
        by_interest=len(interest_tags) >= 3,
        when_to_visit=bool(month_strip),
        plan_by_time=bool(itinerary_duration_cards),
        itineraries=bool(itineraries),
        permits=bool(trek_permits),
        visa=bool(visa_fees),
        festivals=bool(festivals),
        stay_safe=bool(emergency_numbers),
    )

    return render(
        request,
        "core/home.html",
        {
            "website_json_ld": to_json_ld_script(website_json_ld),
            "featured_destinations": featured_destinations,
            "current_month": timezone.localdate().month,
            "latest_verification_date": tourism_services.get_latest_verification_date(),
            "interest_tags": interest_tags,
            "month_strip": month_strip,
            "month_result": tourism_services.get_destinations_for_month(),
            "season_legend": tourism_services.get_season_legend(),
            "itineraries": itineraries,
            "itinerary_duration_cards": itinerary_duration_cards,
            "trek_permits": trek_permits,
            "visa_fees": visa_fees,
            "festivals": festivals,
            "emergency_numbers": emergency_numbers,
            "band_tint": band_tint,
            "saved_destination_ids": tourism_services.get_saved_destination_ids(request.user),
            "map_pins": tourism_services.get_destination_map_pins(),
            "nepal_map_path": tourism_services.get_nepal_map_border_path(),
            "nepal_map_viewbox": tourism_services.NEPAL_MAP_VIEWBOX,
            "province_boundaries": tourism_services.get_province_boundaries(),
            "district_boundaries_path": tourism_services.get_district_boundaries_path(),
            "destination_count": tourism_services.get_published_destination_count(),
            "trust_sources": tourism_services.get_trust_sources(),
            "feature_band": tourism_services.get_active_feature_band(),
            "page_title": _("Nepal Travel Guide: Plan Trips & Permits | HamroNepal"),
            "meta_description": _(
                "Plan a trip to Nepal with real destinations, visa fees, trek permits and "
                "ready-made itineraries, every fact cited to its source and checked date."
            ),
        },
    )


def bare_tourism_redirect_view(request):
    return redirect(f"/{get_language()}/", permanent=True)


@require_GET
def robots_txt_view(request):
    sitemap_url = f"{settings.SITE_URL}{reverse('sitemap')}"
    lines = [
        "User-agent: *",
        "Disallow: /admin/",
        "Disallow: /__debug__/",
        "Disallow: /*/accounts/",
        "Disallow: /*/dashboard/",
        "Disallow: /*/wallet/",
        "Disallow: /*/tasks/",
        "Disallow: /*/license/",
        "Disallow: /*/tourism/saved/",
        "Disallow: /*?",
        "",
        f"Sitemap: {sitemap_url}",
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain")


def privacy_policy_view(request):
    return render(
        request,
        "core/legal/privacy_policy.html",
        {"meta_description": _("How HamroNepal collects, uses, and protects your information.")},
    )


def terms_view(request):
    return render(
        request,
        "core/legal/terms.html",
        {"meta_description": _("The terms that govern your use of HamroNepal.")},
    )


def cookie_policy_view(request):
    return render(
        request,
        "core/legal/cookie_policy.html",
        {"meta_description": _("Which cookies HamroNepal uses, and why.")},
    )


def refund_policy_view(request):
    return render(
        request,
        "core/legal/refund_policy.html",
        {"meta_description": _("HamroNepal's refund policy.")},
    )


def about_view(request):
    return render(
        request,
        "core/about.html",
        {"meta_description": _("What HamroNepal is, and how we check what we publish.")},
    )


def contact_view(request):
    return render(
        request,
        "core/contact.html",
        {"meta_description": _("How to reach HamroNepal.")},
    )


def references_view(request):
    processes_with_sources = [
        process for process in process_services.published_processes_for_display() if process.prefetched_sources
    ]
    page_title = _("References and sources | HamroNepal")
    meta_description = _(
        "Every destination, fee, date and process on HamroNepal links back to where it "
        "came from. This page lists all of them in one place."
    )
    return render(
        request,
        "core/references.html",
        {
            "destinations": tourism_services.published_destinations_for_display()
            .exclude(source_url="")
            .order_by("title"),
            "trek_permits": tourism_services.get_published_trek_permits(),
            "visa_fees": tourism_services.get_published_visa_fees(),
            "festivals": tourism_services.get_published_festivals(),
            "itineraries": tourism_services.get_published_itineraries(),
            "guides": tourism_services.get_published_guides(),
            "processes": processes_with_sources,
            "page_title": page_title,
            "meta_description": meta_description,
            "webpage_json_ld": to_json_ld_script(
                build_webpage_json_ld(
                    name=page_title,
                    description=meta_description,
                    url=request.build_absolute_uri(request.path),
                )
            ),
        },
    )


@login_required
def dashboard_view(request):
    dashboard_services.sync_notifications(request.user)
    context = dashboard_services.get_dashboard_context(request.user)
    context.update(
        {
            "task_form": TaskForm(),
            "document_form": UserDocumentForm(prefix="document"),
            "saved_process_ids": dashboard_services.get_saved_process_ids(request.user),
        }
    )
    context.update(dashboard_services.get_sidebar_context(request.user))
    return render(request, "core/dashboard.html", context)


def tools_hub_view(request):
    tools = [
        {
            "title": _("Trek Permit & Cost Calculator"),
            "description": _("Estimate what trekking permits will cost for your group."),
            "url_name": "permit_calculator",
            "icon_template": "components/icons/certificate.html",
            "icon_class": "bg-primary/10 text-primary",
            "chips": [_("Permits"), _("Fees"), _("Source + date")],
        },
        {
            "title": _("Nepali Date Converter"),
            "description": _("Convert any date between the Bikram Sambat and Gregorian calendars."),
            "url_name": "date_converter",
            "icon_template": "components/icons/calendar-dot.html",
            "icon_class": "bg-success/10 text-success",
            "chips": [_("BS ⇄ AD"), _("Today"), _("Copy")],
        },
        {
            "title": _("Currency Converter"),
            "description": _("Convert foreign currency to and from Nepali Rupees at the official rate."),
            "url_name": "currency_converter",
            "icon_template": "components/icons/bank.html",
            "icon_class": "bg-warning/10 text-warning",
            "chips": [_("NRB rate"), _("22 currencies"), _("Daily")],
        },
        {
            "title": _("Gold & Silver Price"),
            "description": _("Today's hallmark gold and fine silver rates in Nepal, with a 7-day trend."),
            "url_name": "gold_silver_price",
            "icon_template": "components/icons/medal.html",
            "icon_class": "bg-accent/10 text-accent",
            "chips": [_("FENEGOSIDA rate"), _("7-day trend"), _("Calculator")],
        },
    ]
    available_tools = []
    for tool in tools:
        try:
            tool["url"] = reverse(tool["url_name"])
        except NoReverseMatch:
            continue
        available_tools.append(tool)

    helpful_links = [
        {
            "label": _("Visa fees"),
            "url": f"{reverse('core:home')}#visa",
            "icon_template": "components/icons/identification-card.html",
        },
        {
            "label": _("Trek permits"),
            "url": reverse("tourism:trek_permit_list"),
            "icon_template": "components/icons/mountains.html",
        },
        {
            "label": _("Best time to visit"),
            "url": f"{reverse('core:home')}#when-to-visit",
            "icon_template": "components/icons/compass.html",
        },
        {
            "label": _("Travel documents"),
            "url": reverse("processes:process_list"),
            "icon_template": "components/icons/file-text.html",
        },
    ]

    return render(
        request,
        "tools/hub.html",
        {
            "tools": available_tools,
            "helpful_links": helpful_links,
            "page_title": _("Tools | HamroNepal"),
            "meta_description": _(
                "Free tools for planning your Nepal trip: trek permit costs, BS/AD date "
                "conversion, currency rates and live gold and silver prices."
            ),
        },
    )


def _parse_date_param(year_raw, month_raw, day_raw):
    try:
        return int(year_raw), int(month_raw), int(day_raw)
    except ValueError:
        return None


def _build_date_converter_context(request):
    direction = request.GET.get("from", "").strip()
    y_raw = request.GET.get("y", "").strip()
    m_raw = request.GET.get("m", "").strip()
    d_raw = request.GET.get("d", "").strip()

    error = None
    result = None

    if direction == "bs" and y_raw and m_raw and d_raw:
        parsed = _parse_date_param(y_raw, m_raw, d_raw)
        if parsed is None:
            error = _("Enter a valid date.")
        else:
            try:
                result = date_convert.bs_to_ad(*parsed)
            except date_convert.DateConversionError as exc:
                error = str(exc)
    elif direction == "ad" and d_raw:
        # The native date input submits one ISO string under "d"; "y"/"m" are
        # unused for this direction (the BS form is the one that needs them
        # split, for its year/month/day selects).
        try:
            ad_date = dt.date.fromisoformat(d_raw)
        except ValueError:
            error = _("Enter a valid date.")
        else:
            try:
                result = date_convert.ad_to_bs(ad_date)
            except date_convert.DateConversionError as exc:
                error = str(exc)

    today = date_convert.today_bs()
    bs_year = int(y_raw) if direction == "bs" and y_raw.isdigit() else today.bs_year
    bs_month = int(m_raw) if direction == "bs" and m_raw.isdigit() else today.bs_month
    try:
        bs_day_options = range(1, date_convert.days_in_bs_month(bs_year, bs_month) + 1)
    except date_convert.DateConversionError:
        bs_day_options = range(1, 31)

    return {
        "direction": direction or "ad",
        "y": y_raw,
        "m": m_raw,
        "d": d_raw,
        "result": result,
        "error": error,
        "today": today,
        "today_ad": timezone.localdate(),
        "bs_years": range(date_convert.MIN_BS_YEAR, date_convert.MAX_BS_YEAR + 1),
        "bs_months": list(enumerate(date_convert.BS_MONTH_NAMES_EN, start=1)),
        "bs_day_options": bs_day_options,
        "selected_bs_year": bs_year,
        "selected_bs_month": bs_month,
        "min_ad_date": date_convert.MIN_AD_DATE.isoformat(),
        "max_ad_date": date_convert.MAX_AD_DATE.isoformat(),
        "min_bs_year": date_convert.MIN_BS_YEAR,
        "max_bs_year": date_convert.MAX_BS_YEAR,
    }


def date_converter_view(request):
    context = _build_date_converter_context(request)
    if request.htmx:
        return render(request, "components/tools/_date_converter_result.html", context)

    context.update(
        {
            "webapp_json_ld": to_json_ld_script(
                build_web_application_json_ld(
                    name=_("Nepali Date Converter"),
                    url=request.build_absolute_uri(request.path),
                    description=_(
                        "Convert dates between the Bikram Sambat (BS) and Gregorian (AD) calendars."
                    ),
                )
            ),
            "page_title": _("BS to AD Date Converter | HamroNepal"),
            "meta_description": _(
                "Convert any date between the Nepali Bikram Sambat (BS) calendar and the "
                "Gregorian (AD) calendar, instantly and in both directions, free."
            ),
            "faq_json_ld": to_json_ld_script(
                build_faq_json_ld(
                    [
                        (
                            _("What is Bikram Sambat (BS)?"),
                            _(
                                "Bikram Sambat is Nepal's official calendar, used for government "
                                "records, holidays and most everyday dates within Nepal."
                            ),
                        ),
                        (
                            _("How far ahead is BS from AD?"),
                            _(
                                "BS is currently 56 or 57 years ahead of AD. The gap changes by "
                                "one year in mid-April, since the BS new year falls then rather "
                                "than on January 1."
                            ),
                        ),
                        (
                            _("Why do Nepali month lengths vary?"),
                            _(
                                "Unlike the Gregorian calendar's fixed month lengths, each BS "
                                "month's length (29 to 32 days) is set individually so the "
                                "calendar stays aligned with the solar year, and can differ from "
                                "one year to the next."
                            ),
                        ),
                        (
                            _("Which years does this converter support?"),
                            _("BS %(min_year)s to %(max_year)s (AD %(min_date)s to %(max_date)s).")
                            % {
                                "min_year": date_convert.MIN_BS_YEAR,
                                "max_year": date_convert.MAX_BS_YEAR,
                                "min_date": date_convert.MIN_AD_DATE.isoformat(),
                                "max_date": date_convert.MAX_AD_DATE.isoformat(),
                            },
                        ),
                    ]
                )
            ),
            "noindex": bool(request.GET),
        }
    )
    return render(request, "tools/date_converter.html", context)


def date_converter_bs_days_view(request):
    try:
        year = int(request.GET.get("y", ""))
        month = int(request.GET.get("m", ""))
        day_options = range(1, date_convert.days_in_bs_month(year, month) + 1)
    except (ValueError, date_convert.DateConversionError):
        day_options = range(1, 31)
    selected_day = request.GET.get("d", "")
    return render(
        request,
        "components/tools/_bs_day_options.html",
        {"bs_day_options": day_options, "selected_day": selected_day},
    )


CURRENCY_PRIORITY = ["USD", "EUR", "GBP", "INR", "AUD", "CNY", "JPY"]
CURRENCY_QUICK_AMOUNTS = [10, 50, 100, 500]
INDEXABLE_CURRENCIES = {"USD", "EUR", "GBP", "INR", "AUD"}


def _ordered_rates(rates):
    priority = [rates[iso3] for iso3 in CURRENCY_PRIORITY if iso3 in rates]
    rest = sorted((rate for iso3, rate in rates.items() if iso3 not in CURRENCY_PRIORITY), key=lambda r: r.iso3)
    return priority + rest


def _build_currency_converter_context(request, forced_iso3=None):
    nrb_client.ensure_fresh()
    rates = nrb_client.get_latest_rates()
    ordered = _ordered_rates(rates)

    today = timezone.localdate()
    latest_date = ordered[0].rate_date if ordered else None
    stale = latest_date is not None and currency.is_stale(latest_date, today)

    default_iso3 = forced_iso3 or (ordered[0].iso3 if ordered else "")
    selected_iso3 = forced_iso3 or request.GET.get("cur", "").strip().upper() or default_iso3
    direction = request.GET.get("dir", "").strip() or currency.TO_NPR
    if direction not in (currency.TO_NPR, currency.FROM_NPR):
        direction = currency.TO_NPR
    amount_raw = request.GET.get("amount", "").strip()

    selected_rate = rates.get(selected_iso3)
    error = None
    result = None

    if selected_rate is None and (forced_iso3 or request.GET.get("cur")):
        error = _("That currency isn't available right now.")
    elif amount_raw:
        amount = currency.parse_amount(amount_raw)
        if amount is None:
            error = _("Enter a valid amount.")
        elif selected_rate is None:
            error = _("Choose a currency to convert.")
        else:
            try:
                result = currency.convert(amount, selected_rate, direction)
            except currency.ConversionError as exc:
                error = str(exc)

    return {
        "rates": ordered,
        "rates_table": ordered[:8],
        "selected_rate": selected_rate,
        "selected_iso3": selected_iso3,
        "direction": direction,
        "amount": amount_raw,
        "result": result,
        "error": error,
        "latest_date": latest_date,
        "stale": stale,
        "quick_amounts": CURRENCY_QUICK_AMOUNTS,
    }


def currency_converter_view(request, cur=None):
    forced_iso3 = cur.upper() if cur else None
    context = _build_currency_converter_context(request, forced_iso3=forced_iso3)

    if request.htmx:
        return render(request, "components/tools/_currency_converter_result.html", context)

    if forced_iso3:
        page_title = _("%(iso3)s to NPR currency converter | HamroNepal") % {"iso3": forced_iso3}
        meta_description = _(
            "Convert %(iso3)s to Nepali Rupees (NPR) at the official Nepal Rastra Bank "
            "exchange rate, updated daily, free and with no sign-up."
        ) % {"iso3": forced_iso3}
    else:
        page_title = _("NPR Currency Converter | HamroNepal")
        meta_description = _(
            "Convert foreign currency to and from Nepali Rupees at the official Nepal Rastra "
            "Bank exchange rate, updated daily, covering 22 currencies."
        )

    context.update(
        {
            "webapp_json_ld": to_json_ld_script(
                build_web_application_json_ld(
                    name=_("NPR Currency Converter"),
                    url=request.build_absolute_uri(request.path),
                    description=_("Convert foreign currency to and from Nepali Rupees at the official rate."),
                )
            ),
            "page_title": page_title,
            "meta_description": meta_description,
            "forced_iso3": forced_iso3,
            "noindex": bool(request.GET),
        }
    )
    return render(request, "tools/currency_converter.html", context)


GOLD_SILVER_GRADES = {metal_rates.GOLD: "hallmark", metal_rates.SILVER: "fine"}
GOLD_SILVER_UNITS = {metal_rates.TOLA, metal_rates.GRAM, metal_rates.TEN_GRAM}


def _build_gold_silver_price_context(request):
    fenegosida_client.ensure_fresh()
    gold = fenegosida_client.get_rate(metal_rates.GOLD, GOLD_SILVER_GRADES[metal_rates.GOLD])
    silver = fenegosida_client.get_rate(metal_rates.SILVER, GOLD_SILVER_GRADES[metal_rates.SILVER])
    rates_by_metal = {metal_rates.GOLD: gold, metal_rates.SILVER: silver}

    today = timezone.localdate()
    latest_date = None
    for rate in (gold, silver):
        if rate is not None and (latest_date is None or rate.rate_date > latest_date):
            latest_date = rate.rate_date
    stale = metal_rates.is_stale(latest_date, today) if latest_date else False

    gold_change = metal_rates.compute_change(gold.price_tola, gold.prev_price_tola) if gold else None
    silver_change = metal_rates.compute_change(silver.price_tola, silver.prev_price_tola) if silver else None

    gold_history = fenegosida_client.get_week_history(metal_rates.GOLD, GOLD_SILVER_GRADES[metal_rates.GOLD], "tola")
    silver_history = fenegosida_client.get_week_history(
        metal_rates.SILVER, GOLD_SILVER_GRADES[metal_rates.SILVER], "tola"
    )

    def sparkline_data(history):
        points = metal_rates.sparkline_points([row.price for row in history])
        if not points:
            return []
        return [{"x": x, "y": y, "date": row.rate_date, "price": row.price} for (x, y), row in zip(points, history)]

    metal_param = request.GET.get("metal", "").strip().lower()
    weight_raw = request.GET.get("weight", "").strip()
    unit_param = request.GET.get("unit", "").strip().lower()

    calc_error = None
    calc_result = None

    if weight_raw:
        if metal_param not in rates_by_metal:
            calc_error = _("Choose gold or silver.")
        elif unit_param not in GOLD_SILVER_UNITS:
            calc_error = _("Choose a weight unit.")
        elif rates_by_metal[metal_param] is None:
            calc_error = _("That rate isn't available right now.")
        else:
            try:
                weight = Decimal(weight_raw)
            except InvalidOperation:
                calc_error = _("Enter a valid weight.")
            else:
                try:
                    calc_result = {
                        "value": metal_rates.price_for_weight(rates_by_metal[metal_param], weight, unit_param),
                        "weight": weight,
                        "unit": unit_param,
                        "metal": metal_param,
                    }
                except ValueError:
                    calc_error = _("Enter a valid weight.")

    return {
        "gold": gold,
        "silver": silver,
        "gold_change": gold_change,
        "silver_change": silver_change,
        "gold_history": gold_history,
        "silver_history": silver_history,
        "gold_sparkline": sparkline_data(gold_history),
        "silver_sparkline": sparkline_data(silver_history),
        "latest_date": latest_date,
        "stale": stale,
        "metal": metal_param or metal_rates.GOLD,
        "weight": weight_raw,
        "unit": unit_param or metal_rates.TOLA,
        "calc_error": calc_error,
        "calc_result": calc_result,
    }


def gold_silver_price_view(request):
    context = _build_gold_silver_price_context(request)

    if request.htmx:
        return render(request, "components/tools/_gold_silver_calculator_result.html", context)

    context.update(
        {
            "webapp_json_ld": to_json_ld_script(
                build_web_application_json_ld(
                    name=_("Gold & Silver Price in Nepal"),
                    url=request.build_absolute_uri(request.path),
                    description=_(
                        "Today's FENEGOSIDA gold and silver rates in Nepal, with a 7-day trend and a price calculator."
                    ),
                )
            ),
            "page_title": _("Gold Price in Nepal Today | Sun Chandi Dar | HamroNepal"),
            "meta_description": _(
                "Today's FENEGOSIDA hallmark gold and fine silver rates in Nepal, per tola and per 10 grams, "
                "with a 7-day trend and a weight calculator."
            ),
            "noindex": bool(request.GET),
        }
    )
    return render(request, "tools/gold_silver_price.html", context)


def style_guide_view(request):
    """DEBUG-only reference showing every button role x state, for visual review.
    Not wired into prod URLconf, see config/urls.py."""
    tones = [
        ("primary", "Primary"),
        ("tonal-blue", "Tonal — blue"),
        ("tonal-green", "Tonal — green"),
        ("tonal-gold", "Tonal — gold"),
        ("tonal-red", "Tonal — red"),
        ("outline", "Outline"),
        ("link", "Link"),
    ]
    states = ["default", "hover", "focus", "disabled", "loading"]
    return render(request, "dev/style_guide.html", {"tones": tones, "states": states})

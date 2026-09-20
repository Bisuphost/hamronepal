from collections import Counter
from datetime import timedelta

import segno
from django.db.models import Q
from django.urls import reverse
from django.utils import timezone
from django.utils.http import urlencode
from django.utils.safestring import mark_safe
from django.utils.translation import gettext as _

from .models import EXPIRING_SOON_DAYS, WalletItem

Category = WalletItem.Category

MAX_ITEMS_PER_USER = 100

CATEGORY_STYLES = {
    Category.ID_DOCUMENT: {
        "icon": "identification-card",
        "card": "bg-gradient-to-br from-brand-600 to-brand-900",
        "chip": "bg-primary/10 text-primary",
    },
    Category.MEMBERSHIP: {
        "icon": "medal",
        "card": "bg-gradient-to-br from-accent-500 to-accent-700",
        "chip": "bg-accent/10 text-accent",
    },
    Category.LICENSE: {
        "icon": "steering-wheel",
        "card": "bg-gradient-to-br from-brand-500 to-success",
        "chip": "bg-success/10 text-success",
    },
    Category.TICKET: {
        "icon": "ticket",
        "card": "bg-gradient-to-br from-accent-400 to-brand-700",
        "chip": "bg-accent/10 text-accent",
    },
    Category.CERTIFICATE: {
        "icon": "certificate",
        "card": "bg-gradient-to-br from-warning to-accent-700",
        "chip": "bg-warning/10 text-warning",
    },
    Category.INSURANCE: {
        "icon": "shield-check",
        "card": "bg-gradient-to-br from-success to-brand-800",
        "chip": "bg-success/10 text-success",
    },
    Category.QR_CODE: {
        "icon": "qr-code",
        "card": "bg-gradient-to-br from-ink to-brand-900",
        "chip": "bg-ink/10 text-ink",
    },
    Category.REFERENCE_NUMBER: {
        "icon": "hash",
        "card": "bg-gradient-to-br from-brand-400 to-brand-700",
        "chip": "bg-primary/10 text-primary",
    },
    Category.RECEIPT: {
        "icon": "receipt",
        "card": "bg-gradient-to-br from-ink-muted to-ink",
        "chip": "bg-ink/10 text-ink-muted",
    },
    Category.GENERATED_DOCUMENT: {
        "icon": "clipboard-text",
        "card": "bg-gradient-to-br from-primary to-accent-600",
        "chip": "bg-primary/10 text-primary",
    },
    Category.OTHER: {
        "icon": "file-text",
        "card": "bg-gradient-to-br from-brand-600 to-brand-800",
        "chip": "bg-primary/10 text-primary",
    },
}


def get_category_style(category):
    return CATEGORY_STYLES.get(category, CATEGORY_STYLES[Category.OTHER])


def get_category_options():
    return [
        {"value": value, "label": label, "icon": get_category_style(value)["icon"], "chip": get_category_style(value)["chip"]}
        for value, label in Category.choices
    ]


def mask_reference(value):
    if not value:
        return ""
    compact = value.replace(" ", "")
    if len(compact) <= 6:
        return "•" * len(compact)
    return f"•••• {compact[-4:]}"


def annotate_items(items):
    items = list(items)
    for item in items:
        item.style = get_category_style(item.category)
        item.masked_reference = mask_reference(item.reference_number)
    return items


def get_user_items(user):
    return WalletItem.objects.filter(user=user)


def valid_category(value):
    return value if value in Category.values else ""


def filter_items(user, category="", query=""):
    items = get_user_items(user)
    if category:
        items = items.filter(category=category)
    if query:
        items = items.filter(Q(title__icontains=query) | Q(issuer__icontains=query))
    return items.order_by("-is_pinned", "title")


def get_pinned_items(user):
    return get_user_items(user).filter(is_pinned=True).order_by("title")


def get_recent_unpinned_items(user, limit=4):
    return get_user_items(user).filter(is_pinned=False).order_by("-created_at")[:limit]


def _filter_url(base_url, category, query):
    params = {}
    if category:
        params["category"] = category
    if query:
        params["q"] = query
    return f"{base_url}?{urlencode(params)}" if params else base_url


def get_category_filters(user, base_url, active_category, query=""):
    counts = Counter(get_user_items(user).values_list("category", flat=True))
    filters = [
        {
            "key": "",
            "label": _("All"),
            "count": sum(counts.values()),
            "url": _filter_url(base_url, "", query),
            "active": not active_category,
        }
    ]
    for value, label in Category.choices:
        if counts.get(value):
            filters.append(
                {
                    "key": value,
                    "label": label,
                    "count": counts[value],
                    "url": _filter_url(base_url, value, query),
                    "active": active_category == value,
                }
            )
    return filters


def toggle_pin(item):
    item.is_pinned = not item.is_pinned
    item.save(update_fields=["is_pinned", "updated_at"])
    return item.is_pinned


def user_has_reached_item_limit(user):
    return get_user_items(user).count() >= MAX_ITEMS_PER_USER


def get_expiring_items(user, within_days=EXPIRING_SOON_DAYS):
    cutoff = timezone.localdate() + timedelta(days=within_days)
    return get_user_items(user).filter(expiry_date__isnull=False, expiry_date__lte=cutoff).order_by("expiry_date")


def get_wallet_summary(user, pinned_limit=3):
    items = get_user_items(user)
    return {
        "total": items.count(),
        "pinned": annotate_items(items.filter(is_pinned=True).order_by("title")[:pinned_limit]),
        "pinned_count": items.filter(is_pinned=True).count(),
    }


def qr_is_encodable(payload):
    try:
        segno.make(payload, error="m")
    except segno.DataOverflowError:
        return False
    return True


def render_qr_svg(payload):
    qr = segno.make(payload, error="m")
    svg = qr.svg_inline(scale=1, border=1, dark="#1d1b16", light="#ffffff", omitsize=True, svgclass=None, lineclass=None)
    return mark_safe(svg)


def item_detail_url(item):
    return reverse("wallet:item_detail", kwargs={"pk": item.pk})


def build_process_checklist_text(progress):
    lines = [_("Status: %(status)s") % {"status": progress.get_status_display()}]

    step_progress = list(progress.step_progress.select_related("step").order_by("step__order"))
    if step_progress:
        lines.extend(["", _("Steps")])
        for entry in step_progress:
            mark = "[x]" if entry.is_completed else "[ ]"
            lines.append(f"{mark} {entry.step.order}. {entry.step.title}")

    requirement_progress = list(progress.requirement_progress.select_related("requirement").order_by("requirement__order"))
    if requirement_progress:
        lines.extend(["", _("Documents & requirements")])
        for entry in requirement_progress:
            mark = "[x]" if entry.is_completed else "[ ]"
            lines.append(f"{mark} {entry.requirement.name}")

    return "\n".join(lines)


def create_process_checklist_item(user, progress):
    process = progress.process
    return WalletItem.objects.create(
        user=user,
        category=Category.GENERATED_DOCUMENT,
        title=_("%(process)s checklist") % {"process": process.title},
        issuer="HamroNepal",
        notes=build_process_checklist_text(progress),
        process=process,
    )

from django import template

register = template.Library()

# Four hues at the same light pastel lightness (quiet tints, no saturated block colours),
# each with a dark same-hue text colour that holds >=4.5:1 contrast against its own
# background (verified with a WCAG relative-luminance check).
SEASON_STYLES = {
    "spring": {"badge": "bg-[#def2e8] text-[#216342]", "ring": "ring-[#216342]"},
    "monsoon": {"badge": "bg-[#deebf2] text-[#214d63]", "ring": "ring-[#214d63]"},
    "autumn": {"badge": "bg-[#f2eade] text-[#634821]", "ring": "ring-[#634821]"},
    "winter": {"badge": "bg-[#dee2f2] text-[#212c63]", "ring": "ring-[#212c63]"},
}
DEFAULT_SEASON_STYLE = SEASON_STYLES["winter"]


@register.filter
def season_badge_class(season):
    return SEASON_STYLES.get(season, DEFAULT_SEASON_STYLE)["badge"]


@register.filter
def season_ring_class(season):
    return SEASON_STYLES.get(season, DEFAULT_SEASON_STYLE)["ring"]


# A faint line-icon shown in a destination card's gradient fallback when it has no cover
# photo yet, so the category reads at a glance instead of leaving a flat, empty block.
CATEGORY_ICON_PATHS = {
    "heritage-culture": "components/icons/bank.html",
    "nature-wildlife": "components/icons/paw-print.html",
    "adventure-trekking": "components/icons/mountains.html",
    "lakes-valleys": "components/icons/drop.html",
    "spiritual-pilgrimage": "components/icons/stupa.html",
}
DEFAULT_CATEGORY_ICON_PATH = "components/icons/map-pin.html"


@register.filter
def category_icon_path(category_slug):
    return CATEGORY_ICON_PATHS.get(category_slug, DEFAULT_CATEGORY_ICON_PATH)

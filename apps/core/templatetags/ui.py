from django import template

register = template.Library()

_BASE = (
    "inline-flex items-center justify-center gap-2 rounded-xl font-semibold "
    "transition focus-visible:outline focus-visible:outline-2 "
    "focus-visible:outline-offset-2 focus-visible:outline-primary "
    "disabled:cursor-not-allowed disabled:opacity-50 "
    "aria-disabled:cursor-not-allowed aria-disabled:opacity-50 aria-disabled:pointer-events-none"
)

_SIZES = {
    "sm": "min-h-11 px-3.5 py-2 text-[15px]",
    "md": "min-h-12 px-4 py-2.5 text-base",
    "lg": "min-h-12 px-6 py-3 text-base",
}

# One role per purpose: primary is the single main action of a card/page,
# tonal-* launches a tool or does something secondary, outline navigates to
# another page, link is low-priority. See SEO.md-style docs in the style
# guide page for the full rationale.
_TONES = {
    "primary": "bg-primary-solid text-white shadow-sm shadow-primary/20 hover:bg-primary-solid-hover",
    "tonal-blue": "bg-brand-100 text-brand-700 hover:bg-brand-200",
    "tonal-green": "bg-success/10 text-success hover:bg-success/15",
    "tonal-gold": "bg-warning/10 text-warning hover:bg-warning/15",
    "tonal-red": "bg-accent-500/10 text-accent-600 hover:bg-accent-500/15",
    "outline": "border border-border bg-surface text-ink hover:border-primary hover:bg-primary/5",
    "link": "min-h-0 rounded-none bg-transparent px-0 py-0 text-primary underline-offset-2 hover:underline",
}

_AUTO_TRAILING_ARROW = {"outline", "link"}


@register.inclusion_tag("components/ui/button.html")
def button(
    label,
    href=None,
    type="submit",
    tone="primary",
    size="md",
    icon=None,
    icon_position="leading",
    full_width=False,
    disabled=False,
    loading=False,
    show_auto_icon=True,
    extra_class="",
):
    tone_class = _TONES.get(tone, _TONES["primary"])
    size_class = "" if tone == "link" else _SIZES.get(size, _SIZES["md"])
    classes = f"{_BASE} {size_class} {tone_class}"
    if full_width:
        classes += " w-full"
    if extra_class:
        classes += f" {extra_class}"

    leading_icon = icon if icon and icon_position != "trailing" else None
    trailing_icon = icon if icon and icon_position == "trailing" else None
    if tone in _AUTO_TRAILING_ARROW and trailing_icon is None and show_auto_icon:
        trailing_icon = "arrow-right"

    return {
        "label": label,
        "href": href,
        "type": type,
        "classes": classes,
        "leading_icon": leading_icon,
        "trailing_icon": trailing_icon,
        "disabled": disabled,
        "loading": loading,
    }

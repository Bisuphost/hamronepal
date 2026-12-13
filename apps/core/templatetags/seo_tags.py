from django import template

from apps.core.seo import to_hreflang_code

register = template.Library()


@register.filter
def hreflang_code(language_code):
    return to_hreflang_code(language_code)

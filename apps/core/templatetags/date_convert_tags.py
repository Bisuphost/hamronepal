from django import template

from apps.core.date_convert import to_nepali_numerals

register = template.Library()


@register.filter
def nepali_numeral(value):
    return to_nepali_numerals(value)

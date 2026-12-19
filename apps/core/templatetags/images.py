from django import template

from apps.core.images import get_responsive_image_data, get_static_responsive_image_data

register = template.Library()


@register.inclusion_tag("components/ui/responsive_image.html")
def responsive_image(image, alt="", sizes="100vw", css_class="", eager=False):
    return {
        "data": get_responsive_image_data(image),
        "alt": alt,
        "sizes": sizes,
        "css_class": css_class,
        "eager": eager,
    }


@register.inclusion_tag("components/ui/responsive_image.html")
def static_responsive_image(path, alt="", sizes="100vw", css_class="", eager=False):
    return {
        "data": get_static_responsive_image_data(path),
        "alt": alt,
        "sizes": sizes,
        "css_class": css_class,
        "eager": eager,
    }

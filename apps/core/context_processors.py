from django.conf import settings
from django.templatetags.static import static
from django.urls import translate_url
from django.utils.translation import get_language

from .seo import build_organization_json_ld, to_hreflang_code, to_json_ld_script


def seo(request):
    canonical_url = request.build_absolute_uri(request.path)
    hreflang_alternates = {
        to_hreflang_code(code): request.build_absolute_uri(translate_url(request.path, code))
        for code, _label in settings.LANGUAGES
    }
    return {
        "canonical_url": canonical_url,
        "hreflang_alternates": hreflang_alternates,
        "html_lang": to_hreflang_code(get_language()),
        "default_og_image": request.build_absolute_uri(static("img/og-default.png")),
        "organization_json_ld": to_json_ld_script(build_organization_json_ld(request)),
    }

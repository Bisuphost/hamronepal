import json

from django.utils.safestring import mark_safe

# Django's internal language code for Nepali is "np" (kept as-is: it drives the
# /np/ URL prefix, MODELTRANSLATION_LANGUAGES, and locale/np/ — renaming it would
# mean a DB column migration for every translated model field). The correct
# ISO 639-1 code for Nepali is "ne". This maps the internal code to the correct
# code only where it's emitted to the outside world (html lang=, hreflang).
HREFLANG_OVERRIDES = {"np": "ne"}


def to_hreflang_code(language_code):
    return HREFLANG_OVERRIDES.get(language_code, language_code)


def to_json_ld_script(data):
    return mark_safe(json.dumps(data, default=str).replace("</", "<\\/"))


def build_organization_json_ld(request):
    return {
        "@context": "https://schema.org",
        "@type": "Organization",
        "name": "HamroNepal",
        "url": request.build_absolute_uri("/"),
        "logo": request.build_absolute_uri("/static/img/logo-mark.png"),
    }


def build_website_json_ld(base_url, search_url):
    return {
        "@context": "https://schema.org",
        "@type": "WebSite",
        "name": "HamroNepal",
        "url": base_url,
        "potentialAction": {
            "@type": "SearchAction",
            "target": f"{search_url}?q={{search_term_string}}",
            "query-input": "required name=search_term_string",
        },
    }


def build_web_application_json_ld(name, url, description):
    return {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": str(name),
        "applicationCategory": "UtilitiesApplication",
        "operatingSystem": "Any",
        "url": url,
        "description": str(description),
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }


def build_webpage_json_ld(name, description, url, date_modified=None):
    data = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "name": str(name),
        "description": str(description),
        "url": url,
    }
    if date_modified:
        data["dateModified"] = date_modified.isoformat() if hasattr(date_modified, "isoformat") else date_modified
    return data


def build_faq_json_ld(qa_pairs):
    return {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {
                "@type": "Question",
                "name": str(question),
                "acceptedAnswer": {"@type": "Answer", "text": str(answer)},
            }
            for question, answer in qa_pairs
        ],
    }


def build_breadcrumb_json_ld(items):
    return {
        "@context": "https://schema.org",
        "@type": "BreadcrumbList",
        "itemListElement": [
            {
                "@type": "ListItem",
                "position": position,
                "name": str(name),
                "item": url,
            }
            for position, (name, url) in enumerate(items, start=1)
        ],
    }

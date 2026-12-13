from django.utils.translation import get_language

CRITICAL_FIELDS = ("title", "summary", "description")


def missing_translation(instance, language="np", fields=CRITICAL_FIELDS):
    """True if any of `fields` has content in English but is blank for `language`.

    Used to noindex a Nepali page whose underlying record hasn't actually been
    translated yet, so it isn't served (and indexed) as untranslated English
    text wearing Nepali chrome.
    """
    for field in fields:
        english_value = getattr(instance, f"{field}_en", None)
        translated_value = getattr(instance, f"{field}_{language}", None)
        if english_value and not translated_value:
            return True
    return False


def noindex_for_untranslated(instance, fields=CRITICAL_FIELDS):
    if get_language() != "np":
        return False
    return missing_translation(instance, language="np", fields=fields)

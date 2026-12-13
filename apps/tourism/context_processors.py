from . import services


def footer_links(request):
    return {
        "footer_provinces": services.get_provinces_with_published_destinations(),
        "footer_interest_tags": services.get_interest_tags_with_published_places(),
    }

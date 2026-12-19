from . import services


def footer_links(request):
    footer_interest_tags = services.get_interest_tags_with_published_places()
    return {
        "footer_provinces": services.get_provinces_with_published_destinations(),
        "footer_interest_tags": footer_interest_tags,
        "show_footer_interest_column": len(footer_interest_tags) >= 2,
        "has_published_guides": services.get_published_guides().exists(),
        "has_published_itineraries": services.get_published_itineraries().exists(),
    }

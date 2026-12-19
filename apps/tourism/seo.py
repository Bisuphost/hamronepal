def build_tourist_destination_json_ld(destination, image_url=None):
    data = {
        "@context": "https://schema.org",
        "@type": "TouristAttraction",
        "name": destination.title,
        "description": destination.summary or destination.description,
    }
    if destination.region:
        data["address"] = {"@type": "PostalAddress", "addressRegion": destination.region}
    if image_url:
        data["image"] = image_url
    return data


def build_guide_article_json_ld(guide):
    return {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": guide.title,
        "dateModified": guide.updated_at,
        "author": {"@type": "Person", "name": guide.author.get_full_name() or guide.author.email},
    }


def build_permit_calculator_json_ld(url):
    return {
        "@context": "https://schema.org",
        "@type": "WebApplication",
        "name": "Trek Permit & Cost Calculator",
        "applicationCategory": "TravelApplication",
        "operatingSystem": "Any",
        "url": url,
        "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
    }

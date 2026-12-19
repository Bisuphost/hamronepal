"""Seed real, sourced trek permit fees found via live web search on 2026-12-19.

Only fee rows backed by a readable source (an official government/NTNC page, or
a dated third-party guide where no official page states the figure) are
published. Anything not confirmed anywhere is left as a draft placeholder so
it shows "Fee not verified yet" in the calculator rather than a guessed number.
"""
from datetime import date

from django.db import migrations

CHECKED_ON = date(2026, 12, 19)

NTB_SAGARMATHA_URL = "https://ntb.gov.np/sagarmatha-national-park"
NTB_TIMS_URL = "https://ntb.gov.np/plan-your-trip/before-you-come/tims-card"
NTNC_EPERMIT_URL = "https://epermit.ntnc.org.np/"
LANGTANG_FEES_URL = (
    "https://www.thelongestwayhome.com/travel-guides/nepal/permit-entry-fees-national-parks.html"
)

NEPALI = "Nepali citizens"
SAARC = "SAARC nationals"
FOREIGN = "Foreign nationals"

# NB: TrekPermit.permit_names/fee_note/route/guide_rule are modeltranslation fields:
# the real, queried DB columns are permit_names_en / permit_names_np (etc.), not the
# bare "permit_names" column, which modeltranslation's descriptor shadows at runtime
# but which historical migration models (via apps.get_model) write to literally.
# So this migration sets the _en/_np fields directly instead.

# route_slug -> (route-level permit_names in en/np, source_url, fee rows)
# Each fee row: (name, applies_to, amount, unit, source_url, order)
SEED = {
    "everest-base-camp": {
        "permit_names_en": "Sagarmatha National Park entry permit",
        "permit_names_np": "सगरमाथा राष्ट्रिय निकुञ्ज प्रवेश अनुमति",
        "source_url": NTB_SAGARMATHA_URL,
        "fees": [
            ("Sagarmatha National Park entry permit", NEPALI, "25", "per_person", NTB_SAGARMATHA_URL, 0),
            ("Sagarmatha National Park entry permit", SAARC, "1500", "per_person", NTB_SAGARMATHA_URL, 1),
            ("Sagarmatha National Park entry permit", FOREIGN, "3000", "per_person", NTB_SAGARMATHA_URL, 2),
        ],
        # Fee changes too often across sources (NPR 2,000-3,000, multiple revisions in
        # 2024-2025) to publish; kept visible in admin as a named gap instead.
        "draft_placeholders": [
            ("Khumbu Pasang Lhamu Rural Municipality entry fee", FOREIGN),
        ],
    },
    "annapurna-base-camp": {
        "permit_names_en": "Annapurna Conservation Area Permit (ACAP), TIMS card",
        "permit_names_np": "अन्नपूर्ण संरक्षण क्षेत्र अनुमति (ACAP), टिम्स कार्ड",
        "source_url": NTNC_EPERMIT_URL,
        "fees": [
            ("Annapurna Conservation Area Permit (ACAP)", SAARC, "1000", "per_person", NTNC_EPERMIT_URL, 0),
            ("Annapurna Conservation Area Permit (ACAP)", FOREIGN, "3000", "per_person", NTNC_EPERMIT_URL, 1),
            ("TIMS card", SAARC, "1000", "per_person", NTB_TIMS_URL, 2),
            ("TIMS card", FOREIGN, "2000", "per_person", NTB_TIMS_URL, 3),
        ],
        "draft_placeholders": [],
    },
    "langtang-valley": {
        "permit_names_en": "Langtang National Park entry permit, TIMS card",
        "permit_names_np": "लाङटाङ राष्ट्रिय निकुञ्ज प्रवेश अनुमति, टिम्स कार्ड",
        "source_url": LANGTANG_FEES_URL,
        "fees": [
            ("Langtang National Park entry permit", NEPALI, "0", "per_person", LANGTANG_FEES_URL, 0),
            ("Langtang National Park entry permit", SAARC, "1500", "per_person", LANGTANG_FEES_URL, 1),
            ("Langtang National Park entry permit", FOREIGN, "3000", "per_person", LANGTANG_FEES_URL, 2),
            ("TIMS card", SAARC, "1000", "per_person", NTB_TIMS_URL, 3),
            ("TIMS card", FOREIGN, "2000", "per_person", NTB_TIMS_URL, 4),
        ],
        "draft_placeholders": [],
    },
    "manaslu-circuit": {
        "permit_names_en": (
            "Manaslu Conservation Area Permit (MCAP); "
            "Restricted Area Permit (RAP, seasonal fee, not yet in the calculator)"
        ),
        "permit_names_np": (
            "मनास्लु संरक्षण क्षेत्र अनुमति (MCAP); "
            "प्रतिबन्धित क्षेत्र अनुमति (RAP, मौसमी शुल्क, अहिले क्यालकुलेटरमा छैन)"
        ),
        "source_url": NTNC_EPERMIT_URL,
        "fees": [
            ("Manaslu Conservation Area Permit (MCAP)", SAARC, "1000", "per_person", NTNC_EPERMIT_URL, 0),
            ("Manaslu Conservation Area Permit (MCAP)", FOREIGN, "3000", "per_person", NTNC_EPERMIT_URL, 1),
        ],
        # RAP is tiered (flat fee for the first 7 days + a smaller per-day rate after
        # that, and the rate itself changes by season) which the calculator's 3 fixed
        # units (per person / per person per day / per group) can't represent without
        # over- or under-charging trekkers staying close to 7 days. Left draft rather
        # than publish a number the calculator would compute wrongly.
        "draft_placeholders": [
            ("Restricted Area Permit (RAP) - seasonal, needs tiered pricing support", FOREIGN),
            ("Chumnubri Rural Municipality local development fee", FOREIGN),
        ],
    },
}


def seed_verified_fees(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")

    for slug, data in SEED.items():
        try:
            permit = TrekPermit.objects.get(slug=slug)
        except TrekPermit.DoesNotExist:
            continue

        TrekPermitFee.objects.filter(trek_permit=permit, name="Entry/conservation permit fee").delete()

        for name, applies_to, amount, unit, source_url, order in data["fees"]:
            TrekPermitFee.objects.update_or_create(
                trek_permit=permit,
                name=name,
                applies_to=applies_to,
                defaults={
                    "amount": amount,
                    "currency": "NPR",
                    "unit": unit,
                    "order": order,
                    "status": "published",
                    "source_url": source_url,
                    "checked_on": CHECKED_ON,
                },
            )

        for name, applies_to in data["draft_placeholders"]:
            TrekPermitFee.objects.get_or_create(
                trek_permit=permit,
                name=name,
                applies_to=applies_to,
                defaults={"amount": 0, "currency": "NPR", "unit": "per_person", "status": "draft"},
            )

        permit.permit_names_en = data["permit_names_en"]
        permit.permit_names_np = data["permit_names_np"]
        permit.source_url = data["source_url"]
        permit.checked_on = CHECKED_ON
        permit.status = "published"
        permit.save(update_fields=["permit_names_en", "permit_names_np", "source_url", "checked_on", "status"])


def unseed_verified_fees(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")

    for slug, data in SEED.items():
        try:
            permit = TrekPermit.objects.get(slug=slug)
        except TrekPermit.DoesNotExist:
            continue
        names = {name for name, *_ in data["fees"]} | {name for name, _ in data["draft_placeholders"]}
        TrekPermitFee.objects.filter(trek_permit=permit, name__in=names).delete()
        TrekPermitFee.objects.get_or_create(
            trek_permit=permit,
            name="Entry/conservation permit fee",
            applies_to=FOREIGN,
            defaults={"amount": 0, "currency": "USD", "unit": "per_person", "status": "draft", "order": 0},
        )
        permit.permit_names_en = ""
        permit.permit_names_np = ""
        permit.source_url = ""
        permit.checked_on = None
        permit.status = "draft"
        permit.save(update_fields=["permit_names_en", "permit_names_np", "source_url", "checked_on", "status"])


class Migration(migrations.Migration):
    dependencies = [("tourism", "0011_seed_trek_permit_fee_placeholders")]
    operations = [migrations.RunPython(seed_verified_fees, unseed_verified_fees)]

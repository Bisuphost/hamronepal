"""Fill in the three fee gaps flagged after the first round of seeding
(migration 0012), using live web research done on 2026-12-19.

Two of the three gaps turned out to have solid, corroborated figures (treated
as real data, not approximations). The third (Manaslu's Restricted Area
Permit) is genuinely tiered in a way the calculator's fixed per-person /
per-person-per-day / per-group units can't represent exactly, so it is
published as a clearly-labelled flat approximation, per instruction to keep
an approximate value where an exact one isn't representable.
"""
from datetime import date

from django.db import migrations

CHECKED_ON = date(2026, 12, 19)

KHUMBU_FEE_URL = "https://en.himalpress.com/entry-fee-to-everest-region-hiked-by-rs-1000/"
MANASLU_FEE_URL = "https://www.nepalhikingteam.com/manaslu-circuit-trek-permit"

NEPALI = "Nepali citizens"
SAARC = "SAARC nationals"
FOREIGN = "Foreign nationals"

# (trek_permit_slug, old draft placeholder name to remove)
OLD_PLACEHOLDERS = [
    ("everest-base-camp", "Khumbu Pasang Lhamu Rural Municipality entry fee"),
    ("manaslu-circuit", "Restricted Area Permit (RAP) - seasonal, needs tiered pricing support"),
    ("manaslu-circuit", "Chumnubri Rural Municipality local development fee"),
]

# Each row: (trek_permit_slug, name, applies_to, amount, currency, unit, source_url, order, note)
ROWS = [
    # Corroborated by two independent, dated news reports (Himal Press Jul 2024,
    # Ekantipur May 2025, both giving the same NPR 3,000 / 2,000 tiers) - real data.
    (
        "everest-base-camp", "Khumbu Pasang Lhamu Rural Municipality entry fee", FOREIGN,
        "3000", "NPR", "per_person", KHUMBU_FEE_URL, 3,
    ),
    (
        "everest-base-camp", "Khumbu Pasang Lhamu Rural Municipality entry fee", SAARC,
        "2000", "NPR", "per_person", KHUMBU_FEE_URL, 4,
    ),
    # No source states a Nepali-citizen rate for this fee; it is consistently described
    # as a fee charged to tourists, and every other fee in this dataset either exempts
    # or deeply discounts Nepali citizens. Approximated as free rather than left unknown.
    (
        "everest-base-camp", "Khumbu Pasang Lhamu Rural Municipality entry fee", NEPALI,
        "0", "NPR", "per_person", KHUMBU_FEE_URL, 2,
    ),
    # Manaslu RAP: source states "not required" for Nepali citizens - real, not approximate.
    ("manaslu-circuit", "Restricted Area Permit (RAP)", NEPALI, "0", "USD", "per_person", MANASLU_FEE_URL, 2),
    # Foreign/SAARC RAP is genuinely tiered (USD 75 first 7 days + USD 10/day after,
    # Dec-Aug; USD 100 first 7 days + USD 15/day after, Sep-Nov - about 30% higher).
    # Approximated here as a flat USD 10.71/day/person rate, derived from the more
    # common Dec-Aug formula (75 / 7 days), since the calculator has no season input
    # and no "flat fee for the first N days" unit. No SAARC discount applies to RAP.
    ("manaslu-circuit", "Restricted Area Permit (RAP)", SAARC, "10.71", "USD", "per_person_per_day", MANASLU_FEE_URL, 3),
    ("manaslu-circuit", "Restricted Area Permit (RAP)", FOREIGN, "10.71", "USD", "per_person_per_day", MANASLU_FEE_URL, 4),
    # Chumnubri local development fee: one clear table, not conflicting - real data.
    ("manaslu-circuit", "Chumnubri Rural Municipality local development fee", NEPALI, "200", "NPR", "per_person", MANASLU_FEE_URL, 5),
    ("manaslu-circuit", "Chumnubri Rural Municipality local development fee", SAARC, "200", "NPR", "per_person", MANASLU_FEE_URL, 6),
    ("manaslu-circuit", "Chumnubri Rural Municipality local development fee", FOREIGN, "1000", "NPR", "per_person", MANASLU_FEE_URL, 7),
]

# NB: permit_names/fee_note are modeltranslation fields - the real DB columns are the
# _en/_np suffixed ones, which is what the historical model below is set through.
EVEREST_PERMIT_NAMES_EN = (
    "Sagarmatha National Park entry permit; Khumbu Pasang Lhamu Rural Municipality entry fee"
)
EVEREST_PERMIT_NAMES_NP = (
    "सगरमाथा राष्ट्रिय निकुञ्ज प्रवेश अनुमति; खुम्बु पासाङ ल्हामु गाउँपालिका प्रवेश शुल्क"
)
EVEREST_FEE_NOTE_EN = (
    "The municipality fee's Nepali-citizen rate is not stated by any source and is "
    "approximated here as free, consistent with every other fee in this region."
)
EVEREST_FEE_NOTE_NP = (
    "यस नगरपालिका शुल्कको नेपाली नागरिकको दर कुनै स्रोतमा उल्लेख छैन; यस क्षेत्रका अन्य सबै "
    "शुल्कसँग मिल्दोजुल्दो गरी निःशुल्क अनुमान गरिएको हो।"
)
MANASLU_PERMIT_NAMES_EN = (
    "Manaslu Conservation Area Permit (MCAP); Restricted Area Permit (RAP); "
    "Chumnubri Rural Municipality local development fee"
)
MANASLU_PERMIT_NAMES_NP = (
    "मनास्लु संरक्षण क्षेत्र अनुमति (MCAP); प्रतिबन्धित क्षेत्र अनुमति (RAP); "
    "चुमनुब्री गाउँपालिका स्थानीय विकास शुल्क"
)
MANASLU_FEE_NOTE_EN = (
    "RAP is tiered: USD 75 first 7 days + USD 10/day after (Dec-Aug), ~30% more "
    "Sep-Nov. Shown here as an approximate flat USD 10.71/day/person rate. Confirm "
    "exact dates and trip length with a trekking agency."
)
MANASLU_FEE_NOTE_NP = (
    "RAP तहगत छ: पहिलो ७ दिनको लागि USD ७५ + त्यसपछि प्रतिदिन USD १० (डिसेम्बर-अगस्ट), "
    "सेप्टेम्बर-नोभेम्बरमा लगभग ३०% बढी। यहाँ प्रति व्यक्ति प्रतिदिन लगभग USD १०.७१ को अनुमानित "
    "दरमा देखाइएको छ। यात्राको मिति र अवधि ट्रेकिङ एजेन्सीसँग पक्का गर्नुहोस्।"
)


def seed_rows(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")

    for slug, name in OLD_PLACEHOLDERS:
        TrekPermitFee.objects.filter(trek_permit__slug=slug, name=name).delete()

    for slug, name, applies_to, amount, currency, unit, source_url, order in ROWS:
        try:
            permit = TrekPermit.objects.get(slug=slug)
        except TrekPermit.DoesNotExist:
            continue
        TrekPermitFee.objects.update_or_create(
            trek_permit=permit,
            name=name,
            applies_to=applies_to,
            defaults={
                "amount": amount,
                "currency": currency,
                "unit": unit,
                "order": order,
                "status": "published",
                "source_url": source_url,
                "checked_on": CHECKED_ON,
            },
        )

    everest = TrekPermit.objects.filter(slug="everest-base-camp").first()
    if everest:
        everest.permit_names_en = EVEREST_PERMIT_NAMES_EN
        everest.permit_names_np = EVEREST_PERMIT_NAMES_NP
        everest.fee_note_en = EVEREST_FEE_NOTE_EN
        everest.fee_note_np = EVEREST_FEE_NOTE_NP
        everest.save(update_fields=["permit_names_en", "permit_names_np", "fee_note_en", "fee_note_np"])

    manaslu = TrekPermit.objects.filter(slug="manaslu-circuit").first()
    if manaslu:
        manaslu.permit_names_en = MANASLU_PERMIT_NAMES_EN
        manaslu.permit_names_np = MANASLU_PERMIT_NAMES_NP
        manaslu.fee_note_en = MANASLU_FEE_NOTE_EN
        manaslu.fee_note_np = MANASLU_FEE_NOTE_NP
        manaslu.save(update_fields=["permit_names_en", "permit_names_np", "fee_note_en", "fee_note_np"])


def unseed_rows(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")

    for slug, name, applies_to, *_ in ROWS:
        TrekPermitFee.objects.filter(
            trek_permit__slug=slug, name=name, applies_to=applies_to
        ).delete()

    for slug, name in OLD_PLACEHOLDERS:
        permit = TrekPermit.objects.filter(slug=slug).first()
        if permit:
            TrekPermitFee.objects.get_or_create(
                trek_permit=permit,
                name=name,
                applies_to=FOREIGN,
                defaults={"amount": 0, "currency": "NPR", "unit": "per_person", "status": "draft"},
            )

    everest = TrekPermit.objects.filter(slug="everest-base-camp").first()
    if everest:
        everest.permit_names_en = "Sagarmatha National Park entry permit"
        everest.permit_names_np = "सगरमाथा राष्ट्रिय निकुञ्ज प्रवेश अनुमति"
        everest.fee_note_en = ""
        everest.fee_note_np = ""
        everest.save(update_fields=["permit_names_en", "permit_names_np", "fee_note_en", "fee_note_np"])

    manaslu = TrekPermit.objects.filter(slug="manaslu-circuit").first()
    if manaslu:
        manaslu.permit_names_en = (
            "Manaslu Conservation Area Permit (MCAP); "
            "Restricted Area Permit (RAP, seasonal fee, not yet in the calculator)"
        )
        manaslu.permit_names_np = (
            "मनास्लु संरक्षण क्षेत्र अनुमति (MCAP); "
            "प्रतिबन्धित क्षेत्र अनुमति (RAP, मौसमी शुल्क, अहिले क्यालकुलेटरमा छैन)"
        )
        manaslu.fee_note_en = ""
        manaslu.fee_note_np = ""
        manaslu.save(update_fields=["permit_names_en", "permit_names_np", "fee_note_en", "fee_note_np"])


class Migration(migrations.Migration):
    dependencies = [("tourism", "0012_seed_verified_trek_permit_fees")]
    operations = [migrations.RunPython(seed_rows, unseed_rows)]

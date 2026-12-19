from django.db import migrations


# No fee amounts are known yet, so every row here is a draft placeholder: the
# structure an admin needs to start entering verified numbers, never a real figure.
PLACEHOLDER_FEE_NAME = "Entry/conservation permit fee"
PLACEHOLDER_APPLIES_TO = "Foreign nationals"

# The only trek permit route that already has a matching, published Destination
# page on the site today; the other three routes (Annapurna Base Camp, Langtang
# Valley, Manaslu Circuit) have no corresponding destination page to link to yet.
DESTINATION_LINKS = {
    "everest-base-camp": "everest-khumbu-region",
}


def seed_placeholders(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")
    Destination = apps.get_model("tourism", "Destination")

    for permit in TrekPermit.objects.all():
        TrekPermitFee.objects.get_or_create(
            trek_permit=permit,
            name=PLACEHOLDER_FEE_NAME,
            applies_to=PLACEHOLDER_APPLIES_TO,
            defaults={
                "amount": 0,
                "currency": "USD",
                "unit": "per_person",
                "status": "draft",
                "order": 0,
            },
        )
        destination_slug = DESTINATION_LINKS.get(permit.slug)
        if destination_slug:
            destination = Destination.objects.filter(slug=destination_slug).first()
            if destination:
                permit.related_destinations.add(destination)


def unseed_placeholders(apps, schema_editor):
    TrekPermit = apps.get_model("tourism", "TrekPermit")
    TrekPermitFee = apps.get_model("tourism", "TrekPermitFee")
    TrekPermitFee.objects.filter(name=PLACEHOLDER_FEE_NAME, applies_to=PLACEHOLDER_APPLIES_TO).delete()
    for permit in TrekPermit.objects.all():
        permit.related_destinations.clear()


class Migration(migrations.Migration):
    dependencies = [
        ("tourism", "0010_trekpermit_related_destinations_trekpermitfee"),
    ]

    operations = [
        migrations.RunPython(seed_placeholders, unseed_placeholders),
    ]

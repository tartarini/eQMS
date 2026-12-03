"""A device can have several SaMD owners, each holding any roles on its team.

Ownership moves from ``Device.owner`` (one person) to ``DeviceMembership.owner`` (a flag on each
team member). Each device's existing owner becomes an owner on its team; if they weren't on the
team, they are added with no role, so nobody gains a permission.
"""
from django.db import migrations, models


def copy_owners(apps, schema_editor):
    Device = apps.get_model("qms", "Device")
    DeviceMembership = apps.get_model("qms", "DeviceMembership")
    for device in Device.objects.exclude(owner=None):
        m, created = DeviceMembership.objects.get_or_create(
            device=device, user_id=device.owner_id,
            defaults={"active": True, "roles": "", "note": "SaMD owner"})
        m.owner = True
        m.save(update_fields=["owner"])


def copy_back(apps, schema_editor):
    Device = apps.get_model("qms", "Device")
    DeviceMembership = apps.get_model("qms", "DeviceMembership")
    for device in Device.objects.all():
        m = (DeviceMembership.objects.filter(device=device, owner=True, active=True)
             .order_by("added_at").first())
        if m:
            device.owner_id = m.user_id
            device.save(update_fields=["owner"])


class Migration(migrations.Migration):

    dependencies = [
        ("qms", "0013_standards_compliance"),
    ]

    operations = [
        migrations.AddField(
            model_name="devicemembership",
            name="owner",
            field=models.BooleanField(
                default=False,
                help_text="Accountable for this device. A device can have several owners; each "
                          "keeps their roles.",
                verbose_name="SaMD owner",
            ),
        ),
        migrations.RunPython(copy_owners, copy_back),
        migrations.RemoveField(
            model_name="device",
            name="owner",
        ),
    ]

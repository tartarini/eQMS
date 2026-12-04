from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from qms import services
from qms.models import Device


class Command(BaseCommand):
    help = ("Create a device from the command line, as Devices > New device does. The account "
            "given with --actor becomes QA and Device admin on it, and the standard PMS schedule "
            "is set up. Use it when the web form cannot be used, for example to create the first "
            "device. Fill in the rest of the device's details in the app afterwards.")

    def add_arguments(self, parser):
        parser.add_argument("--name", required=True, help="Device name, unique, e.g. PredicTTE.")
        parser.add_argument("--code", required=True,
                            help="Short code shown in lists and emails, unique, e.g. PTTE.")
        parser.add_argument("--actor", required=True,
                            help="Username of the account that creates the device. It becomes "
                                 "QA and Device admin on the device.")
        parser.add_argument("--note", default="Created the device from the command line",
                            help="Recorded on the membership, e.g. the Change Request number.")

    def handle(self, *args, name, code, actor, note, **options):
        user = get_user_model().objects.filter(username=actor).first()
        if user is None:
            raise CommandError(f"No account named {actor}.")
        if not user.is_active:
            raise CommandError(f"The account {actor} is inactive.")
        code = code.upper()
        if Device.objects.filter(name=name).exists():
            raise CommandError(f"A device named {name} already exists. Nothing was created.")
        if Device.objects.filter(code=code).exists():
            raise CommandError(f"A device with code {code} already exists. Nothing was created.")
        schedules = services.create_device(user, Device(name=name, code=code, active=True),
                                           note=note)
        self.stdout.write(self.style.SUCCESS(
            f"Created {name} ({code}) with {len(schedules)} PMS activities. {actor} is QA and "
            "Device admin on it."))

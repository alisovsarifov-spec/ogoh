from django.core.management.base import BaseCommand

from alerts import seismic


class Command(BaseCommand):
    help = "Демо-толчок: виртуальные телефоны в Душанбе «ловят» землетрясение, система включает тревогу."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Сначала выключить тревогу и убрать демо-датчики")
        parser.add_argument("--count", type=int, default=5, help="Сколько виртуальных телефонов")

    def handle(self, *args, **options):
        if options["reset"]:
            seismic.reset_network()
        detection = seismic.demo_quake(count=options["count"])
        if detection:
            self.stdout.write(self.style.WARNING(f"Обнаружено: {detection.sensors_count} датчиков, тревога включена."))
        else:
            self.stdout.write(self.style.ERROR("Не сработало: тревога уже включена или был недавний толчок. Запустите с --reset."))

from django.core.management.base import BaseCommand, CommandError

from alerts.telegram_bot import run_from_settings


class Command(BaseCommand):
    help = "Запускает Telegram-бота «Огоҳ»: подписка на район, рассылка тревог, «Я в безопасности», ближайший ПВР."

    def handle(self, *args, **options):
        try:
            run_from_settings(log=self.stdout.write)
        except RuntimeError as e:
            raise CommandError(str(e))
        except KeyboardInterrupt:
            self.stdout.write("Бот остановлен.")

import os
import sys
import threading

from django.apps import AppConfig


class AlertsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "alerts"
    verbose_name = "Система оповещения"

    def ready(self):
        # На Render бесплатно нельзя держать отдельный процесс для бота, поэтому бот может работать
        # фоновым потоком внутри сайта: OGOH_BOT_IN_WEB=1 и TELEGRAM_BOT_TOKEN. Только под gunicorn.
        if os.environ.get("OGOH_BOT_IN_WEB") != "1" or not os.environ.get("TELEGRAM_BOT_TOKEN"):
            return
        if "gunicorn" not in os.path.basename(sys.argv[0]) and "gunicorn" not in " ".join(sys.argv):
            return

        def run():
            from .telegram_bot import run_from_settings
            try:
                run_from_settings(log=lambda m: print(f"[bot] {m}", flush=True))
            except Exception as e:  # бот не должен ронять сайт
                print(f"[bot] остановлен: {e!r}", flush=True)

        threading.Thread(target=run, name="ogoh-telegram-bot", daemon=True).start()

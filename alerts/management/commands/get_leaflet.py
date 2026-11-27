"""Скачивает библиотеку карты Leaflet в проект (alerts/static/alerts/vendor/leaflet/).

После этого настоящая карта грузится с вашего же сервера и не зависит от unpkg/jsdelivr/cdnjs.
Сами картинки карты (тайлы OpenStreetMap) всё равно нужны из интернета.
Запуск один раз: python manage.py get_leaflet
"""
import urllib.error
import urllib.request
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

VERSION = "1.9.4"
MIRRORS = [
    f"https://unpkg.com/leaflet@{VERSION}/dist/",
    f"https://cdn.jsdelivr.net/npm/leaflet@{VERSION}/dist/",
]
FILES = ["leaflet.js", "leaflet.css", "images/layers.png", "images/layers-2x.png",
         "images/marker-icon.png", "images/marker-icon-2x.png", "images/marker-shadow.png"]
TARGET = Path(__file__).resolve().parents[2] / "static" / "alerts" / "vendor" / "leaflet"


class Command(BaseCommand):
    help = "Скачивает Leaflet в проект, чтобы настоящая карта не зависела от внешних CDN."

    def handle(self, *args, **options):
        for name in FILES:
            data, last_error = None, None
            for base in MIRRORS:
                try:
                    with urllib.request.urlopen(base + name, timeout=30) as resp:
                        data = resp.read()
                    break
                except (urllib.error.URLError, TimeoutError, OSError) as e:
                    last_error = e
            if data is None:
                raise CommandError(f"Не удалось скачать {name}: {last_error}. Проверьте интернет.")
            path = TARGET / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
            self.stdout.write(f"  ✓ {name} ({len(data) // 1024} КБ)")
        self.stdout.write(self.style.SUCCESS(f"Leaflet {VERSION} сохранён в {TARGET}. Перезапустите сервер."))

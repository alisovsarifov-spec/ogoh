#!/usr/bin/env bash
# Сборка на Render: зависимости, Leaflet, статика, база с демо-данными, админ.
set -o errexit

pip install -r requirements.txt
python manage.py get_leaflet || echo "Leaflet не скачался — карта будет грузиться с CDN"
python manage.py collectstatic --no-input
python manage.py makemigrations alerts --no-input
python manage.py migrate --no-input
python manage.py seed_demo

# админ из переменных DJANGO_SUPERUSER_USERNAME / DJANGO_SUPERUSER_PASSWORD (если заданы)
if [ -n "$DJANGO_SUPERUSER_USERNAME" ] && [ -n "$DJANGO_SUPERUSER_PASSWORD" ]; then
    python manage.py createsuperuser --no-input --email "${DJANGO_SUPERUSER_EMAIL:-admin@example.com}" || echo "Админ уже есть"
fi

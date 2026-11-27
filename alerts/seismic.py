"""Сеть телефонов-сейсмодатчиков: правило срабатывания, демо-толчок, сброс.

Правило: если за WINDOW секунд толчок поймали не меньше MIN_SENSORS разных телефонов,
стоящих не дальше RADIUS_KM от их общего центра, — это землетрясение, а не уроненный телефон.
Тогда система сама включает тревогу «Землетрясение» с эпицентром в центре сработавших телефонов.
"""
import math
import random
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from .models import AlertScenario, District, Event, QuakeDetection, QuakeSignal, Sensor

WINDOW = getattr(settings, "OGOH_QUAKE_WINDOW", 3)            # секунд
MIN_SENSORS = getattr(settings, "OGOH_QUAKE_MIN_SENSORS", 3)  # телефонов
RADIUS_KM = getattr(settings, "OGOH_QUAKE_RADIUS_KM", 30)     # км
COOLDOWN = getattr(settings, "OGOH_QUAKE_COOLDOWN", 60)       # секунд между срабатываниями
ONLINE_SECONDS = 20                                            # датчик «в сети», если был сигнал за 20 с
DUSHANBE = (38.5598, 68.7870)


def km_between(lat1, lng1, lat2, lng2):
    r = 6371
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lng2 - lng1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def nearest_district(lat, lng):
    best, best_km = None, None
    for d in District.objects.exclude(lat=None).exclude(lng=None):
        km = km_between(lat, lng, d.lat, d.lng)
        if best_km is None or km < best_km:
            best, best_km = d, km
    return best


def online_sensors():
    return Sensor.objects.filter(last_seen__gte=timezone.now() - timedelta(seconds=ONLINE_SECONDS))


@transaction.atomic
def detect_quake(is_demo=False):
    """Проверяет свежие толчки. Возвращает QuakeDetection, если сработало, иначе None."""
    now = timezone.now()
    if AlertScenario.objects.filter(is_active=True).exists():
        return None
    if QuakeDetection.objects.filter(created_at__gte=now - timedelta(seconds=COOLDOWN)).exists():
        return None

    peaks = {}
    for s in QuakeSignal.objects.filter(created_at__gte=now - timedelta(seconds=WINDOW)).select_related("sensor"):
        if s.sensor.lat is None or s.sensor.lng is None:
            continue
        peaks[s.sensor_id] = (s.sensor, max(s.peak, peaks.get(s.sensor_id, (None, 0))[1]))
    if len(peaks) < MIN_SENSORS:
        return None

    lat = sum(p[0].lat for p in peaks.values()) / len(peaks)
    lng = sum(p[0].lng for p in peaks.values()) / len(peaks)
    near = [p for p in peaks.values() if km_between(lat, lng, p[0].lat, p[0].lng) <= RADIUS_KM]
    if len(near) < MIN_SENSORS:
        return None
    lat = sum(p[0].lat for p in near) / len(near)
    lng = sum(p[0].lng for p in near) / len(near)

    district = nearest_district(lat, lng)
    detection = QuakeDetection.objects.create(
        lat=lat, lng=lng, district=district, sensors_count=len(near),
        max_peak=max(p[1] for p in near), is_demo=is_demo,
    )

    scenario = AlertScenario.objects.filter(key="quake").first()
    if scenario:
        scenario.is_active = True
        scenario.activated_at = now
        scenario.dyn_lat, scenario.dyn_lng, scenario.dyn_sensors = lat, lng, len(near)
        scenario.save()

    Sensor.objects.update(is_safe=False, safe_at=None)
    place_ru = district.name_ru if district else "Душанбе"
    place_tj = district.name_tj if district else "Душанбе"
    Event.objects.create(
        type="quake", badge="СЕТЬ", severity="danger",
        title_ru=f"Толчки зафиксированы сетью смартфонов «Огоҳ»: {len(near)} датчиков",
        title_tj=f"Ларзишҳоро шабакаи смартфонҳои «Огоҳ» сабт кард: {len(near)} датчик",
        loc_ru=f"{place_ru} • {lat:.3f}, {lng:.3f}", loc_tj=f"{place_tj} • {lat:.3f}, {lng:.3f}",
    )
    return detection


def demo_quake(count=5, center=DUSHANBE):
    """Демо-толчок: создаёт виртуальные телефоны возле центра и их толчки, затем проверяет правило."""
    now = timezone.now()
    rng = random.Random()
    for i in range(1, count + 1):
        lat = center[0] + rng.uniform(-0.03, 0.03)
        lng = center[1] + rng.uniform(-0.04, 0.04)
        sensor, _ = Sensor.objects.update_or_create(token=f"demo-{i}", defaults={
            "name": f"Демо-датчик {i}", "lat": lat, "lng": lng, "is_virtual": True,
            "last_seen": now, "district": nearest_district(lat, lng),
        })
        QuakeSignal.objects.create(sensor=sensor, peak=rng.uniform(4.5, 9.5), created_at=now)
    return detect_quake(is_demo=True)


def reset_network():
    """Выключает тревогу и снимает отметки «в безопасности» — для повторной демонстрации."""
    for scenario in AlertScenario.objects.filter(is_active=True):
        scenario.is_active = False
        scenario.save()
    Sensor.objects.update(is_safe=False, safe_at=None)
    Sensor.objects.filter(is_virtual=True).delete()
    QuakeDetection.objects.filter(created_at__gte=timezone.now() - timedelta(seconds=COOLDOWN)).delete()

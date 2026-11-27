import json
from datetime import timedelta

from django.contrib.admin.views.decorators import staff_member_required
from django.http import Http404, HttpResponse, JsonResponse
from django.urls import reverse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import housecheck, qr, seismic
from .models import (
    REPORT_TYPES,
    AlertScenario,
    District,
    Event,
    HouseCheck,
    IncidentReport,
    LocalPoint,
    QuakeDetection,
    QuakeSignal,
    SafeCheckin,
    SafetyGuide,
    SchemeFeature,
    Sensor,
    Shelter,
    Subscriber,
)

HAZARD_KEYS = {"quake", "fire", "flood", "avalanche"}


def _ago(dt):
    """Возвращает («6 мин назад», «6 дақ пеш») — в том же виде, что был в странице."""
    minutes = max(0, int((timezone.now() - dt).total_seconds() // 60))
    if minutes < 60:
        return f"{minutes} мин назад", f"{minutes} дақ пеш"
    hours = minutes // 60
    if hours < 24:
        return f"{hours} ч назад", f"{hours} соат пеш"
    days = hours // 24
    return f"{days} дн назад", f"{days} рӯз пеш"


def alert_state():
    active = AlertScenario.objects.filter(is_active=True).first()
    if not active:
        return {"active": False, "key": None, "elapsed": 0}
    elapsed = int((timezone.now() - active.activated_at).total_seconds()) if active.activated_at else 0
    state = {"active": True, "key": active.key, "elapsed": max(0, elapsed)}
    if active.dyn_lat is not None and active.dyn_lng is not None:
        district = seismic.nearest_district(active.dyn_lat, active.dyn_lng)
        state["epicenter"] = {
            "lat": active.dyn_lat, "lng": active.dyn_lng, "sensors": active.dyn_sensors or 0,
            "districtRu": district.name_ru if district else "", "districtTj": district.name_tj if district else "",
        }
    return state


def _district_dict(d):
    time_ru, time_tj = _ago(d.updated_at)
    return {
        "id": d.key, "region": d.region, "nameRu": d.name_ru, "nameTj": d.name_tj, "isCapital": d.is_capital,
        "status": d.status, "hazardType": d.hazard_type,
        "metricRu": d.metric_ru, "metricTj": d.metric_tj, "pvrRu": d.pvr_ru, "pvrTj": d.pvr_tj,
        "timeRu": time_ru, "timeTj": time_tj, "svgX": d.svg_x, "svgY": d.svg_y, "lat": d.lat, "lng": d.lng,
        "updated": d.updated_at.isoformat() if d.updated_at else "",
    }


def _event_dicts(limit=None):
    events = []
    qs = Event.objects.filter(is_published=True)
    for e in (qs[:limit] if limit else qs):
        time_ru, time_tj = _ago(e.created_at)
        events.append({
            "id": e.id, "type": e.type, "badge": e.badge, "titleRu": e.title_ru, "titleTj": e.title_tj,
            "locRu": e.loc_ru, "locTj": e.loc_tj, "timeRu": time_ru, "timeTj": time_tj, "severity": e.severity,
        })
    return events


def build_page_data():
    """Собирает данные ровно в той структуре, которую ожидает скрипт страницы."""
    districts = {"sughd": [], "rrp": [], "khatlon": [], "gbao": []}
    for d in District.objects.all():
        districts.setdefault(d.region, []).append(_district_dict(d))

    scenarios = {}
    for s in AlertScenario.objects.prefetch_related("affected"):
        scenarios[s.key] = {
            "svgX": s.svg_x, "svgY": s.svg_y, "svgRadius": s.svg_radius,
            "arrowEndX": s.arrow_end_x, "arrowEndY": s.arrow_end_y,
            "colorMain": s.color_main, "colorSec": s.color_sec, "seconds": s.seconds,
            "affectedIds": [d.key for d in s.affected.all()],
            "RU": {"badge": s.badge_ru, "title": s.title_ru, "instruction": s.instruction_ru,
                   "radiusLabel": s.radius_label, "pop": s.pop_ru, "districts": s.districts_ru,
                   "response": s.response_ru},
            "TJ": {"badge": s.badge_tj, "title": s.title_tj, "instruction": s.instruction_tj,
                   "radiusLabel": s.radius_label, "pop": s.pop_tj, "districts": s.districts_tj,
                   "response": s.response_tj},
        }

    events = _event_dicts()

    guides = {}
    for g in SafetyGuide.objects.all():
        cat = guides.setdefault(g.category, {"RU": [], "TJ": []})
        cat["RU"].append({"stage": g.stage_ru, "title": g.title_ru, "icon": g.icon,
                          "items": [i.strip() for i in g.items_ru.splitlines() if i.strip()]})
        cat["TJ"].append({"stage": g.stage_tj, "title": g.title_tj, "icon": g.icon,
                          "items": [i.strip() for i in g.items_tj.splitlines() if i.strip()]})

    shelters = [
        {"id": s.id, "region": s.region, "name": s.name, "addr": s.address,
         "cap": f"{s.capacity:,} чел", "status": "Готов" if s.is_ready else "Не готов", "lat": s.lat, "lng": s.lng}
        for s in Shelter.objects.all()
    ]

    return {
        "districtsByRegion": districts,
        "districtSchemes": build_schemes(),
        "alertScenarios": scenarios,
        "eventsData": events,
        "safetyGuides": guides,
        "sheltersData": shelters,
        "alert": alert_state(),
    }


def build_schemes():
    """Схемы районов для 2-го уровня карты: улицы, реки, сёла, ПВР, датчики."""
    schemes = {d.key: {"km": d.scheme_km, "features": [], "points": []} for d in District.objects.all()}
    for f in SchemeFeature.objects.select_related("district"):
        schemes[f.district.key]["features"].append({
            "kind": f.kind, "nameRu": f.name_ru, "nameTj": f.name_tj, "d": f.path, "mx": f.mid_x, "my": f.mid_y,
        })
    for p in LocalPoint.objects.select_related("district"):
        schemes[p.district.key]["points"].append({
            "kind": p.kind, "nameRu": p.name_ru, "nameTj": p.name_tj, "status": p.status, "x": p.x, "y": p.y,
            "noteRu": p.note_ru, "noteTj": p.note_tj,
        })
    return schemes


@ensure_csrf_cookie
def index(request):
    return render(request, "alerts/index.html", {"page_data": build_page_data()})


@require_GET
def api_alert(request):
    return JsonResponse(alert_state())


def _payload(request):
    try:
        return json.loads(request.body or b"{}")
    except ValueError:
        return None


def _text(data, key, limit):
    return str(data.get(key, "") or "").strip()[:limit]


def _error(field):
    return JsonResponse({"ok": False, "error": field}, status=400)


@require_POST
def api_report(request):
    data = _payload(request)
    if data is None:
        return _error("json")
    contact, location = _text(data, "contact", 150), _text(data, "location", 200)
    incident_type = data.get("incident_type")
    if not contact or not location or incident_type not in dict(REPORT_TYPES):
        return _error("fields")
    IncidentReport.objects.create(
        contact=contact, location=location, incident_type=incident_type,
        description=_text(data, "description", 2000),
    )
    return JsonResponse({"ok": True})


@require_POST
def api_safe(request):
    data = _payload(request)
    if data is None:
        return _error("json")
    name = _text(data, "name", 120)
    if not name:
        return _error("name")
    SafeCheckin.objects.create(name=name, location=_text(data, "location", 200))
    return JsonResponse({"ok": True})


@require_POST
def api_subscribe(request):
    data = _payload(request)
    if data is None:
        return _error("json")
    name, phone = _text(data, "name", 120), _text(data, "phone", 30)
    if not name or not phone:
        return _error("fields")
    hazards = [h for h in data.get("hazards", []) if h in HAZARD_KEYS]
    Subscriber.objects.create(
        name=name, phone=phone, region=_text(data, "region", 20),
        district=_text(data, "district", 120), hazards=",".join(hazards),
    )
    return JsonResponse({"ok": True})


# ---------- Сеть телефонов-сейсмодатчиков ----------

def _alert_texts():
    """Тексты активной тревоги для телефона-датчика (RU/TJ)."""
    state = alert_state()
    if not state["active"]:
        return state
    scen = AlertScenario.objects.get(key=state["key"])
    epic = state.get("epicenter")
    badge_ru, badge_tj = scen.badge_ru, scen.badge_tj
    title_ru, title_tj = scen.title_ru, scen.title_tj
    if epic:
        badge_ru = f"Толчки поймали {epic['sensors']} телефонов сети «Огоҳ» • {epic['districtRu']}"
        badge_tj = f"Ларзишро {epic['sensors']} телефони шабакаи «Огоҳ» сабт кард • {epic['districtTj']}"
        title_ru = f"ЗЕМЛЕТРЯСЕНИЕ! Толчки в районе: {epic['districtRu']}"
        title_tj = f"ЗАМИНЛАРЗА! Ларзиш дар ноҳияи {epic['districtTj']}"
    state["text"] = {
        "RU": {"badge": badge_ru, "title": title_ru, "instruction": scen.instruction_ru},
        "TJ": {"badge": badge_tj, "title": title_tj, "instruction": scen.instruction_tj},
    }
    return state


def _sensor_counts():
    online = seismic.online_sensors()
    return {"online": online.count(), "safe": online.filter(is_safe=True).count()}


@ensure_csrf_cookie
def sensor_page(request):
    return render(request, "alerts/sensor.html", {
        "threshold": 4.0, "min_sensors": seismic.MIN_SENSORS, "window": seismic.WINDOW,
    })


@ensure_csrf_cookie
def presentation(request):
    sensor_url = request.build_absolute_uri(reverse("alerts:sensor"))
    return render(request, "alerts/presentation.html", {
        "sensor_url": sensor_url, "is_staff": request.user.is_staff,
        "local_host": request.get_host().split(":")[0] in ("127.0.0.1", "localhost", "0.0.0.0"),
        "min_sensors": seismic.MIN_SENSORS, "window": seismic.WINDOW,
    })


def _sensor_from(data, request):
    token = _text(data, "token", 64)
    if len(token) < 8 or token.startswith("demo-"):
        return None
    sensor, _ = Sensor.objects.get_or_create(token=token, defaults={
        "user_agent": request.META.get("HTTP_USER_AGENT", "")[:200],
    })
    changed = ["last_seen"]
    sensor.last_seen = timezone.now()
    try:
        lat, lng = float(data.get("lat")), float(data.get("lng"))
        if -90 <= lat <= 90 and -180 <= lng <= 180 and (sensor.lat != lat or sensor.lng != lng):
            sensor.lat, sensor.lng = lat, lng
            sensor.district = seismic.nearest_district(lat, lng)
            changed += ["lat", "lng", "district"]
    except (TypeError, ValueError):
        pass
    name = _text(data, "name", 80)
    if name and name != sensor.name:
        sensor.name = name
        changed.append("name")
    sensor.save(update_fields=changed)
    return sensor


@require_POST
def api_sensor_ping(request):
    data = _payload(request)
    sensor = _sensor_from(data or {}, request)
    if not sensor:
        return _error("token")
    return JsonResponse({"ok": True, "alert": _alert_texts(), "safe": sensor.is_safe,
                         "district": sensor.district.name_ru if sensor.district else "", **_sensor_counts()})


@require_POST
def api_sensor_shake(request):
    data = _payload(request)
    sensor = _sensor_from(data or {}, request)
    if not sensor:
        return _error("token")
    try:
        peak = min(100.0, max(0.0, float(data.get("peak", 0))))
    except (TypeError, ValueError):
        return _error("peak")
    QuakeSignal.objects.create(sensor=sensor, peak=peak)
    detection = seismic.detect_quake()
    return JsonResponse({"ok": True, "detected": bool(detection), "alert": _alert_texts()})


@require_POST
def api_sensor_safe(request):
    data = _payload(request)
    sensor = _sensor_from(data or {}, request)
    if not sensor:
        return _error("token")
    sensor.is_safe = True
    sensor.safe_at = timezone.now()
    sensor.save(update_fields=["is_safe", "safe_at"])
    SafeCheckin.objects.create(name=sensor.name or str(sensor),
                               location=sensor.district.name_ru if sensor.district else "телефон-датчик")
    return JsonResponse({"ok": True})


@require_GET
def api_sensors_live(request):
    """Живые датчики для карты и экрана презентации."""
    since = timezone.now() - timedelta(seconds=seismic.WINDOW + 1)
    shaking = set(QuakeSignal.objects.filter(created_at__gte=since).values_list("sensor_id", flat=True))
    sensors = [{
        "id": s.id, "name": str(s), "lat": s.lat, "lng": s.lng, "safe": s.is_safe,
        "shake": s.id in shaking, "virtual": s.is_virtual,
    } for s in seismic.online_sensors().exclude(lat=None)]
    last = QuakeDetection.objects.first()
    return JsonResponse({
        "sensors": sensors, "shaking": len(shaking), **_sensor_counts(), "alert": _alert_texts(),
        "districts": [{k: v for k, v in _district_dict(d).items() if k in ("id", "status", "hazardType", "metricRu", "metricTj",
                                                                       "pvrRu", "pvrTj", "timeRu", "timeTj")}
                      for d in District.objects.all()],
        "rule": {"min": seismic.MIN_SENSORS, "window": seismic.WINDOW},
        "lastDetection": {"lat": last.lat, "lng": last.lng, "sensors": last.sensors_count,
                          "at": timezone.localtime(last.created_at).strftime("%H:%M:%S"), "demo": last.is_demo} if last else None,
    })


@staff_member_required
@require_POST
def api_demo_quake(request):
    detection = seismic.demo_quake()
    return JsonResponse({"ok": True, "detected": bool(detection)})


@staff_member_required
@require_POST
def api_demo_reset(request):
    seismic.reset_network()
    return JsonResponse({"ok": True})


# ---------- «Проверь свой дом» ----------

@ensure_csrf_cookie
def check_page(request):
    regions = []
    for key, label in [("rrp", ("Душанбе и РРП", "Душанбе ва НТҶ")), ("sughd", ("Согдийская обл.", "Вилояти Суғд")),
                       ("khatlon", ("Хатлонская обл.", "Вилояти Хатлон")), ("gbao", ("ГБАО", "ВМКБ"))]:
        regions.append({"key": key, "RU": label[0], "TJ": label[1],
                        "districts": [{"key": d.key, "RU": d.name_ru, "TJ": d.name_tj}
                                      for d in District.objects.filter(region=key)]})
    page = {
        "regions": regions,
        "types": [{"key": k, "RU": v[0], "TJ": v[1]} for k, v in housecheck.TYPE_NAMES.items()],
        "checklist": [{"key": k, "RU": v[0], "TJ": v[1]} for k, v in housecheck.CHECKLIST.items()],
        "checks": HouseCheck.objects.count(),
    }
    return render(request, "alerts/check.html", {"page": page})


@require_POST
def api_check(request):
    data = _payload(request)
    if data is None:
        return _error("json")
    evaluated = housecheck.evaluate(data)
    if not evaluated:
        return _error("fields")
    result, record = evaluated
    HouseCheck.objects.create(**record)
    return JsonResponse({"ok": True, **result})


# ---------- QR-коды (рисуются на сервере, интернет не нужен) ----------

QR_TARGETS = {"sensor": "alerts:sensor", "check": "alerts:check", "site": "alerts:index", "demo": "alerts:presentation"}


def qr_svg(request, target):
    if target not in QR_TARGETS:
        raise Http404
    url = request.build_absolute_uri(reverse(QR_TARGETS[target]))
    response = HttpResponse(qr.svg(url, title=url), content_type="image/svg+xml")
    response["Cache-Control"] = "no-cache"
    return response


def poster(request):
    """Плакат для печати: QR-коды «Проверь свой дом» и «Стать датчиком» — повесить в подъезде, школе, вузе."""
    return render(request, "alerts/poster.html", {
        "check_url": request.build_absolute_uri(reverse("alerts:check")),
        "sensor_url": request.build_absolute_uri(reverse("alerts:sensor")),
        "shelters": Shelter.objects.filter(is_ready=True)[:4],
    })


# ---------- Живая карта ----------

def live_map(request):
    return render(request, "alerts/live.html")


def _active_zone():
    """Зона активной тревоги на реальной карте: центр (широта/долгота), радиус в км, цвет."""
    active = AlertScenario.objects.filter(is_active=True).first()
    if not active:
        return None
    digits = "".join(ch for ch in active.radius_label if ch.isdigit())
    radius = int(digits) if digits else round(active.svg_radius * 0.75)
    if active.dyn_lat is not None:
        lat, lng = active.dyn_lat, active.dyn_lng
    else:  # эпицентр сценария — район, ближайший к точке эпицентра на схеме
        near = min(District.objects.exclude(lat=None),
                   key=lambda d: (d.svg_x - active.svg_x) ** 2 + (d.svg_y - active.svg_y) ** 2, default=None)
        if not near:
            return None
        lat, lng = near.lat, near.lng
    return {"key": active.key, "lat": lat, "lng": lng, "radiusKm": radius,
            "color": active.color_main, "colorSec": active.color_sec}


@require_GET
def api_live(request):
    """Всё для живой карты одним запросом: районы, тревога, телефоны, ПВР, события."""
    since = timezone.now() - timedelta(seconds=seismic.WINDOW + 1)
    shaking = set(QuakeSignal.objects.filter(created_at__gte=since).values_list("sensor_id", flat=True))
    sensors = [{"id": s.id, "lat": s.lat, "lng": s.lng, "safe": s.is_safe, "shake": s.id in shaking}
               for s in seismic.online_sensors().exclude(lat=None)]
    shelters = [{"id": s.id, "name": s.name, "addr": s.address, "cap": s.capacity, "ready": s.is_ready,
                 "lat": s.lat, "lng": s.lng} for s in Shelter.objects.exclude(lat=None)]
    response = JsonResponse({
        "time": timezone.localtime().strftime("%H:%M:%S"),
        "districts": [_district_dict(d) for d in District.objects.all()],
        "alert": _alert_texts(), "zone": _active_zone(),
        "sensors": sensors, "shelters": shelters, "events": _event_dicts(limit=12),
        "counts": {**_sensor_counts(), "checks": HouseCheck.objects.count(),
                   "safeCheckins": SafeCheckin.objects.count()},
    })
    response["Cache-Control"] = "no-store"
    return response

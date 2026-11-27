import json
import re
from datetime import timedelta
from pathlib import Path

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from alerts.models import AlertScenario, District, Event, LocalPoint, SafetyGuide, SchemeFeature, Shelter

FIXTURE = Path(__file__).resolve().parents[2] / "fixtures" / "page_data.json"
SCHEMES = Path(__file__).resolve().parents[2] / "fixtures" / "district_schemes.json"
SHELTERS_GEO = Path(__file__).resolve().parents[2] / "fixtures" / "shelters_geo.json"


def _minutes(text):
    match = re.search(r"\d+", text or "")
    return int(match.group()) if match else 0


class Command(BaseCommand):
    help = "Загружает в базу данные, которые раньше были прописаны прямо в HTML-странице."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Удалить текущие данные и загрузить заново")

    @transaction.atomic
    def handle(self, *args, **options):
        if options["reset"]:
            for model in (LocalPoint, SchemeFeature, AlertScenario, Event, SafetyGuide, Shelter, District):
                model.objects.all().delete()

        data = json.loads(FIXTURE.read_text(encoding="utf-8"))
        now = timezone.now()

        for region, items in data["districtsByRegion"].items():
            for order, d in enumerate(items):
                District.objects.update_or_create(key=d["id"], defaults={
                    "region": region, "name_ru": d["nameRu"], "name_tj": d["nameTj"],
                    "is_capital": bool(d.get("isCapital")), "status": d["status"], "hazard_type": d["hazardType"],
                    "metric_ru": d["metricRu"], "metric_tj": d["metricTj"], "pvr_ru": d["pvrRu"], "pvr_tj": d["pvrTj"],
                    "svg_x": d["svgX"], "svg_y": d["svgY"], "order": order,
                    "lat": d.get("lat"), "lng": d.get("lng"), "seismic_points": d.get("seismicPoints", 8),
                })
                # auto_now перезаписывает время при сохранении, поэтому ставим его отдельно
                District.objects.filter(key=d["id"]).update(updated_at=now - timedelta(minutes=_minutes(d["timeRu"])))

        for key, s in data["alertScenarios"].items():
            scenario, _ = AlertScenario.objects.update_or_create(key=key, defaults={
                "svg_x": s["svgX"], "svg_y": s["svgY"], "svg_radius": s["svgRadius"],
                "arrow_end_x": s["arrowEndX"], "arrow_end_y": s["arrowEndY"],
                "color_main": s["colorMain"], "color_sec": s["colorSec"], "seconds": s["seconds"],
                "radius_label": s["RU"]["radiusLabel"],
                "badge_ru": s["RU"]["badge"], "badge_tj": s["TJ"]["badge"],
                "title_ru": s["RU"]["title"], "title_tj": s["TJ"]["title"],
                "instruction_ru": s["RU"]["instruction"], "instruction_tj": s["TJ"]["instruction"],
                "pop_ru": s["RU"]["pop"], "pop_tj": s["TJ"]["pop"],
                "districts_ru": s["RU"]["districts"], "districts_tj": s["TJ"]["districts"],
                "response_ru": s["RU"]["response"], "response_tj": s["TJ"]["response"],
                "is_active": False,
            })
            scenario.affected.set(District.objects.filter(key__in=s["affectedIds"]))

        if not Event.objects.exists():
            for e in data["eventsData"]:
                Event.objects.create(
                    type=e["type"], badge=e["badge"], title_ru=e["titleRu"], title_tj=e["titleTj"],
                    loc_ru=e["locRu"], loc_tj=e["locTj"], severity=e["severity"],
                    created_at=now - timedelta(minutes=_minutes(e["timeRu"])),
                )

        if not SafetyGuide.objects.exists():
            for category, langs in data["safetyGuides"].items():
                for order, (ru, tj) in enumerate(zip(langs["RU"], langs["TJ"])):
                    SafetyGuide.objects.create(
                        category=category, order=order, icon=ru["icon"],
                        stage_ru=ru["stage"], stage_tj=tj["stage"], title_ru=ru["title"], title_tj=tj["title"],
                        items_ru="\n".join(ru["items"]), items_tj="\n".join(tj["items"]),
                    )

        if not Shelter.objects.exists():
            for order, s in enumerate(data["sheltersData"]):
                Shelter.objects.create(
                    region=s["region"], name=s["name"], address=s["addr"],
                    capacity=int(re.sub(r"\D", "", s["cap"]) or 0), is_ready=s["status"] == "Готов", order=order,
                )

        # координаты ПВР и новые ПВР Душанбе (для маршрута на настоящей карте)
        for order, g in enumerate(json.loads(SHELTERS_GEO.read_text(encoding="utf-8")), start=100):
            if "match" in g:
                Shelter.objects.filter(name__startswith=g["match"] + " ", lat=None).update(lat=g["lat"], lng=g["lng"])
            elif not Shelter.objects.filter(name=g["name"]).exists():
                Shelter.objects.create(region=g["region"], name=g["name"], address=g["addr"], capacity=g["cap"],
                                       lat=g["lat"], lng=g["lng"], order=order)

        # схемы районов (2-й уровень карты): загружаются для районов, у которых их ещё нет
        schemes = json.loads(SCHEMES.read_text(encoding="utf-8"))
        for district in District.objects.all():
            scheme = schemes.get(district.key)
            if not scheme or district.points.exists() or district.features.exists():
                continue
            District.objects.filter(pk=district.pk).update(scheme_km=scheme["km"])
            SchemeFeature.objects.bulk_create([
                SchemeFeature(district=district, kind=f["kind"], name_ru=f["nameRu"], name_tj=f["nameTj"],
                              path=f["d"], mid_x=f["mx"], mid_y=f["my"], order=i)
                for i, f in enumerate(scheme["features"])
            ])
            LocalPoint.objects.bulk_create([
                LocalPoint(district=district, kind=p["kind"], name_ru=p["nameRu"], name_tj=p["nameTj"],
                           status=p["status"], x=p["x"], y=p["y"], note_ru=p["noteRu"], note_tj=p["noteTj"], order=i)
                for i, p in enumerate(scheme["points"])
            ])

        self.stdout.write(self.style.SUCCESS("Данные загружены."))

from django.contrib import admin, messages
from django.utils import timezone
from django.utils.html import format_html

from .models import (
    AlertScenario, District, Event, HouseCheck, IncidentReport, LocalPoint, QuakeDetection, QuakeSignal, SafeCheckin,
    SafetyGuide, SchemeFeature, Sensor, Shelter, Subscriber, TelegramBroadcast, TelegramSubscriber,
)

admin.site.site_header = "Панель управления системой оповещения"
admin.site.site_title = "Админ-панель"
admin.site.index_title = "Управление данными сайта"

COLORS = {
    "quiet": "#10b981", "moderate": "#f59e0b", "high": "#ef4444",
    "new": "#3b82f6", "in_work": "#f59e0b", "closed": "#10b981", "rejected": "#64748b",
}


def badge(text, color):
    return format_html(
        '<span style="background:{};color:#fff;padding:2px 8px;border-radius:6px;font-weight:600">{}</span>',
        color, text,
    )


class LocalPointInline(admin.TabularInline):
    model = LocalPoint
    extra = 0
    fields = ("kind", "name_ru", "name_tj", "status", "x", "y", "note_ru", "order")


class SchemeFeatureInline(admin.TabularInline):
    model = SchemeFeature
    extra = 0
    fields = ("kind", "name_ru", "name_tj", "path", "mid_x", "mid_y", "order")
    classes = ("collapse",)


@admin.register(District)
class DistrictAdmin(admin.ModelAdmin):
    inlines = [LocalPointInline, SchemeFeatureInline]
    list_display = ("name_ru", "region", "status_badge", "status", "hazard_type", "seismic_points", "metric_ru", "updated_at")
    list_editable = ("status", "hazard_type", "seismic_points")
    list_filter = ("region", "status", "hazard_type")
    search_fields = ("name_ru", "name_tj", "key")
    actions = ["set_quiet", "set_moderate", "set_high"]

    @admin.display(description="Цвет")
    def status_badge(self, obj):
        return badge(obj.get_status_display(), COLORS[obj.status])

    def _set(self, request, queryset, status):
        for d in queryset:
            d.status = status
            d.save()
        self.message_user(request, f"Обновлено: {queryset.count()}")

    @admin.action(description="Статус → Спокойно")
    def set_quiet(self, request, queryset):
        self._set(request, queryset, "quiet")

    @admin.action(description="Статус → Предполагаемый риск")
    def set_moderate(self, request, queryset):
        self._set(request, queryset, "moderate")

    @admin.action(description="Статус → Активная угроза")
    def set_high(self, request, queryset):
        self._set(request, queryset, "high")


@admin.register(AlertScenario)
class AlertScenarioAdmin(admin.ModelAdmin):
    list_display = ("key", "state_badge", "title_ru", "seconds", "activated_at")
    filter_horizontal = ("affected",)
    readonly_fields = ("activated_at",)
    actions = ["turn_on", "turn_off"]

    @admin.display(description="Состояние")
    def state_badge(self, obj):
        return badge("ВКЛЮЧЕНА", "#ef4444") if obj.is_active else badge("выключена", "#64748b")

    @admin.action(description="🚨 Включить тревогу (выберите один сценарий)")
    def turn_on(self, request, queryset):
        if queryset.count() != 1:
            self.message_user(request, "Выберите ровно один сценарий.", level=messages.ERROR)
            return
        scenario = queryset.first()
        scenario.is_active = True
        scenario.activated_at = timezone.now()
        scenario.dyn_lat = scenario.dyn_lng = scenario.dyn_sensors = None  # эпицентр из настроек сценария
        scenario.save()
        self.message_user(request, f"Тревога «{scenario}» включена. Сайт покажет её в течение ~5 секунд.",
                          level=messages.WARNING)

    @admin.action(description="✅ Выключить тревогу")
    def turn_off(self, request, queryset):
        for scenario in AlertScenario.objects.filter(is_active=True):
            scenario.is_active = False
            scenario.save()
        self.message_user(request, "Тревога выключена.")

    def has_add_permission(self, request):
        # на странице три фиксированные кнопки сценариев: землетрясение, пожар, потоп
        return AlertScenario.objects.count() < 3


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ("title_ru", "type", "badge", "severity", "is_published", "created_at")
    list_editable = ("is_published",)
    list_filter = ("type", "severity", "is_published")
    search_fields = ("title_ru", "loc_ru")


@admin.register(SafetyGuide)
class SafetyGuideAdmin(admin.ModelAdmin):
    list_display = ("category", "order", "stage_ru", "title_ru")
    list_editable = ("order",)
    list_filter = ("category",)


@admin.register(Shelter)
class ShelterAdmin(admin.ModelAdmin):
    list_display = ("name", "region", "address", "capacity", "is_ready", "lat", "lng", "order")
    list_editable = ("is_ready", "order")
    list_filter = ("region", "is_ready")


@admin.register(IncidentReport)
class IncidentReportAdmin(admin.ModelAdmin):
    list_display = ("created_at", "incident_type", "location", "contact", "status_badge", "status")
    list_editable = ("status",)
    list_filter = ("status", "incident_type")
    search_fields = ("location", "contact", "description")
    readonly_fields = ("created_at",)

    @admin.display(description="Статус")
    def status_badge(self, obj):
        return badge(obj.get_status_display(), COLORS[obj.status])


@admin.register(SafeCheckin)
class SafeCheckinAdmin(admin.ModelAdmin):
    list_display = ("name", "location", "created_at")
    search_fields = ("name", "location")


@admin.register(Subscriber)
class SubscriberAdmin(admin.ModelAdmin):
    list_display = ("name", "phone", "region", "district", "hazards", "created_at")
    list_filter = ("region",)
    search_fields = ("name", "phone")


@admin.register(LocalPoint)
class LocalPointAdmin(admin.ModelAdmin):
    list_display = ("name_ru", "district", "kind", "status_badge", "status", "note_ru")
    list_editable = ("status",)
    list_filter = ("kind", "status", "district__region", "district")
    search_fields = ("name_ru", "name_tj", "district__name_ru")
    actions = ["set_quiet", "set_moderate", "set_high"]

    @admin.display(description="Цвет")
    def status_badge(self, obj):
        return badge(obj.get_status_display(), COLORS[obj.status])

    @admin.action(description="Статус → Спокойно")
    def set_quiet(self, request, queryset):
        self.message_user(request, f"Обновлено: {queryset.update(status='quiet')}")

    @admin.action(description="Статус → Предполагаемый риск")
    def set_moderate(self, request, queryset):
        self.message_user(request, f"Обновлено: {queryset.update(status='moderate')}")

    @admin.action(description="Статус → Активная угроза")
    def set_high(self, request, queryset):
        self.message_user(request, f"Обновлено: {queryset.update(status='high')}")


@admin.register(SchemeFeature)
class SchemeFeatureAdmin(admin.ModelAdmin):
    list_display = ("__str__", "district", "kind", "order")
    list_filter = ("kind", "district")
    search_fields = ("name_ru", "name_tj", "district__name_ru")


# ---------- Сеть телефонов-сейсмодатчиков ----------

@admin.register(Sensor)
class SensorAdmin(admin.ModelAdmin):
    list_display = ("__str__", "district", "online_badge", "is_safe", "is_virtual", "last_seen", "created_at")
    list_filter = ("is_safe", "is_virtual", "district")
    search_fields = ("name", "token")
    readonly_fields = ("token", "user_agent", "created_at", "last_seen", "safe_at")

    @admin.display(description="В сети")
    def online_badge(self, obj):
        online = (timezone.now() - obj.last_seen).total_seconds() < 20
        return badge("в сети", "#10b981") if online else badge("нет", "#64748b")


@admin.register(QuakeSignal)
class QuakeSignalAdmin(admin.ModelAdmin):
    list_display = ("created_at", "sensor", "peak")
    list_filter = ("sensor__is_virtual",)


@admin.register(QuakeDetection)
class QuakeDetectionAdmin(admin.ModelAdmin):
    list_display = ("created_at", "district", "sensors_count", "max_peak", "is_demo", "lat", "lng")
    list_filter = ("is_demo",)
    actions = ["demo_quake", "reset_network"]

    def changelist_view(self, request, extra_context=None):
        # действия доступны и без выбранных строк
        if "action" in request.POST and request.POST["action"] in ("demo_quake", "reset_network") and not request.POST.getlist("_selected_action"):
            post = request.POST.copy()
            post.setlist("_selected_action", [str(pk) for pk in QuakeDetection.objects.values_list("pk", flat=True)[:1]] or ["0"])
            request.POST = post
        return super().changelist_view(request, extra_context)

    @admin.action(description="💥 Демо-толчок (5 виртуальных телефонов в Душанбе)")
    def demo_quake(self, request, queryset):
        from . import seismic
        detection = seismic.demo_quake()
        if detection:
            self.message_user(request, f"Сеть обнаружила толчок: {detection.sensors_count} датчиков. Тревога включена.", level=messages.WARNING)
        else:
            self.message_user(request, "Тревога уже включена или недавно срабатывала. Сначала сделайте «Сброс сети».", level=messages.ERROR)

    @admin.action(description="↺ Сброс сети (выключить тревогу, убрать демо-датчики)")
    def reset_network(self, request, queryset):
        from . import seismic
        seismic.reset_network()
        self.message_user(request, "Сеть сброшена, тревога выключена.")


@admin.register(HouseCheck)
class HouseCheckAdmin(admin.ModelAdmin):
    list_display = ("created_at", "district", "building_type", "year", "floors", "risk_badge", "readiness")
    list_filter = ("building_type", "district__region", "district")

    @admin.display(description="Риск")
    def risk_badge(self, obj):
        color = "#10b981" if obj.risk < 40 else "#f59e0b" if obj.risk < 65 else "#ef4444"
        return badge(f"{obj.risk}%", color)


@admin.register(TelegramSubscriber)
class TelegramSubscriberAdmin(admin.ModelAdmin):
    list_display = ("first_name", "chat_id", "district", "lang", "is_active", "created_at")
    list_filter = ("is_active", "lang", "district__region")
    search_fields = ("first_name", "chat_id")


@admin.register(TelegramBroadcast)
class TelegramBroadcastAdmin(admin.ModelAdmin):
    list_display = ("created_at", "scenario_key", "is_all_clear", "sent", "activated_at")

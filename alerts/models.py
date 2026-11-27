from django.db import models
from django.utils import timezone

MAP_REGIONS = [
    ("sughd", "Согдийская обл."),
    ("rrp", "РРП и Душанбе"),
    ("khatlon", "Хатлонская обл."),
    ("gbao", "ГБАО"),
]

SHELTER_REGIONS = [
    ("dushanbe", "г. Душанбе"),
    ("rrp", "РРП"),
    ("sughd", "Согдийская обл."),
    ("khatlon", "Хатлонская обл."),
    ("gbao", "ГБАО"),
]

STATUS = [("quiet", "Спокойно"), ("moderate", "Предполагаемый риск"), ("high", "Активная угроза")]
HAZARD = [("none", "Нет угроз"), ("quake", "Землетрясение"), ("fire", "Пожар"), ("flood", "Потоп / сель")]
EVENT_TYPES = [
    ("quake", "Землетрясение"),
    ("fire", "Пожар"),
    ("flood", "Потоп"),
    ("mudslide", "Сель"),
    ("avalanche", "Лавина"),
]
SEVERITY = [
    ("danger", "Опасно (красный)"),
    ("fire", "Пожар (оранжевый)"),
    ("flood", "Вода (голубой)"),
    ("warning", "Внимание (жёлтый)"),
    ("info", "Информация (синий)"),
]
GUIDE_CATEGORIES = [
    ("quake", "Землетрясение"),
    ("fire", "Пожар"),
    ("flood", "Потоп"),
    ("mud", "Сель"),
    ("avalanche", "Лавина"),
]
SCENARIO_KEYS = [("quake", "Землетрясение"), ("fire", "Пожар"), ("flood", "Потоп")]
REPORT_TYPES = [("quake", "Землетрясение / разрушения"), ("fire", "Пожар"), ("flood", "Потоп"), ("mud", "Сель / оползень / лавина")]


class District(models.Model):
    region = models.CharField("Регион на карте", max_length=10, choices=MAP_REGIONS)
    key = models.SlugField("Код", unique=True)
    name_ru = models.CharField("Название (RU)", max_length=100)
    name_tj = models.CharField("Название (TJ)", max_length=100)
    is_capital = models.BooleanField("Столица", default=False)
    status = models.CharField("Статус", max_length=10, choices=STATUS, default="quiet")
    hazard_type = models.CharField("Тип угрозы", max_length=10, choices=HAZARD, default="none")
    metric_ru = models.CharField("Показатель (RU)", max_length=200, blank=True)
    metric_tj = models.CharField("Показатель (TJ)", max_length=200, blank=True)
    pvr_ru = models.CharField("ПВР (RU)", max_length=200, blank=True)
    pvr_tj = models.CharField("ПВР (TJ)", max_length=200, blank=True)
    svg_x = models.FloatField("X на карте")
    svg_y = models.FloatField("Y на карте")
    scheme_km = models.FloatField("Ширина схемы района, км", default=20)
    lat = models.FloatField("Широта (реальная карта)", null=True, blank=True)
    lng = models.FloatField("Долгота (реальная карта)", null=True, blank=True)
    seismic_points = models.PositiveSmallIntegerField("Сейсмичность, баллы (примерно)", default=8)
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    updated_at = models.DateTimeField("Обновлено", auto_now=True)

    class Meta:
        ordering = ["region", "order"]
        verbose_name = "Район на карте"
        verbose_name_plural = "Районы на карте"

    def __str__(self):
        return self.name_ru


class AlertScenario(models.Model):
    key = models.CharField("Сценарий", max_length=10, choices=SCENARIO_KEYS, unique=True)
    svg_x = models.FloatField("Эпицентр X")
    svg_y = models.FloatField("Эпицентр Y")
    svg_radius = models.FloatField("Радиус на карте")
    arrow_end_x = models.FloatField("Стрелка X")
    arrow_end_y = models.FloatField("Стрелка Y")
    color_main = models.CharField("Основной цвет", max_length=9)
    color_sec = models.CharField("Второй цвет", max_length=9)
    seconds = models.PositiveIntegerField("Секунд до прихода волны")
    affected = models.ManyToManyField(District, blank=True, verbose_name="Районы в зоне угрозы")
    radius_label = models.CharField("Подпись радиуса", max_length=30)
    badge_ru = models.CharField("Плашка (RU)", max_length=200)
    badge_tj = models.CharField("Плашка (TJ)", max_length=200)
    title_ru = models.CharField("Заголовок (RU)", max_length=250)
    title_tj = models.CharField("Заголовок (TJ)", max_length=250)
    instruction_ru = models.TextField("Инструкция (RU)")
    instruction_tj = models.TextField("Инструкция (TJ)")
    pop_ru = models.CharField("Население (RU)", max_length=50)
    pop_tj = models.CharField("Население (TJ)", max_length=50)
    districts_ru = models.CharField("Районы текстом (RU)", max_length=250)
    districts_tj = models.CharField("Районы текстом (TJ)", max_length=250)
    response_ru = models.CharField("Силы реагирования (RU)", max_length=100)
    response_tj = models.CharField("Силы реагирования (TJ)", max_length=100)
    is_active = models.BooleanField("Тревога включена", default=False)
    activated_at = models.DateTimeField("Включена в", null=True, blank=True)
    # эпицентр, найденный сетью телефонов (пусто — используется эпицентр из полей выше)
    dyn_lat = models.FloatField("Эпицентр от телефонов: широта", null=True, blank=True)
    dyn_lng = models.FloatField("Эпицентр от телефонов: долгота", null=True, blank=True)
    dyn_sensors = models.PositiveIntegerField("Сработало телефонов", null=True, blank=True)

    class Meta:
        verbose_name = "Сценарий тревоги"
        verbose_name_plural = "Сценарии тревоги"

    def __str__(self):
        return self.get_key_display()

    def save(self, *args, **kwargs):
        # одновременно может быть включена только одна тревога
        if self.is_active:
            if not self.activated_at:
                self.activated_at = timezone.now()
            AlertScenario.objects.exclude(pk=self.pk).filter(is_active=True).update(is_active=False, activated_at=None)
        else:
            self.activated_at = None
            self.dyn_lat = self.dyn_lng = self.dyn_sensors = None
        super().save(*args, **kwargs)


class Event(models.Model):
    type = models.CharField("Тип", max_length=10, choices=EVENT_TYPES)
    badge = models.CharField("Метка", max_length=20)
    title_ru = models.CharField("Заголовок (RU)", max_length=200)
    title_tj = models.CharField("Заголовок (TJ)", max_length=200)
    loc_ru = models.CharField("Место (RU)", max_length=200)
    loc_tj = models.CharField("Место (TJ)", max_length=200)
    severity = models.CharField("Цвет метки", max_length=10, choices=SEVERITY, default="info")
    is_published = models.BooleanField("Показывать", default=True)
    created_at = models.DateTimeField("Время", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Событие в ленте"
        verbose_name_plural = "Оперативная лента"

    def __str__(self):
        return self.title_ru


class SafetyGuide(models.Model):
    category = models.CharField("Категория", max_length=10, choices=GUIDE_CATEGORIES)
    order = models.PositiveSmallIntegerField("Порядок", default=0)
    icon = models.CharField("Иконка FontAwesome", max_length=40)
    stage_ru = models.CharField("Этап (RU)", max_length=100)
    stage_tj = models.CharField("Этап (TJ)", max_length=100)
    title_ru = models.CharField("Заголовок (RU)", max_length=100)
    title_tj = models.CharField("Заголовок (TJ)", max_length=100)
    items_ru = models.TextField("Пункты (RU), каждый с новой строки")
    items_tj = models.TextField("Пункты (TJ), каждый с новой строки")

    class Meta:
        ordering = ["category", "order"]
        verbose_name = "Инструкция «Что делать»"
        verbose_name_plural = "Инструкции «Что делать»"

    def __str__(self):
        return f"{self.get_category_display()}: {self.title_ru}"


class Shelter(models.Model):
    region = models.CharField("Регион", max_length=10, choices=SHELTER_REGIONS)
    name = models.CharField("Название", max_length=200)
    address = models.CharField("Адрес", max_length=200)
    capacity = models.PositiveIntegerField("Вместимость, чел.")
    is_ready = models.BooleanField("Готов", default=True)
    lat = models.FloatField("Широта", null=True, blank=True)
    lng = models.FloatField("Долгота", null=True, blank=True)
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["order"]
        verbose_name = "Пункт временного размещения"
        verbose_name_plural = "Пункты временного размещения (ПВР)"

    def __str__(self):
        return self.name


class Subscriber(models.Model):
    name = models.CharField("ФИО", max_length=120)
    phone = models.CharField("Телефон", max_length=30)
    region = models.CharField("Регион", max_length=20)
    district = models.CharField("Город / район", max_length=120, blank=True)
    hazards = models.CharField("Типы угроз", max_length=100, blank=True)
    created_at = models.DateTimeField("Дата", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Подписчик"
        verbose_name_plural = "Подписчики SMS/Push"

    def __str__(self):
        return f"{self.name} ({self.phone})"


class IncidentReport(models.Model):
    STATUS = [("new", "Новое"), ("in_work", "В работе"), ("closed", "Закрыто"), ("rejected", "Отклонено")]
    contact = models.CharField("Имя и телефон", max_length=150)
    incident_type = models.CharField("Тип ЧС", max_length=10, choices=REPORT_TYPES)
    location = models.CharField("Место", max_length=200)
    description = models.TextField("Описание", blank=True)
    status = models.CharField("Статус", max_length=10, choices=STATUS, default="new")
    created_at = models.DateTimeField("Получено", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Сообщение о ЧС"
        verbose_name_plural = "Сообщения о ЧС от жителей"

    def __str__(self):
        return f"{self.get_incident_type_display()} — {self.location}"


class SafeCheckin(models.Model):
    name = models.CharField("ФИО", max_length=120)
    location = models.CharField("Местонахождение / ПВР", max_length=200, blank=True)
    created_at = models.DateTimeField("Время", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Отметка «Я в безопасности»"
        verbose_name_plural = "Отметки «Я в безопасности»"

    def __str__(self):
        return self.name


# ---------- 2-й уровень карты: схема района (улицы, сёла, ПВР, датчики) ----------

FEATURE_KINDS = [
    ("river", "Река / водохранилище"),
    ("canal", "Канал"),
    ("highway", "Трасса / магистраль"),
    ("avenue", "Проспект"),
    ("street", "Улица"),
    ("lane", "Квартальная сетка (без подписи)"),
    ("railway", "Железная дорога"),
]

POINT_KINDS = [
    ("center", "Центр района / города"),
    ("mahalla", "Махалля / микрорайон"),
    ("village", "Село (кишлак)"),
    ("jamoat", "Джамоат"),
    ("landmark", "Объект (ГЭС, мост, памятник)"),
    ("bridge", "Мост"),
    ("pvr", "ПВР — пункт сбора"),
    ("school", "Школа (резервный ПВР)"),
    ("hospital", "Больница"),
    ("sensor", "Датчик / станция мониторинга"),
]


class SchemeFeature(models.Model):
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="features", verbose_name="Район")
    kind = models.CharField("Тип линии", max_length=10, choices=FEATURE_KINDS)
    name_ru = models.CharField("Название (RU)", max_length=150, blank=True)
    name_tj = models.CharField("Название (TJ)", max_length=150, blank=True)
    path = models.TextField("SVG-путь (d), схема 1000×600")
    mid_x = models.FloatField("X середины", default=500)
    mid_y = models.FloatField("Y середины", default=300)
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["district", "order"]
        verbose_name = "Линия на схеме района"
        verbose_name_plural = "Улицы, дороги и реки районов"

    def __str__(self):
        return f"{self.district}: {self.name_ru or self.get_kind_display()}"


class LocalPoint(models.Model):
    district = models.ForeignKey(District, on_delete=models.CASCADE, related_name="points", verbose_name="Район")
    kind = models.CharField("Тип точки", max_length=10, choices=POINT_KINDS)
    name_ru = models.CharField("Название (RU)", max_length=150)
    name_tj = models.CharField("Название (TJ)", max_length=150)
    status = models.CharField("Статус", max_length=10, choices=STATUS, default="quiet")
    x = models.FloatField("X на схеме (0–1000)")
    y = models.FloatField("Y на схеме (0–600)")
    note_ru = models.CharField("Примечание (RU)", max_length=200, blank=True)
    note_tj = models.CharField("Примечание (TJ)", max_length=200, blank=True)
    order = models.PositiveSmallIntegerField("Порядок", default=0)

    class Meta:
        ordering = ["district", "order"]
        verbose_name = "Точка на схеме района"
        verbose_name_plural = "Сёла, махалли, ПВР и датчики районов"

    def __str__(self):
        return f"{self.district}: {self.name_ru}"


# ---------- Сеть телефонов-сейсмодатчиков ----------

class Sensor(models.Model):
    token = models.CharField("Код устройства", max_length=64, unique=True)
    name = models.CharField("Имя", max_length=80, blank=True)
    lat = models.FloatField("Широта", null=True, blank=True)
    lng = models.FloatField("Долгота", null=True, blank=True)
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Ближайший район")
    user_agent = models.CharField("Браузер", max_length=200, blank=True)
    is_virtual = models.BooleanField("Демо-датчик", default=False)
    is_safe = models.BooleanField("В безопасности", default=False)
    safe_at = models.DateTimeField("Отметился", null=True, blank=True)
    created_at = models.DateTimeField("Подключён", default=timezone.now)
    last_seen = models.DateTimeField("Последний сигнал", default=timezone.now)

    class Meta:
        ordering = ["-last_seen"]
        verbose_name = "Телефон-датчик"
        verbose_name_plural = "Телефоны-датчики"

    def __str__(self):
        return self.name or f"Датчик {self.token[:6]}"


class QuakeSignal(models.Model):
    sensor = models.ForeignKey(Sensor, on_delete=models.CASCADE, related_name="signals", verbose_name="Датчик")
    peak = models.FloatField("Пик ускорения, м/с²")
    created_at = models.DateTimeField("Время", default=timezone.now, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Толчок с телефона"
        verbose_name_plural = "Толчки с телефонов"

    def __str__(self):
        return f"{self.sensor}: {self.peak:.1f} м/с²"


class QuakeDetection(models.Model):
    lat = models.FloatField("Широта эпицентра")
    lng = models.FloatField("Долгота эпицентра")
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Район")
    sensors_count = models.PositiveIntegerField("Сработало датчиков")
    max_peak = models.FloatField("Макс. пик, м/с²")
    is_demo = models.BooleanField("Демо", default=False)
    created_at = models.DateTimeField("Обнаружено", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Землетрясение, найденное сетью"
        verbose_name_plural = "Землетрясения, найденные сетью телефонов"

    def __str__(self):
        return f"{self.created_at:%d.%m %H:%M:%S} — {self.sensors_count} датчиков"


# ---------- «Проверь свой дом» ----------

BUILDING_TYPES = [
    ("panel", "Панельный дом 5–9 эт. (1960–1990)"),
    ("brick_old", "Кирпичный многоэтажный дом до 1990 г."),
    ("monolith", "Монолит / каркас, построен после 2000 г."),
    ("adobe", "Частный дом из самана / глины"),
    ("private_brick", "Частный кирпичный дом без сейсмопояса"),
    ("private_new", "Частный дом с армопоясом (сейсмопоясом)"),
]


class HouseCheck(models.Model):
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, verbose_name="Район")
    building_type = models.CharField("Тип дома", max_length=15, choices=BUILDING_TYPES)
    year = models.PositiveSmallIntegerField("Год постройки", null=True, blank=True)
    floors = models.PositiveSmallIntegerField("Этажей", null=True, blank=True)
    risk = models.PositiveSmallIntegerField("Риск, %")
    readiness = models.PositiveSmallIntegerField("Готовность семьи, %")
    created_at = models.DateTimeField("Дата", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Проверка дома"
        verbose_name_plural = "Проверки «Проверь свой дом»"

    def __str__(self):
        return f"{self.district} — {self.get_building_type_display()} — риск {self.risk}%"


# ---------- Telegram-бот ----------

class TelegramSubscriber(models.Model):
    chat_id = models.BigIntegerField("Chat ID", unique=True)
    first_name = models.CharField("Имя", max_length=120, blank=True)
    lang = models.CharField("Язык", max_length=2, default="RU")
    district = models.ForeignKey(District, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Район")
    is_active = models.BooleanField("Подписан", default=True)
    created_at = models.DateTimeField("Дата", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "Подписчик Telegram"
        verbose_name_plural = "Подписчики Telegram-бота"

    def __str__(self):
        return f"{self.first_name or self.chat_id} ({self.district or 'район не выбран'})"


class TelegramBroadcast(models.Model):
    scenario_key = models.CharField("Сценарий", max_length=10)
    activated_at = models.DateTimeField("Тревога включена в")
    is_all_clear = models.BooleanField("Отбой", default=False)
    sent = models.PositiveIntegerField("Отправлено", default=0)
    created_at = models.DateTimeField("Разослано", default=timezone.now)

    class Meta:
        ordering = ["-created_at"]
        unique_together = [("scenario_key", "activated_at", "is_all_clear")]
        verbose_name = "Рассылка в Telegram"
        verbose_name_plural = "Рассылки в Telegram"

    def __str__(self):
        return f"{'Отбой' if self.is_all_clear else 'Тревога'} {self.scenario_key} — {self.sent} чел."

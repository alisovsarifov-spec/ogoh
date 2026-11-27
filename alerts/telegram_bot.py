"""Telegram-бот «Огоҳ»: подписка на район, рассылка тревог и отбоя, «Я в безопасности», ближайший ПВР.

Работает через обычный HTTP (urllib), без дополнительных библиотек. Запуск: python manage.py run_bot
Токен бота — переменная окружения TELEGRAM_BOT_TOKEN (получить у @BotFather).
"""
import json
import time
import urllib.error
import urllib.request

from django.conf import settings
from django.db import close_old_connections

from .models import AlertScenario, District, SafeCheckin, Shelter, TelegramBroadcast, TelegramSubscriber
from .seismic import km_between

REGIONS = [("sughd", "Согд", "Суғд"), ("rrp", "Душанбе и РРП", "Душанбе ва НТҶ"),
           ("khatlon", "Хатлон", "Хатлон"), ("gbao", "ГБАО", "ВМКБ")]

TXT = {
    "RU": {
        "hello": "Ассалому алайкум! Я бот системы оповещения «Огоҳ».\nПришлю тревогу, если в вашем районе землетрясение, пожар или сель.\n\nВыберите регион:",
        "district": "Выберите район:", "done": "✅ Готово! Вы подписаны на оповещения: <b>{d}</b>.",
        "menu": ["🚨 Статус", "📍 Ближайший ПВР", "🏠 Проверь свой дом", "⚙️ Сменить район", "🌐 Забон: тоҷикӣ", "🔕 Отписаться"],
        "calm": "✅ Сейчас тревоги нет. Ваш район: <b>{d}</b> — {s}.", "status": {"quiet": "спокойно", "moderate": "есть риск", "high": "активная угроза"},
        "send_loc": "Отправьте свою геолокацию — я найду ближайший ПВР.", "loc_btn": "📍 Отправить геолокацию",
        "nearest": "🏕 Ближайший ПВР: <b>{n}</b>\n{a}\n≈ {k} км от вас", "no_shelters": "ПВР с координатами пока не добавлены.",
        "check": "Проверьте, насколько ваш дом устойчив к землетрясению:\n{u}", "bye": "🔕 Вы отписались. Чтобы вернуться — /start",
        "alert": "🚨 <b>ЭКСТРЕННАЯ ТРЕВОГА</b>\n\n<b>{t}</b>\n{b}\n\n{i}", "your_zone": "\n\n⚠️ <b>Ваш район ({d}) в зоне угрозы!</b>",
        "safe_btn": "✅ Я в безопасности", "safe_ok": "Отмечено: вы в безопасности. Берегите себя!",
        "all_clear": "✅ <b>Отбой тревоги.</b> Ситуация под контролем. Следуйте указаниям спасателей.",
        "site": "🗺 Карта: {u}", "help": "Команды: /start — подписка, /status — статус, /pvr — ближайший ПВР, /stop — отписаться",
    },
    "TJ": {
        "hello": "Ассалому алайкум! Ман боти системаи огоҳкунии «Огоҳ» ҳастам.\nАгар дар ноҳияи шумо заминларза, сӯхтор ё сел бошад, огоҳӣ мефиристам.\n\nМинтақаро интихоб кунед:",
        "district": "Ноҳияро интихоб кунед:", "done": "✅ Тайёр! Шумо ба огоҳиҳо обуна шудед: <b>{d}</b>.",
        "menu": ["🚨 Вазъият", "📍 НҶМ-и наздик", "🏠 Хонаатро санҷ", "⚙️ Ивази ноҳия", "🌐 Язык: русский", "🔕 Бекор кардан"],
        "calm": "✅ Ҳоло огоҳӣ нест. Ноҳияи шумо: <b>{d}</b> — {s}.", "status": {"quiet": "ором", "moderate": "хатар ҳаст", "high": "хатари фаъол"},
        "send_loc": "Ҷойгиршавии худро фиристед — ман НҶМ-и наздиктаринро меёбам.", "loc_btn": "📍 Фиристодани ҷойгиршавӣ",
        "nearest": "🏕 НҶМ-и наздиктарин: <b>{n}</b>\n{a}\n≈ {k} км аз шумо", "no_shelters": "НҶМ бо координатҳо ҳоло илова нашудааст.",
        "check": "Санҷед, ки хонаи шумо ба заминларза чӣ қадар устувор аст:\n{u}", "bye": "🔕 Шумо обунаро бекор кардед. Барои бозгашт — /start",
        "alert": "🚨 <b>ОГОҲИИ ФАВРӢ</b>\n\n<b>{t}</b>\n{b}\n\n{i}", "your_zone": "\n\n⚠️ <b>Ноҳияи шумо ({d}) дар минтақаи хатар аст!</b>",
        "safe_btn": "✅ Ман дар амон ҳастам", "safe_ok": "Қайд шуд: шумо дар амон ҳастед. Эҳтиёт бошед!",
        "all_clear": "✅ <b>Огоҳӣ бекор шуд.</b> Вазъият зери назорат аст. Ба дастурҳои наҷотдиҳандагон амал кунед.",
        "site": "🗺 Харита: {u}", "help": "Фармонҳо: /start — обуна, /status — вазъият, /pvr — НҶМ, /stop — бекор кардан",
    },
}


class Bot:
    def __init__(self, token, site_url="", log=print):
        self.api = f"https://api.telegram.org/bot{token}/"
        self.site = site_url.rstrip("/")
        self.log = log
        self.offset = 0

    # ---------- Telegram API ----------
    def call(self, method, **params):
        data = json.dumps(params).encode()
        req = urllib.request.Request(self.api + method, data=data, headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=40) as resp:
                return json.loads(resp.read().decode()).get("result")
        except urllib.error.HTTPError as e:
            self.log(f"Telegram {method}: {e.code} {e.read().decode()[:200]}")
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            self.log(f"Нет связи с Telegram ({method}): {e}")
        return None

    def send(self, chat_id, text, **extra):
        return self.call("sendMessage", chat_id=chat_id, text=text, parse_mode="HTML", disable_web_page_preview=True, **extra)

    def menu(self, lang):
        b = TXT[lang]["menu"]
        return {"keyboard": [[b[0], b[1]], [b[2], b[3]], [b[4], b[5]]], "resize_keyboard": True}

    # ---------- диалог ----------
    def ask_region(self, chat_id, lang, text=None):
        rows = [[{"text": (r[1] if lang == "RU" else r[2]), "callback_data": f"reg:{r[0]}"}] for r in REGIONS]
        self.send(chat_id, text or TXT[lang]["hello"], reply_markup={"inline_keyboard": rows})

    def ask_district(self, chat_id, lang, region):
        items = list(District.objects.filter(region=region))
        rows, row = [], []
        for d in items:
            row.append({"text": d.name_ru if lang == "RU" else d.name_tj, "callback_data": f"dist:{d.key}"})
            if len(row) == 2:
                rows.append(row)
                row = []
        if row:
            rows.append(row)
        self.send(chat_id, TXT[lang]["district"], reply_markup={"inline_keyboard": rows})

    def status(self, sub):
        lang = sub.lang
        active = AlertScenario.objects.filter(is_active=True).first()
        if active:
            self.send(sub.chat_id, self.alert_text(active, sub), reply_markup=self.safe_markup(lang))
            return
        d = sub.district
        self.send(sub.chat_id, TXT[lang]["calm"].format(
            d=(d.name_ru if lang == "RU" else d.name_tj) if d else "—",
            s=TXT[lang]["status"].get(d.status, "") if d else ""))

    def nearest_shelter(self, sub, lat, lng):
        lang = sub.lang
        found = [(km_between(lat, lng, s.lat, s.lng), s) for s in Shelter.objects.filter(is_ready=True).exclude(lat=None)]
        if not found:
            self.send(sub.chat_id, TXT[lang]["no_shelters"], reply_markup=self.menu(lang))
            return
        km, s = min(found, key=lambda x: x[0])
        self.send(sub.chat_id, TXT[lang]["nearest"].format(n=s.name, a=s.address, k=round(km, 1)), reply_markup=self.menu(lang))
        self.call("sendLocation", chat_id=sub.chat_id, latitude=s.lat, longitude=s.lng)

    def handle_message(self, msg):
        chat = msg["chat"]["id"]
        sub, created = TelegramSubscriber.objects.get_or_create(chat_id=chat, defaults={
            "first_name": msg.get("from", {}).get("first_name", "")[:120]})
        lang = sub.lang
        text = (msg.get("text") or "").strip()
        menu_ru, menu_tj = TXT["RU"]["menu"], TXT["TJ"]["menu"]

        def is_btn(i):
            return text in (menu_ru[i], menu_tj[i])

        if "location" in msg:
            self.nearest_shelter(sub, msg["location"]["latitude"], msg["location"]["longitude"])
        elif text.startswith("/start") or created:
            sub.is_active = True
            sub.save(update_fields=["is_active"])
            self.ask_region(chat, lang)
        elif text == "/status" or is_btn(0):
            self.status(sub)
        elif text == "/pvr" or is_btn(1):
            self.send(chat, TXT[lang]["send_loc"], reply_markup={
                "keyboard": [[{"text": TXT[lang]["loc_btn"], "request_location": True}]], "resize_keyboard": True, "one_time_keyboard": True})
        elif is_btn(2):
            self.send(chat, TXT[lang]["check"].format(u=f"{self.site}/check/" if self.site else "/check/"))
        elif is_btn(3):
            self.ask_region(chat, lang, TXT[lang]["district"])
        elif is_btn(4):
            sub.lang = "TJ" if lang == "RU" else "RU"
            sub.save(update_fields=["lang"])
            self.send(chat, "✅", reply_markup=self.menu(sub.lang))
        elif text == "/stop" or is_btn(5):
            sub.is_active = False
            sub.save(update_fields=["is_active"])
            self.send(chat, TXT[lang]["bye"], reply_markup={"remove_keyboard": True})
        else:
            self.send(chat, TXT[lang]["help"], reply_markup=self.menu(lang))

    def handle_callback(self, cb):
        chat = cb["message"]["chat"]["id"]
        sub, _ = TelegramSubscriber.objects.get_or_create(chat_id=chat)
        lang, data = sub.lang, cb.get("data", "")
        if data.startswith("reg:"):
            self.ask_district(chat, lang, data[4:])
        elif data.startswith("dist:"):
            sub.district = District.objects.filter(key=data[5:]).first()
            sub.is_active = True
            sub.save(update_fields=["district", "is_active"])
            name = (sub.district.name_ru if lang == "RU" else sub.district.name_tj) if sub.district else "—"
            text = TXT[lang]["done"].format(d=name)
            if self.site:
                text += "\n" + TXT[lang]["site"].format(u=self.site + "/")
            self.send(chat, text, reply_markup=self.menu(lang))
        elif data == "safe":
            SafeCheckin.objects.create(name=f"Telegram: {sub.first_name or sub.chat_id}",
                                       location=sub.district.name_ru if sub.district else "Telegram")
            self.call("answerCallbackQuery", callback_query_id=cb["id"], text=TXT[lang]["safe_ok"])
            self.send(chat, TXT[lang]["safe_ok"])
            return
        self.call("answerCallbackQuery", callback_query_id=cb["id"])

    # ---------- рассылка тревог ----------
    def safe_markup(self, lang):
        return {"inline_keyboard": [[{"text": TXT[lang]["safe_btn"], "callback_data": "safe"}]]}

    def affected_keys(self, scenario):
        if scenario.dyn_lat is not None:
            radius = 120
            digits = "".join(ch for ch in scenario.radius_label if ch.isdigit())
            if digits:
                radius = int(digits)
            return {d.key for d in District.objects.exclude(lat=None)
                    if km_between(scenario.dyn_lat, scenario.dyn_lng, d.lat, d.lng) <= radius}
        return set(scenario.affected.values_list("key", flat=True))

    def alert_text(self, scenario, sub):
        lang = sub.lang
        title = scenario.title_ru if lang == "RU" else scenario.title_tj
        badge = scenario.badge_ru if lang == "RU" else scenario.badge_tj
        if scenario.dyn_lat is not None:
            badge = (f"Толчки поймали {scenario.dyn_sensors} телефонов сети «Огоҳ»" if lang == "RU"
                     else f"Ларзишро {scenario.dyn_sensors} телефони шабакаи «Огоҳ» сабт кард")
        text = TXT[lang]["alert"].format(t=title, b=badge, i=scenario.instruction_ru if lang == "RU" else scenario.instruction_tj)
        if sub.district and sub.district.key in self.affected_keys(scenario):
            text += TXT[lang]["your_zone"].format(d=sub.district.name_ru if lang == "RU" else sub.district.name_tj)
        if self.site:
            text += "\n\n" + TXT[lang]["site"].format(u=self.site + "/")
        return text

    def broadcast(self):
        active = AlertScenario.objects.filter(is_active=True).first()
        subs = TelegramSubscriber.objects.filter(is_active=True).select_related("district")
        if active and active.activated_at:
            log, created = TelegramBroadcast.objects.get_or_create(
                scenario_key=active.key, activated_at=active.activated_at, is_all_clear=False)
            if created:
                for sub in subs:
                    if self.send(sub.chat_id, self.alert_text(active, sub), reply_markup=self.safe_markup(sub.lang)):
                        log.sent += 1
                log.save(update_fields=["sent"])
                self.log(f"Тревога «{active.key}» разослана: {log.sent} чел.")
        elif not active:
            last = TelegramBroadcast.objects.filter(is_all_clear=False).first()
            if last and not TelegramBroadcast.objects.filter(scenario_key=last.scenario_key, activated_at=last.activated_at,
                                                             is_all_clear=True).exists():
                clear = TelegramBroadcast.objects.create(scenario_key=last.scenario_key, activated_at=last.activated_at, is_all_clear=True)
                for sub in subs:
                    if self.send(sub.chat_id, TXT[sub.lang]["all_clear"], reply_markup=self.menu(sub.lang)):
                        clear.sent += 1
                clear.save(update_fields=["sent"])
                self.log(f"Отбой разослан: {clear.sent} чел.")

    # ---------- основной цикл ----------
    def run(self):
        me = self.call("getMe")
        if not me:
            raise RuntimeError("Не удалось подключиться к Telegram. Проверьте TELEGRAM_BOT_TOKEN и интернет.")
        self.log(f"Бот @{me.get('username')} запущен. Ctrl+C — остановить.")
        # не рассылать старую тревогу, которая шла до запуска бота
        active = AlertScenario.objects.filter(is_active=True).first()
        if active and active.activated_at:
            TelegramBroadcast.objects.get_or_create(scenario_key=active.key, activated_at=active.activated_at, is_all_clear=False)
        while True:
            close_old_connections()
            updates = self.call("getUpdates", offset=self.offset, timeout=3, allowed_updates=["message", "callback_query"]) or []
            for upd in updates:
                self.offset = upd["update_id"] + 1
                try:
                    if "message" in upd:
                        self.handle_message(upd["message"])
                    elif "callback_query" in upd:
                        self.handle_callback(upd["callback_query"])
                except Exception as e:  # одна ошибка не должна останавливать бота
                    self.log(f"Ошибка обработки: {e!r}")
            try:
                self.broadcast()
            except Exception as e:
                self.log(f"Ошибка рассылки: {e!r}")
            if not updates:
                time.sleep(0.5)


def run_from_settings(log=print):
    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "")
    if not token:
        raise RuntimeError("Задайте TELEGRAM_BOT_TOKEN (переменная окружения). Токен выдаёт @BotFather в Telegram.")
    Bot(token, getattr(settings, "OGOH_SITE_URL", ""), log=log).run()


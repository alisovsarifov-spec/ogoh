"""«Проверь свой дом»: примерная оценка сейсмического риска жилья и готовности семьи.

Это учебная модель для демонстрации, а не инженерная экспертиза: риск считается из
уязвимости типа дома (с поправками) и сейсмичности района (баллы MSK-64, правятся в админке).
"""
from .models import District, Shelter
from .seismic import km_between

# уязвимость типа дома: 0 — очень устойчивый, 1 — очень уязвимый
VULN = {"panel": .45, "brick_old": .6, "monolith": .3, "adobe": .9, "private_brick": .7, "private_new": .35}

TYPE_NAMES = {
    "panel": ("Панельный дом 5–9 эт. (1960–1990)", "Хонаи панелӣ 5–9 ошёна (1960–1990)"),
    "brick_old": ("Кирпичный многоэтажный дом до 1990 г.", "Хонаи бисёрошёнаи хиштӣ то соли 1990"),
    "monolith": ("Монолит / каркас после 2000 г.", "Монолит / каркас пас аз соли 2000"),
    "adobe": ("Частный дом из самана / глины", "Хонаи хусусӣ аз хишти хом / гил"),
    "private_brick": ("Частный кирпичный дом без сейсмопояса", "Хонаи хусусии хиштӣ бе камарбанди сейсмикӣ"),
    "private_new": ("Частный дом с армопоясом", "Хонаи хусусӣ бо камарбанди арматурӣ"),
}

CHECKLIST = {
    "bag": ("Собран тревожный рюкзак", "Ҷузвдони изтирорӣ омода аст"),
    "pvr": ("Знаю свой ПВР и дорогу к нему", "НҶМ-и худ ва роҳи онро медонам"),
    "gas": ("Знаю, где перекрыть газ, воду и свет", "Медонам, ки газ, об ва барқро аз куҷо хомӯш кунам"),
    "plan": ("У семьи есть план: где встречаемся", "Оила нақша дорад: дар куҷо вомехӯрем"),
    "furniture": ("Шкафы и тяжёлая мебель закреплены", "Ҷевонҳо ва мебели вазнин маҳкам карда шудаанд"),
}

TIPS_BY_TYPE = {
    "panel": (["Безопаснее всего у несущей стены и во внутренних углах, подальше от окон.",
               "Не выбегайте на лестницу во время толчков — выходите после, лифтом не пользуйтесь."],
              ["Бехатартарин ҷой — назди девори бордор ва кунҷҳои дарунӣ, дур аз тирезаҳо.",
               "Ҳангоми ларзиш ба зинапоя надавед — баъд бароед, аз лифт истифода набаред."]),
    "brick_old": (["Старые кирпичные дома уязвимы: проверьте трещины над окнами и дверями.",
                   "При толчках укройтесь в дверном проёме несущей стены или под крепким столом."],
                  ["Хонаҳои кӯҳнаи хиштӣ осебпазиранд: тарқишҳои болои тиреза ва дарҳоро санҷед.",
                   "Ҳангоми ларзиш дар чаҳорчӯбаи дари девори бордор ё зери мизи мустаҳкам паноҳ баред."]),
    "monolith": (["Каркасные дома устойчивее, но опасны падающие стёкла и мебель.",
                  "Высоко живёте? Оставайтесь внутри, укройтесь у колонны или несущей стены."],
                 ["Хонаҳои каркасӣ устувортаранд, аммо шиша ва мебели афтанда хатарнок аст.",
                  "Дар ошёнаи баланд? Дар дарун монед, назди сутун ё девори бордор паноҳ баред."]),
    "adobe": (["Саманные дома разрушаются первыми: при первых толчках сразу выходите во двор.",
               "Тяжёлую крышу и балки стоит укрепить; спальное место — подальше от стен."],
              ["Хонаҳои хишти хом аввал фурӯ мерезанд: бо ларзиши аввал фавран ба ҳавлӣ бароед.",
               "Боми вазнин ва болорҳоро мустаҳкам кунед; ҷойи хоб — дур аз деворҳо."]),
    "private_brick": (["Без сейсмопояса стены могут разойтись: подумайте об усилении при ремонте.",
                       "Знайте самый короткий путь во двор, не загромождайте выход."],
                      ["Бе камарбанди сейсмикӣ деворҳо метавонанд ҷудо шаванд: ҳангоми таъмир мустаҳкам кунед.",
                       "Роҳи кӯтоҳтарини ҳавлиро донед, баромадро банд накунед."]),
    "private_new": (["Армопояс сильно снижает риск — хорошо! Закрепите мебель и газовые баллоны.",
                     "Держите во дворе открытое место, куда семья выйдет при толчках."],
                    ["Камарбанди арматурӣ хатарро хеле кам мекунад — хуб! Мебел ва баллонҳои газро маҳкам кунед.",
                     "Дар ҳавлӣ ҷойи кушода нигоҳ доред, ки оила ҳангоми ларзиш барояд."]),
}

LEVELS = {
    "low": ("Низкий риск", "Хатари паст"),
    "mid": ("Средний риск", "Хатари миёна"),
    "high": ("Высокий риск", "Хатари баланд"),
}


def _int(value, lo, hi):
    try:
        v = int(value)
    except (TypeError, ValueError):
        return None
    return v if lo <= v <= hi else None


def evaluate(data):
    """data: district, type, year, floors, cracks, walls_removed, checklist[] → результат RU/TJ."""
    btype = data.get("type")
    district = District.objects.filter(key=data.get("district")).first()
    if btype not in VULN or not district:
        return None
    year = _int(data.get("year"), 1900, 2030)
    floors = _int(data.get("floors"), 1, 60)

    vuln = VULN[btype]
    reasons = []  # (RU, TJ)
    if year and year < 1970:
        vuln += .1
        reasons.append(("дом построен до 1970 г.", "хона то соли 1970 сохта шудааст"))
    if floors and floors >= 10 and btype in ("panel", "brick_old", "monolith"):
        vuln += .05
        reasons.append(("10 и больше этажей", "10 ва зиёда ошёна"))
    if data.get("cracks"):
        vuln += .15
        reasons.append(("есть трещины в стенах", "дар деворҳо тарқиш ҳаст"))
    if data.get("walls_removed"):
        vuln += .15
        reasons.append(("перепланировка: снесены стены", "азнавсозӣ: деворҳо вайрон карда шудаанд"))
    vuln = min(vuln, 1)
    hazard = max(0, min(1, (district.seismic_points - 6) / 3))
    risk = round((vuln * .65 + hazard * .35) * 100)
    level = "low" if risk < 40 else "mid" if risk < 65 else "high"
    reasons.insert(0, (f"сейсмичность района ≈ {district.seismic_points} баллов",
                       f"сейсмикии ноҳия ≈ {district.seismic_points} балл"))
    reasons.insert(0, (TYPE_NAMES[btype][0].lower(), TYPE_NAMES[btype][1].lower()))

    checked = [k for k in data.get("checklist", []) if k in CHECKLIST]
    readiness = round(len(set(checked)) / len(CHECKLIST) * 100)
    todo = [CHECKLIST[k] for k in CHECKLIST if k not in checked]

    shelters = []
    if district.lat is not None:
        found = [(km_between(district.lat, district.lng, s.lat, s.lng), s)
                 for s in Shelter.objects.filter(is_ready=True).exclude(lat=None)]
        shelters = [{"name": s.name, "addr": s.address, "km": round(km, 1), "lat": s.lat, "lng": s.lng}
                    for km, s in sorted(found, key=lambda x: x[0])[:2]]

    tips_ru, tips_tj = TIPS_BY_TYPE[btype]
    result = {
        "risk": risk, "level": level, "readiness": readiness, "shelters": shelters,
        "district": {"RU": district.name_ru, "TJ": district.name_tj},
        "RU": {"level": LEVELS[level][0], "reasons": [r[0] for r in reasons], "tips": tips_ru,
               "todo": [t[0] for t in todo]},
        "TJ": {"level": LEVELS[level][1], "reasons": [r[1] for r in reasons], "tips": tips_tj,
               "todo": [t[1] for t in todo]},
    }
    return result, {"district": district, "building_type": btype, "year": year, "floors": floors,
                    "risk": risk, "readiness": readiness}

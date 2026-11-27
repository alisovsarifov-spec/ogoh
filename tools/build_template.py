"""Собирает alerts/templates/alerts/index.html из исходной страницы точечными заменами.

Дизайн, разметка, карта и логика страницы остаются как были. Меняются только:
1) название (страница не выдаёт себя за официальный сайт КЧС);
2) убраны кнопка «Тест тревоги» и переключатель сценариев для посетителей;
3) данные берутся из базы, формы сохраняются, тревогу включает админ.
Запуск: python tools/build_template.py путь/к/исходной.html
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src_path = Path(sys.argv[1])
out = src_path.read_text(encoding="utf-8")


def rep(old, new):
    global out
    assert old in out, "не найдено: " + old[:80]
    out = out.replace(old, new, 1)


# 1. Название
rep('<title>КЧС РТ — Единая система оповещения и мониторинга ЧС Таджикистана</title>',
    '<title>Огоҳ — система оповещения и мониторинга ЧС (прототип)</title>')
rep('leading-none mt-0.5">КЧС РТ</span>', 'leading-none mt-0.5">ОГОҲ</span>')
rep('id="header-title">КЧС РТ • СИСТЕМА ОПОВЕЩЕНИЯ</span>', 'id="header-title">ОГОҲ • СИСТЕМА ОПОВЕЩЕНИЯ</span>')
rep('id="header-subtitle">Кумитаи ҳолатҳои фавқулодда ва мудофиаи граждании назди Ҳукумати Ҷумҳурии Тоҷикистон</p>',
    'id="header-subtitle">Студенческий прототип системы оповещения о ЧС • Душанбе</p>')
rep('id="alert-tag">ЭКСТРЕННАЯ ТРЕВОГА КЧС РТ</span>', 'id="alert-tag">ЭКСТРЕННАЯ ТРЕВОГА</span>')
rep('id="track-lbl-response">Силы КЧС РТ:</span>', 'id="track-lbl-response">Спасательные силы:</span>')
rep('id="action-report-sub">Передать срочное сообщение в дежурную часть КЧС (112) с координатами</p>',
    'id="action-report-sub">Передать срочное сообщение диспетчеру системы с координатами</p>')
rep('id="checklist-sub">Официальные алгоритмы защиты населения КЧС Республики Таджикистан</p>',
    'id="checklist-sub">Памятки по действиям населения при ЧС</p>')
rep('shadow-md shrink-0">КЧС</div>', 'shadow-md shrink-0">ОГОҲ</div>')
rep('id="foot-title">Кумитаи ҳолатҳои фавқулодда ва мудофиаи граждании назди Ҳукумати Ҷумҳурии Тоҷикистон</p>',
    'id="foot-title">Огоҳ — студенческий IT-проект (прототип)</p>')
rep('<p class="text-[11px] text-slate-500">734013, Ҷумҳурии Тоҷикистон, шаҳри Душанбе, кӯчаи Лоҳутӣ 26</p>',
    '<p class="text-[11px] text-slate-500">Не является официальным сервисом КЧС РТ. Данные демонстрационные.</p>')
rep('<b class="text-white">112 / (+992 37) 223-13-31</b>', '<b class="text-white">112</b>')
rep('\n                <span>E-mail: <b class="text-white">info@kchs.tj</b></span>', '')
rep('<p class="text-xs text-slate-400">Информация немедленно поступает в республиканский диспетчерский центр КЧС РТ (112).</p>',
    '<p class="text-xs text-slate-400">Сообщение получит диспетчер системы. При угрозе жизни сразу звоните 112.</p>')
rep('font-bold shadow-lg">Отправить в КЧС</button>', 'font-bold shadow-lg">Отправить</button>')
rep('Зарегистрируйте отметку в единой базе КЧС РТ для информирования',
    'Зарегистрируйте отметку в базе системы для информирования')
rep('headerTitle: "КЧС РТ • СИСТЕМА ОПОВЕЩЕНИЯ"', 'headerTitle: "ОГОҲ • СИСТЕМА ОПОВЕЩЕНИЯ"')
rep('headerSub: "Кумитаи ҳолатҳои фавқулодда ва мудофиаи граждании назди Ҳукумати Ҷумҳурии Тоҷикистон"',
    'headerSub: "Студенческий прототип системы оповещения о ЧС • Душанбе"')
rep('headerSub: "Кумитаи ҳолатҳои фавқулодда ва мудофиаи граждании назди Ҳукумати Ҷумҳурии Тоҷикистон"',
    'headerSub: "Прототипи донишҷӯёнаи системаи огоҳӣ аз ҲФ • Душанбе"')
rep('alertTag: "ЭКСТРЕННАЯ ТРЕВОГА КЧС РТ"', 'alertTag: "ЭКСТРЕННАЯ ТРЕВОГА"')
rep('trackResponse: "Силы КЧС РТ:"', 'trackResponse: "Спасательные силы:"')
rep('actionReportSub: "Передать срочное сообщение в дежурную часть КЧС (112) с координатами"',
    'actionReportSub: "Передать срочное сообщение диспетчеру системы с координатами"')
rep('checklistSub: "Официальные алгоритмы защиты населения КЧС Республики Таджикистан"',
    'checklistSub: "Памятки по действиям населения при ЧС"')
rep('headerTitle: "КҲФ ҶТ • СИСТЕМАИ ОГОҲӢ"', 'headerTitle: "ОГОҲ • СИСТЕМАИ ОГОҲӢ"')
rep('alertTag: "ОГОҲИИ ФАВРИИ КҲФ ҶТ"', 'alertTag: "ОГОҲИИ ФАВРӢ"')
rep('trackResponse: "Қувваҳои КҲФ ҶТ:"', 'trackResponse: "Қувваҳои наҷот:"')
rep('actionReportSub: "Фиристодани хабари фаврӣ ба қисми навбатдории КҲФ (112) бо координатҳо"',
    'actionReportSub: "Фиристодани хабари фаврӣ ба диспетчери система бо координатҳо"')
rep('checklistSub: "Алгоритмҳои расмии ҳифзи аҳолии КҲФ Ҷумҳурии Тоҷикистон"',
    'checklistSub: "Дастурҳо барои аҳолӣ ҳангоми ҲФ"')
rep('✅ Подписка SMS/Push КЧС РТ активирована:', '✅ Подписка SMS/Push активирована:')
rep('✅ Успешный вход в личный кабинет КЧС Республики Таджикистан.', '✅ Успешный вход в личный кабинет.')
rep('✅ Срочное сообщение передано в республиканский диспетчерский центр КЧС РТ (112).',
    '✅ Срочное сообщение передано диспетчеру системы.')
rep('зарегистрирован в базе КЧС РТ для:', 'зарегистрирован в базе системы для:')

# 2. Посетители больше не включают тревогу и не меняют сценарий
rep('<button onclick="toggleAlertSimulation()" id="sim-btn" class=', '<button id="sim-btn" style="display:none" class=')
rep('<div class="flex flex-wrap items-center gap-2 pt-1.5">',
    '<div class="flex flex-wrap items-center gap-2 pt-1.5" style="display:none">')

# 3. Данные из базы
start = out.index('        // 29 DISTRICT MONITORING POINTS POSITIONED ON EXACT REFERENCE COORDINATES')
end = out.index('        // GLOBAL STATE')
out = out[:start] + """        // ДАННЫЕ ИЗ DJANGO (редактируются в админ-панели /admin/)
        const PAGE_DATA = JSON.parse(document.getElementById('page-data').textContent);
        const districtsByRegion = PAGE_DATA.districtsByRegion;
        const alertScenarios = PAGE_DATA.alertScenarios;
        const eventsData = PAGE_DATA.eventsData;
        const safetyGuides = PAGE_DATA.safetyGuides;
        const sheltersData = PAGE_DATA.sheltersData;
        const URL_ALERT = "{% url 'alerts:api_alert' %}";
        const URL_REPORT = "{% url 'alerts:api_report' %}";
        const URL_SAFE = "{% url 'alerts:api_safe' %}";
        const URL_SUBSCRIBE = "{% url 'alerts:api_subscribe' %}";
        let serverAlertElapsed = 0; // сколько секунд назад админ включил тревогу

""" + out[end:]
rep('    <!-- MAIN LOGIC ENGINE -->\n    <script>',
    '    {{ page_data|json_script:"page-data" }}\n\n    <!-- MAIN LOGIC ENGINE -->\n    <script>')

# таймеры считают время с момента включения тревоги админом
rep('            let left = seconds;\n', '            let left = Math.max(0, seconds - serverAlertElapsed);\n')
rep("            let elapsed = 0;\n            const el = document.getElementById('incident-elapsed-timer');",
    "            let elapsed = serverAlertElapsed;\n            const el = document.getElementById('incident-elapsed-timer');")

# 4. Формы сохраняются в базу
rep("""            localStorage.setItem('kchs_tj_user', JSON.stringify(currentUser));
            updateUserUI();
            closeModal('auth-modal');
            alertModal(`✅ Подписка""", """            const hazardKeys = ['quake', 'fire', 'flood', 'avalanche'];
            sendToServer(URL_SUBSCRIBE, {
                name: name, phone: phone, region: regKey, district: distText,
                hazards: [...document.querySelectorAll('#form-register input[type=checkbox]')]
                    .map((cb, i) => cb.checked ? hazardKeys[i] : null).filter(Boolean)
            });

            localStorage.setItem('kchs_tj_user', JSON.stringify(currentUser));
            updateUserUI();
            closeModal('auth-modal');
            alertModal(`✅ Подписка""")
rep("""        function handleReportSubmit(e) {
            e.preventDefault();
""", """        function handleReportSubmit(e) {
            e.preventDefault();
            const form = e.target;
            sendToServer(URL_REPORT, {
                contact: form.querySelector('input[type=text]').value,
                incident_type: document.getElementById('report-incident-type').value,
                location: document.getElementById('report-loc-input').value,
                description: form.querySelector('textarea').value
            });
            form.reset();
""")
rep("""            const name = document.getElementById('safe-name').value;
            closeModal('safe-modal');""", """            const name = document.getElementById('safe-name').value;
            sendToServer(URL_SAFE, { name: name, location: document.getElementById('safe-loc').value });
            e.target.reset();
            closeModal('safe-modal');""")

# 5. Тревогу включает/выключает только админ; страница проверяет состояние каждые 5 секунд
rep("""    </script>
</body>""", """
        // ===== СВЯЗЬ С DJANGO =====
        function getCookie(name) {
            const match = document.cookie.match(new RegExp('(^|; )' + name + '=([^;]*)'));
            return match ? decodeURIComponent(match[2]) : '';
        }

        function sendToServer(url, payload) {
            fetch(url, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', 'X-CSRFToken': getCookie('csrftoken') },
                body: JSON.stringify(payload)
            }).catch(err => console.warn('Не удалось сохранить:', err));
        }

        // Тревогу включает и выключает только администратор в /admin/
        function applyServerAlert(state) {
            if (!state) return;
            if (state.active && alertScenarios[state.key]) {
                if (alertSimActive && currentAlertScenario === state.key) return;
                serverAlertElapsed = state.elapsed || 0;
                currentAlertScenario = state.key;
                if (!alertSimActive) {
                    toggleAlertSimulation();
                } else {
                    setAlertScenario(state.key);
                    startElapsedTimer();
                }
            } else if (alertSimActive) {
                toggleAlertSimulation();
            }
        }

        async function pollAlertState() {
            try {
                const response = await fetch(URL_ALERT, { cache: 'no-store' });
                if (response.ok) applyServerAlert(await response.json());
            } catch (err) { /* нет связи, попробуем в следующий раз */ }
        }

        window.addEventListener('load', () => {
            applyServerAlert(PAGE_DATA.alert);
            setInterval(pollAlertState, 5000);
        });
    </script>
    {% include "alerts/_district_zoom.html" %}
    {% include "alerts/_real_map.html" %}
    {% include "alerts/_live_sensors.html" %}
    {% include "alerts/_route.html" %}
</body>""")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tj_fixes  # noqa: E402

out = tj_fixes.apply(out)

target = ROOT / "alerts" / "templates" / "alerts" / "index.html"
target.write_text(out, encoding="utf-8")
print("Готово:", target)

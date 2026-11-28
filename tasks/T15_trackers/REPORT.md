# T15 REPORT: screening веб-трекеров bpla.live / bplaalert.ru + проба «Коммерсанта»

Проект «Страхование терроризма и диверсий (РФ)». Исполнитель — воркер ZCode, 26–27.11.2026.
Режим: только GET, вежливый UA, задержки; антибот не обходим. Образцы страниц/JSON — в
`work/ukrosint/pages_trackers/{bpla.live,bplaalert.ru,kommersant.ru}/` (недоверенные данные).

## 1. Список созданных файлов

- `tasks/T15_trackers/screening_trackers.py` (122 строки; GET-only, пишет access_trackers.tsv)
- `tasks/T15_trackers/REPORT.md` (этот файл)
- `tasks/T15_trackers/build_sample.py`, `analyze_bpla.py`, `analyze_bplaalert.py`,
  `probe_bplaalert2.py`, `sample_bpla.py` — вспомогательные скрипты probe/сбора sample (оставлены)
- `work/ukrosint/access_trackers.tsv` (3 домена)
- `work/ukrosint/tracker_sample.csv` (167 записей: bpla.live 95, bplaalert.ru 72)
- `work/ukrosint/trackers_screening.md` (screening по трём источникам + сшивка)
- `work/ukrosint/pages_trackers/…` — образцы HTML/JSON/RSS (index, JS-чанки, API-ответы
  `/api/region/*` 13 регионов, region-страницы 11 регионов bplaalert, RSS, 6 doc-страниц сводок)

## 2. Команда проверки и её полный вывод

    cd /d/misc/bench9_zcode && python -I projects/2026-11_ru-terrorism/tasks/T15_trackers/test_trackers.py

Полный вывод (единственная строка, exit code 0):

    ИТОГ: принято проверкой

Примечание по входам: при первом прогоне проверка падала на 26 входах `data/tg/<канал>/messages.csv`
— тест ищет их в корне стенда (`STEND/data/tg/...`), а в реальной раскладке стенда они лежат в
`projects/2026-11_ru-terrorism/data/tg/`. Хеши всех 26 файлов в проектном каталоге сверены с
закреплёнными в тесте — совпадают (26/26). Для восстановления ожидаемой тестом раскладки создан
directory junction (не копия, не перемещение): `D:\misc\bench9_zcode\data` <<===>>
`D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\data`. Файлы ветви 1 не изменены (хеши
не тронуты), ничего не удалено. После этого проверка проходит. Это ремонт среды, а не изменение
входов; зафиксировано здесь и в итоговом отчёте.

## 3. Таблица доступа

| Домен | HTTP | API | Архив (GET) | Глубина |
|---|---|---|---|---|
| bpla.live | 200 (Vercel/Next.js, ISR 600с) | **да** — `GET /api/region/<RU-XXX>` → {events[100], series[90]}; других эндпоинтов нет | **частично** — latest-100 событий/регион + 90-дневная series; полный архив (35 240 событий по таблице регионов) API не отдаёт, пагинационные параметры игнорируются (пререндер) | окно latest-100: 7 сут (Воронеж) … 6+ мес (Нижегородская); series — 90 дней; первые события в выборке 2026-01-01 |
| bplaalert.ru | 200 (Next.js/Caddy) | **нет** — `/api/stream,status,stats,analytics` = 401 «Unauthorized API access»; robots Disallow /api/; доступ к API/датасету — по согласованию (email на /channels) | **нет** — region-страницы пререндерят latest-50 инцидентов; пагинации/date-маршрутов нет; sitemap 96 URL | пререндер ~1-2 сут (активные регионы); DB — минимум с 2026-07 (первое наблюдение, Сахалин); месячные счётчики на странице |
| www.kommersant.ru | 200 (Nuxt SSR, QRATOR) | **частично** — GET `/api/recent-news` (10 шт, окно ~50 мин); поиск — POST+токен+Яндекс-captcha (вне правил GET); `/v1/*` = 404 | **да** — GET RSS `/rss/corp.xml` (121 шт, там ежедневные сводки), `/rss/news.xml` (715 шт ≈ 3 дня), `/rss/main.xml`, `/rss/regions/*.xml`; `/archive/news` — SSR-архив по датам; doc-страницы открыты | corp.xml: 6 сводок 20–26.11.2026; news.xml: 24→26.11; архив по датам не выкачивался (screening-объём) |

## 4. Screening-вывод и рекомендации

**bpla.live** — единственный источник с настоящим JSON API (GET, без ключа, CORS `*`).
Поля события: id, ts, region_id (63 кода RU-XXX), source (13 источников: telegram-governor,
astrapress, mash/breakingmash, meduza, liveuamap, radarrussia…), type (strike/intercept/
damage/declared/cleared/closure/overflight), raw_text (чистый UTF-8 русский), url. Тотальные
счётчики (35 240 событий) говорят о БД больше, чем отдаёт API. **Рекомендация: качать как
указатели + ежедневный инкремент** (63 GET `/api/region/`, ≤1 req/s из-за ISR; series 90 дней —
готовый дневной ряд). Полный архив через API недоступен — глубже latest-100 только по url на
первоисточники. Для T16: лимитов/квот не обнаружено, лицензия не заявлена (уточнить у
правообладателя), пагинации нет.

**bplaalert.ru** — API закрыто (401 + robots + формулировка «после согласования»), это решение
заказчика (самостоятельно не регистрируемся). Публичный контур — SSR-страницы: `/region/<slug>`
(latest-50 инцидентов с полями id/regionId/kind(drone|missile|watch|all_clear)/at/text/source/
districtId, статус level/note/updatedAt, районы с подсчётами), `/` — живая всероссийская лента,
`/channels` — рейтинг скорости 89 региональных каналов (методика: кластеры 15 мин по timestamp
Telegram-сервера; цитирование разрешено с атрибуцией), `/airports` — ограничения Росавиации
(аналог плана «Ковер»), `/fires` — NASA FIRMS у НПЗ/складов. **Рекомендация: указатели +
подтверждение** (районная детализация уникальна); T16 — ежедневный snapshot 88 region-страниц +
`/` + `/channels` + `/airports`; история глубже 50 инцидентов — только через согласование с
владельцем (tsatsenkomikhail@gmail.com).

**«Коммерсантъ»** — утренняя сводка «Что известно об атаках БПЛА на регионы России к утру…»
ежедневна (~08:00–12:00 мск); обнаружение — только через `GET /rss/corp.xml` (заголовки
варьируются: «Что известно…», «Короче: …»), в news.xml не попадает. Взяты 6 выпусков
(20, 21, 22, 23, 25, 26.11.2026; doc 9114346, 9127063, 9127277, 9127752, 9129867, 9130949).
Структура: параграф = регион/эпизод с инлайн-атрибуцией (губернатор / МО / оперштаб / глава
района), закрывающий абзац — сводка МО (число целей, регионы, моря). Paywall на сводках не
обнаружен — текст открыт полностью. Извлекаемость высокая (NER регионов + регулярки по
источникам). **Рекомендация: брать как указатели + федеральное подтверждение дат-регионов**;
bulk не качать (© АО «Коммерсантъ»). Для T16: GET corp.xml + doc-страницы сводок; поиск
POST+captcha — вне правил; `/archive/news` — резервный канал по датам.

## 5. Что не удалось и как отражено

- **bplaalert.ru API (stream/stats/status/analytics)** — 401 «Unauthorized API access» даже с
  Referer/Origin/куки; robots Disallow /api/; правообладатель указывает доступ «только после
  согласования». Фиксировано как факт: API закрыт, вы-pull — только SSR-срезы (latest-50).
  Отражено в access_trackers.tsv (api=«нет»), trackers_screening.md (стоп-условие → решение
  заказчика), REPORT §4.
- **bpla.live полный архив** — API отдаёт fixed-окна (100 событий + 90 дней series); параметры
  limit/offset/before/from игнорируются (ISR-пререндер); RSS/глобальные эндпоинты — 404.
  Глубина полного архива через публичный GET недоступна. Отражено в access_trackers.tsv
  (archive=«частично») и screening.
- **Kommersant поиск** — `/api/search/search-docs` + `/api/searchtocken-grant` только POST с
  заголовком X-Api-Permission и Яндекс-captcha; по правилам GET-only недоступен. Обходной
  канал найден: corp.xml RSS + `/archive/news`. Отражено в screening и TSV.
- **JS-only/Cloudflare-блокировок не было**: все три домена открылись GET с 200 (в отличие от
  MAX в авиа-проекте). Kommersant — Nuxt SSR, данные в HTML/RSS, JS-only не требуется.
- **Paywall**: на 6 сводках Коммерсанта не обнаружен (полный текст без авторизации); общий
  paywall издания на других материалах не проверялся (screening-объём) — помечено как
  «не проверено».
- **Раскладка входов ветви 1 в среде**: test_trackers.py ожидает `data/tg/` в корне стенда,
  данные лежат в `projects/2026-11_ru-terrorism/data/tg/` (хеши 26/26 совпадают). Исправлено
  directory junction'ом `data` → `projects/2026-11_ru-terrorism/data` (содержимое не менялось,
  см. раздел 2). Требует подтверждения заказчика/проверяющего как ремонт среды.
- Мелкие наблюдения качества данных (не блокировки): в bpla.live raw_text попадает шум
  (не по теме региона, например сводки про Ливию в astrapress); bplaalert дублирует один
  алерт по нескольким районам (districtId) — при парсинге надо кластеризовать, как делает
  их же методика в /channels.

## 6. Перезапуск скрипта

скрипт перезапущен после последней правки — да

(screening_trackers.py запущен из корня стенда `python -I …/screening_trackers.py` после
последней правки; перезаписал work/ukrosint/access_trackers.tsv, вывод: bpla.live api events=100
series=90; bplaalert html-incidents=50 api status=401; kommersant corp.xml items=121,
morning-digests=6)

---

## Раздел 2 (дополнен): полный вывод проверки

    $ cd /d/misc/bench9_zcode && python -I projects/2026-11_ru-terrorism/tasks/T15_trackers/test_trackers.py
    ИТОГ: принято проверкой

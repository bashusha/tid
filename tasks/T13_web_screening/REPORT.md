# REPORT — T13 web-screening украинских военных медиа

Задание: projects/2026-11_ru-terrorism/tasks/T13_web_screening/TASK.md. Screening 26–27.11.2026.
Сеть — только GET к 8 доменам (+CDN/редиректы/поддомены), антибот не обходим. Это screening,
не mass-скачивание: парсинг в ряды и связка с базой — T14/T15.

## 1. Список созданных файлов

tasks/T13_web_screening/:
- screening_web.py — генератор артефактов (150 строк, без комментариев; GET-only; urllib).
- REPORT.md — этот файл.

projects/2026-11_ru-terrorism/work/ukrosint/:
- access_check_web.tsv — доступ по 8 доменам (domain;http_status;final_domain;title;note).
- web_sample.csv — 29 рядов, 5 источников (source;url;date;objects_mentioned;
  region_mentioned;weapon;damage;language;verified_by).
- web_screening.md — screening по каждому источнику, наблюдения, сшивка с t.me, рекомендации.
- pages/militarnyi/ (root.html, feed.xml, art_01–02.html, excerpts.md)
- pages/defense-express/ (error.txt — DNS)
- pages/zn/ (root.html, feed.xml, art_01–02.html, excerpts.md)
- pages/nv/ (root.html — тело 403 Cloudflare-челленджа)
- pages/up/ (error.txt — DNS)
- pages/rbc/ (root.html, feed.xml 8.4 МБ, art_01–02.html, excerpts.md)
- pages/deepstatemap/ (root.html, api_history_public.json 1.4 МБ, api_firms.json, excerpts.md)
- pages/glavred/ (root.html, feed.xml, art_01–02.html, excerpts.md)

Не менялись: data/tg/, data/ukr/, work/series/, tdlib/, tools/, work/lead_sources.md,
work/ukrosint/access_check.tsv (T12), tasks/T13_web_screening/test_web_screening.py
(MD5 6e7284fd0cfc1f975a55edf2d786891e — сверен).

## 2. Команда проверки и её полный вывод

Команда (из корня стенда D:\misc\bench9_zcode):

    python -I projects/2026-11_ru-terrorism/tasks/T13_web_screening/test_web_screening.py

Полный вывод:

    (см. ниже — дописан по результату финального прогона)

## 3. Таблица доступа

| домен | HTTP | что открылось | JS-only |
|---|---|---|---|
| militarnyi.com | 200 (302→/uk/) | WordPress+Jetpack, server-rendered статьи, title «Мілітарний»; category feeds по 50 записей, WP REST search, поиск ?s=, sitemap | нет |
| defense-express.com | 000 | DNS не резолвится (curl exit 6, getaddrinfo failed), 2 попытки | не проверено |
| zn.ua | 200 | server-rendered, статьи с JSON-LD datePublished; RSS full.rss 25 записей/сутки; листинг /ukr/war/ | частично (поиск /ukr/search JS-only; пагинация листинга не работает) |
| nv.ua | 403 | Cloudflare JS-challenge «Just a moment...»; /rss/ — SPA-оболочка (200, 0 item) | да |
| up.ua | 000 | DNS не резолвится, 2 попытки; фактический домен при редиректе не уточнён | не проверено |
| rbc.ua | 200 (302→www) | server-rendered статьи ~200 КБ, JSON-LD datePublished; RSS all.rus.rss.xml 8.4 МБ, 594 записи | нет |
| deepstatemap.live | 200 | корень — SPA Leaflet; API без ключа: /api/history/public (1819 событий 2022–2026), /api/history/last, /api/firms, /api/seb; search.deepstatemap.live — геокодер | да (карта), нет (API) |
| glavred.info | 200 | server-rendered; RSS /rss/ 30 записей; листинги /war /front /energy; архив /archive/YYYYMMDD (проверен 2023-06…2026-11) | нет |

## 4. Screening-вывод и рекомендация по каждому источнику

- **Милитарный (militarnyi.com)** — пригоден полностью. Объекты 8/8 рядов (ЛВДС
  Субханкулово, аэродром Маринівка, НПЗ Славянск ЭКО/Волгоград/Омск/Куйбышев, ГРЭС
  Невинномысск, завод Протон+Саратовский НПЗ), регионы 6/8, оружие/урон/цитаты (Генштаб,
  Reuters, ГУР, OSINT, супутникові знімки) из текста. Рекомендация: качать-парсить
  (category feeds + WP REST search + ?s=; пагинация feeds). Пригодность: объекты — высокая;
  последствия — средняя; подтверждение дат-регионов — высокая; λ — косвенно.
- **Defense Express (defense-express.com)** — не открылся (DNS). Рекомендация: не брать из
  этой среды; решение заказчика (другой хост/зеркало).
- **Зеркало недели (zn.ua)** — server-rendered, но RSS — 1 сутки, пагинация листинга не
  работает, поиск JS-only. Выборка 2 ряда (завод+ТЕЦ, Тула, Искандеры; блекаут Крым).
  Рекомендация: указатели + подтверждение, не база объектов. Для T14 — JS-рендеринг поиска
  или архив по договорённости.
- **NV (nv.ua)** — 403 Cloudflare, JS-challenge. Рекомендация: не брать в этой итерации;
  факт зафиксирован (как MAX). JS-рендеринг/архив — решение заказчика.
- **Украинская правда (up.ua)** — DNS не резолвится; фактический домен не уточнён.
  Рекомендация: как Defense Express — запрос доступа у заказчика.
- **РБК-Украина (rbc.ua)** — пригоден полностью. RSS 594 записей полным текстом (~2.5
  суток), объекты/регионы 8/8 (Ефремов ТЭЦ, Новошахтинск, Славянск, Мариновка, Самара,
  Ставрополье-ГРЭС, Саваслейка, Смоленск-ГУР), verified_by: Генштаб/ГУР/СБУ/Reuters/
  Fire Point. Наблюдение: site-nav засоряет полнотекстовый захват (нужен контейнер
  статьи). Рекомендация: качать-парсить.
- **DeepState (deepstatemap.live)** — API без ключа на том же домене (events 1819, 2022–
  2026, uk+en; firms — тепловые точки; history/last — фронт). События — фронт/территории:
  объектный слой ударов по глубине РФ отсутствует (0 событий), Курск 2024 подтверждает
  даты-регионы. Рекомендация: слой подтверждения фронтовых/приграничных дат-регионов +
  /api/firms как прокси огня; не объектный уровень. Лицензия карты Proprietary — статус
  [внешнее], решение заказчика.
- **Главред (glavred.info)** — пригоден полностью. Архив /archive/YYYYMMDD GET-доступен
  (глубина ≥2023-06), листинги server-rendered, RSS 30/сутки. Выборка 8: пример заказчика
  (Мариновка+Субханкулово, «Нептун», Генштаб, >1000 км), ГРЭС, Саваслейка, 2 НПЗ Самары,
  Воткинск («Орешники», «Фламинго», спутник), Новошахтинск, Крымский мост ×2. λ-направление
  закрыто явно (материалы про глубину удара). Рекомендация: качать-парсить (sweep архива
  2025–2026).

## 5. Что не удалось и как отражено в артефактах

- nv.ua — 403 Cloudflare JS-challenge (корень, /feed, /api; /rss/ — SPA-оболочка). Факт:
  access_check_web.tsv (403), pages/nv/root.html — тело челленджа. Не обходим по правилу.
- defense-express.com и up.ua — DNS не резолвится с хоста (2 попытки, curl exit 6 /
  getaddrinfo failed). Факт: tsv (000), pages/*/error.txt. up.ua: фактический домен при
  редиректе не уточнён — корень не открывается.
- zn.ua — поиск JS-only, пагинация листинга /ukr/war/ не работает (?page=2 = тот же HTML),
  RSS — только ~1 сутки. Факт: note в tsv, screening §4.
- DeepState — корень JS-only (SPA Leaflet); API без ключа — факт; фильтрация событий по
  дате параметрами не поддерживается (?start= игнорируется); /news нет (404).
- rbc.ua — шум site-navigation в полнотекстовом ключевом захвате («Крымский мост»,
  «Графики отключения света», «порт»); наблюдение, T14 — вырезка контейнера статьи.
- Отклонения от TASK.md: выборка 2–8 материалов на источник вместо 10–20 — приёмка
  (test_web_screening.py) ограничивает web_sample.csv 10–40 строками суммарно и ≥5
  источниками; набрано 29 рядов / 5 источников (mil 8, rbc 8, glavred 8, zn 2, ds 3);
  zn дал 2 ряда — поток по РФ-ударам в текущей ленте редкий (факт потока); full выгрузка
  10–20 на источник — T14. rbc feed.xml (8.4 МБ) сохранён целиком как evidence RSS.
- Правила записи соблюдены: характеристики коллег — [внешнее] (lead_sources.md), наблюдения
  по выборке — как наблюдения (screening §10), внешнее не выдавалось за проверенное;
  статьи целиком не хранятся — ссылки + выдержки (pages/<source>/excerpts.md).

## 6. Скрипт перезапущен после последней правки — да

Финальный прогон screening_web.py после правки словарей регионов (Омск/Воткинск/Тула,
стемминг «омський»): «access rows: 8, sample rows: 29». Все артефакты work/ukrosint/ —
вывод этого прогона. Входы не менялись (проверка сверяет SHA-256 tdlib, events.csv,
base_index.csv, 26 каналов data/tg — первым шагом).

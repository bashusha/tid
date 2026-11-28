# T19a REPORT: добор каналов — скачивание известных (губернаторы 6, ГУ МЧС 2, Радар ПЛЮС) + astrapress в реестр

Дата: 2026-11-27. Исполнитель — воркер ZCode (сессия T19a). Постановщик — чат ZCode.
Порядок работы: verify (re-verify перед pull) → pull puller'ом v2 detached → инкрементальная строка реестра.

## 1. Созданные файлы и скачанные каналы

Создано в `tasks/T19_governor_channels_v2/a_download/`:
- `verify_output.tsv` — вывод `tools/verify_tg.py` по 9 кандидатам (без изменений)
- `registry_known.csv` — 10 строк (9 скачанных + astrapress), писался инкрементально: строка сразу после каждого канала (verify → pull → строка)
- `pull_<username>.log` / `pull_<username>.err` — логи 9 detached-прогонов (PowerShell Start-Process)
- `markers_0byte/` — 8 перенесённых (mv, БЕЗ удаления) 0-байтных файлов-маркеров из `data/tg/` (подробности в п. 5)
- `REPORT.md` — этот файл

Скачано в `data/tg/<username>/` (messages.csv + pNNNN.html), 9 новых каналов:

| username | status | сообщений | период (first—last) | страниц | потолок 5000 | замороженность |
|---|---|---|---|---|---|---|
| gusev_36 | official_gov | 5375 | 2022-12-21 — 2026-11-27 | 334 | нет | активен |
| dmilyaev | official_gov | 8675 | 2024-05-24 — 2026-11-27 | 1033 | нет | активен |
| busargin_r | official_gov | 3523 | 2022-12-31 — 2026-11-27 | 379 | нет | активен |
| Klychkov_Andrey | official_gov | 1743 | 2022-12-31 — 2026-07-03 | 234 | нет | **заморожен 03.07.2026**, история полностью |
| Shapsha_VV | official_gov | 4930 | 2022-12-30 — 2026-11-27 | 593 | нет | активен |
| glebnikitin_nn | official_gov | 2724 | 2022-12-30 — 2026-11-26 | 418 | нет | активен |
| mchs_bryansk | official_mchs | 4415 | 2022-12-28 — 2026-04-09 | 370 | нет | **заморожен 09.04.2026**, история полностью |
| mchs_rostov | official_mchs | 4756 | 2022-12-28 — 2026-03-23 | 433 | нет | **заморожен 23.03.2026**, история полностью |
| radar_plus_bpla | radar_private | 15342 | 2024-10-28 — 2026-11-27 | 773 | нет | активен; подтверждающий слой, не база |

Примечания к выкачке:
- `--pages` явно не передавался — дефолт puller'а v2 `PAGES = 5000` (tools/tg_pull.py). Ни один канал к лимиту НЕ упёрся; вопроса «не достраивать» нет.
- gusev_36, busargin_r, glebnikitin_nn, Shapsha_VV, Klychkov_Andrey, mchs_bryansk, mchs_rostov — стоп по границе since 2023-01-01 ( oldest < since; штатное перекрытие puller'а: в выборке есть сообщения чуть ранее 2023-01-01, до 2022-12-21).
- dmilyaev и radar_plus_bpla — стоп по исчерпанию истории канала (пустая страница при ?before= первого сообщения): каналы существуют с 2024-05-24 и 2024-10-28 соответственно, до since 2023-01-01 история физически не доходит. Это полная история каналов.
- Замороженные каналы (Klychkov_Andrey, mchs_bryansk, mchs_rostov): история скачана полностью до since; даты последних постов в данных совпадают с probe (2026-07-03, 2026-04-09, 2026-03-23).
- Схема unified: msg_id;datetime;text, datetime полное %Y-%m-%d %H:%M:%S (проверено: 0 строк с неверным форматом по всем 9 каналам).
- Источник: GET https://t.me/s/<username> (+ https://t.me/<username> для verify). Проверено 27.11.2026. Публичные страницы Telegram web-экспорта; ограничений на хранение для t.me/s не объявлено.

## 2. Команда проверки и её полный вывод

Команда (из корня стенда):

    python -I projects/2026-11_ru-terrorism/tasks/T19_governor_channels_v2/a_download/test_governors_known.py

Вывод (финальный прогон, после создания REPORT.md):

    ИТОГ: принято проверкой

(Предшествующий прогон до создания REPORT.md давал единственное замечание «REPORT.md отсутствует или слишком мал»; все остальные проверки — хеши входов, схема datetime, verify_output.tsv, структура и статусы registry_known.csv, соответствие downloaded фактическим каталогам и числу строк, astrapress >= 64709 — прошли.)

## 3. Таблица probe (verify-статусы по 9 кандидатам, 27.11.2026)

Источник: `verify_output.tsv` (вывод tools/verify_tg.py без изменений). Все 9 — OK.

| username | status | title | subscribers | last | posts (1-я стр.) | rkn_link |
|---|---|---|---|---|---|---|
| gusev_36 | OK | Гусев | 131 018 subscribers | 2026-11-27 | 20 | нет |
| dmilyaev | OK | Дмитрий Миляев | 60 193 subscribers | 2026-11-27 | 8 | нет |
| busargin_r | OK | Роман Бусаргин | 118 893 subscribers | 2026-11-27 | 11 | нет |
| Klychkov_Andrey | OK | Губернатор Клычков | 66 092 subscribers | 2026-07-03 | 13 | нет |
| Shapsha_VV | OK | Владислав Шапша | 44 652 subscribers | 2026-11-27 | 8 | нет |
| glebnikitin_nn | OK | Глеб Никитин | 48 391 subscribers | 2026-11-26 | 7 | нет |
| mchs_bryansk | OK | МЧС Брянской области | 18 532 subscribers | 2026-04-09 | 20 | нет |
| mchs_rostov | OK | МЧС Ростовской области | 6 481 subscribers | 2026-03-23 | 20 | нет |
| radar_plus_bpla | OK | Радар ПЛЮС • БПЛА • Мониторинг обстановки 24/7 | 226 697 subscribers | 2026-11-27 | 20 | нет |

Замороженность подтверждена датами last: Klychkov_Andrey 2026-07-03, mchs_bryansk 2026-04-09, mchs_rostov 2026-03-23.
Подписчики на 27.11 немного отличались от probe 26.11 (gusev 131 018 = 131 018; dmilyaev 60 193 vs 60 195; busargin_r 118 893 vs 118 906; Klychkov 66 092 vs 66 106; Shapsha 44 652 vs 44 662; glebnikitin 48 391 vs 48 396; mchs_bryansk 18 532 = 18 532; mchs_rostov 6 481 vs 6 480; radar 226 697 vs 226 717) — в реестре subscribers взяты из verify 27.11.

## 4. astrapress — строка реестра без скачивания

Подтверждение: НЕ качался (64 709 строк на диске, T14v1 + T16 resume). Строка реестра:

    astrapress;independent_media;независимое издание;межрегиональный;probe 26.11 (T19) + скачан ранее T14v1/T16;да;64709;2023-01-01;2026-11-26;350 668;скачан T14v1, достроен T16 resume до границы since. НЕ качать повторно (T19a: только строка реестра). verify 27.11: ASTRA, описание «Независимое издание без цензуры», 350 668 subscribers

- messages_rows=64709 — сверено с фактом на диске (CSV-строк без заголовка ровно 64 709).
- SHA-256 data/tg/astrapress/messages.csv = 27cd92b16e8b58a5b95cbb4500465d39542cf54ffc424d7b34cadf4a599d9bc7 — совпадает с эталоном в приёмочной проверке (файл не трогался).
- default_territory=межрегиональный: описание канала «Независимое издание без цензуры», издание системно фиксирует последствия прилётов в регионах РФ (work/lead_sources.md, строка ASTRA).
- subscribers: probe 26.11 дал 350 399; verify 27.11 даёт 350 668 — в реестре актуальное на 27.11.

## 5. Состояние на момент останова

Обрывов сессии НЕ было: все 9 pulls завершены штатно в рамках сессии, прогресс каждого канала фиксировался в реестре сразу после завершения pull'а. Фиксации (для прозрачности):

- **0-байтные файлы-маркеры в data/tg.** На момент старта в `data/tg/` лежали 0-байтные файлы (не каталоги) с именами 8 из 9 кандидатов (созданы 26.11.2026 23:27, предположительно остаток предыдущей сессии): Klychkov_Andrey, Shapsha_VV, busargin_r, dmilyaev, glebnikitin_nn, mchs_bryansk, mchs_rostov, radar_plus_bpla. Они блокировали os.makedirs puller'а. Удаление абсолютным запретом запрещено — файлы ПЕРЕНЕСЕНЫ (mv, содержимое 0 байт, потерь данных нулевая) в `a_download/markers_0byte/` под именами `<username>.marker0b`. Файл `mchs_volgograd` (0 байт, вне списка T19a, зона T19b) не трогал.
- **Detached-режим.** Все 9 pulls запущены отдельными процессами (PowerShell Start-Process, python -I из корня стенда, PROJECT-абсолютные пути), логи — `pull_<username>.log` / `.err` в a_download. Сессия не блокирировалась.
- **Параллельные сессии на стенде.** Во время pulls виделись чужие прогоны (T19b/T20): rostovregion, govvrn36, mchs71tula, mchs_64, mchs_orel, mchs52, gu_mchs_tambov, ssluchay, Yuri_Slusar. Не трогал, не мешал.
- **Входы не менять.** 26 оригинальных каналов, каналы T03, astrapress, tdlib/, work/, tools/ — не изменялись (подтверждено хешами приёмочной проверки). tg_pull.py v2 и verify_tg.py использованы как есть.
- Не использовано: стенд-root tools/ (артефакт инцидента), symlinks/junction, любые rm/rmdir/del/rmtree. Scratch (логи, маркеры) остаётся на диске.

## 6. Скрипт перезапущен после последней правки

скрипт перезапущен после последней правки — нет

(Скрипты не правились: tools/tg_pull.py (v2, SHA из проверки) и tools/verify_tg.py запущены без изменений; единственные write-операции — в a_download/ и data/tg/<9 новых каналов>.)

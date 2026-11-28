# Задание T00: ядро tdlib — перенос логики детекции и событий из tools/

Постановщик — этот чат (ZCode), проект «Страхование терроризма и диверсий (РФ)», 26.11.2026.
Исполнитель — воркер ZCode. Проверяющий — Cursor (отдельная сессия, не видела работу).
Данные открытые (выгрузка Telegram GET), текст самодостаточный.

## Цель

Перенести **логику** (код) из `projects/2026-11_ru-terrorism/tools/` (`tg_series.py`,
`tg_territory.py`) в библиотеку `tdlib/` в корне стенда (`D:\misc\bench9_zcode\tdlib`),
добавив реестр каналов со статусами. **Файлы данных не двигаются и не переписываются.**
Инвариант: применение tdlib к тем же исходным сообщениям (`data/tg/*/messages.csv`)
воспроизводит строки `work/series/events.csv` (35 709) — проверяем, что при перенесении
кода результаты его применения те же. По инварианту видно, что перенос ничего не сломал.

## Ожидаемый размер

`tdlib/` из шести файлов (`__init__.py`, `channels.py` + `channels.csv`,
`territories.py`, `detector.py`, `events.py`), `tasks/T00_tdlib_core/REPORT.md`.
До 400 строк кода библиотеки вместе. Других файлов не создавать и не менять.

## Входы

Папка `projects/2026-11_ru-terrorism/`:

- `tools/tg_series.py` — текущая логика: OFFICIAL (19 каналов), SPEC, ALERT, THREAT,
  NOT_ALERT, TYPES, `kind`, `ttype`, `when`, `load`, `cluster`, `pair_events`;
- `tools/tg_territory.py` — DEFAULT (канал→территория), SUBJ (словарь), `territory`;
- `work/series/events.csv` — инвариант: territory, type, event_time, channels, n_messages, text;
- `data/tg/<username>/messages.csv` — 26 каналов, исходные сообщения (msg_id;datetime;text).

Контрольные суммы SHA-256 входов записаны в файле проверки; проверка сверяет их первым шагом.

## Интерфейс tdlib (фиксирован постановщиком, менять нельзя)

```
tdlib/__init__.py
tdlib/channels.py
    STATUS_VOCAB = ("official_gov", "official_mchs", "radar_private", "insurance")
    def load(path=None) -> dict        # username -> {"status","author_role","default_territory","basis"}
tdlib/channels.csv                    # username;status;author_role;default_territory;basis
tdlib/territories.py
    DEFAULT, SUBJ                      # как в tools/tg_territory.py, включая quirks (см. ниже)
    def territory(channel, text) -> (territory, how)   # how in {"текст","канал","нет"}
tdlib/detector.py
    DANGER, LIFT, TYPES, SPEC, ALERT, THREAT, NOT_ALERT, CLOCK, WINDOW, CLUSTER_MIN
    def kind(text) -> str              # "danger" | "lift" | ""
    def ttype(text) -> str             # тип или "прочее"
    def speculative(text) -> bool
    def when(dt_str, text) -> datetime
tdlib/events.py
    def load_messages(root) -> list[dict]   # ключи ch,id,t,k,ty,terr,text,cls,spec
    def cluster(msgs) -> list[dict]         # ключи t,ty,terr,ch,n,text,cls,spec
    def pair_events(events, msgs) -> (pairs, used)
    def base_events(events) -> list         # official, не spec, не «прочее» (6 763)
```

`load_messages` итерирует username из `channels.csv` (26 каналов), а не `os.listdir` —
параллельно могут появляться новые каталоки в `data/tg/`, они к T00 не относятся.

## Правила переноса

1. Реестр каналов — `tdlib/channels.csv`: 26 строк, статусы: 11 оперштабов +
   `mos_sobyanin` + `operativ_crimea` → `official_gov`; 7 МЧС (включая федеральный
   `mchs_official`) → `official_mchs`; шесть `radar_*`/`RDFradar`/`Radar_Moscow_99` →
   `radar_private`; `insurancenew` → `insurance`. `author_role` — одна фраза
   (оперштаб / ГУ МЧС региона / мэр Москвы / глава субъекта / частный мониторинг /
   страховой медиа). `basis` — обоснование статуса одной строкой. Новых каналов не добавлять.
2. `territories.py`: словарь SUBJ и DEFAULT переносятся **как есть**, включая известные
   quirks: дублирующие ключи с хвостовым пробелом («Брянская область », «Республика Коми »),
   порядок обхода словаря, замену именительного на родительный перед поиском, специальный
   случай «СЕВЕРНОГО КАВКАЗА». Не чинить — quirks документируются в REPORT (чинит T02).
3. `detector.py`: `kind` (LIFT → NOT_ALERT → ALERT/THREAT), `ttype` (порядок TYPES,
   первое совпадение побеждает, умолчание «прочее»), `speculative` (SPEC), `when`
   (часы из текста перезаписывают datetime сообщения; `CLOCK` с проверкой h≤23, m≤59).
   Кортеж DANGER в `kind` не используется — переносить как есть, отметить в REPORT.
4. `events.py`: `load_messages` — как `load` из tg_series (пропуск пустых text/datetime,
   дедуп по (terr, ty, время-строка, текст[:60]), cls по каналу, spec по тексту);
   `cluster` — опасности, территория+тип+30 мин цепочкой, channels = ",".join(sorted(set)),
   spec = any по кластеру, cls = первого сообщения; `pair_events` — как в tools
   (окно 72 ч, один отбой закрывает все опасности типа в окне, отбой без типа закрывает
   любой); `base_events` — official и не spec.
5. Параметры (пути, пороги, окна) — аргументы функций или конфиг, не константы модуля.
6. `tools/tg_series.py` и `tools/tg_territory.py` не удалять и не править; в REPORT.md
   пометить устаревшими с указанием замены.
7. Имена переменных без подчёркивания в начале; в библиотеке — краткие docstring-заголовки
   как в wxlib; магия и неочевидные правила — в REPORT.md.

## Выход

`tdlib/` в корне стенда (`D:\misc\bench9_zcode\tdlib`) + `tasks/T00_tdlib_core/REPORT.md`.
Инвариант: применение tdlib к 26 каналам даёт строки (territory, type, event_time,
channels, n_messages, text[:150]), равные таковым из `events.csv` (35 709 строк, порядок
тот же). Контрольные якоря: детектировано сообщений 66 693; событий всего 35 709;
база (official, не spec, не «прочее») 6 763 по 19 территориям.

## Приёмочная проверка

    python -I projects/2026-11_ru-terrorism/tasks/T00_tdlib_core/test_tdlib_core.py

(из корня стенда `D:\misc\bench9_zcode`, интерпретатор с pandas). Задание выполнено, когда
последняя строка вывода — `ИТОГ: принято проверкой`. Файл проверки не менять
(MD5 `4c9839d3cb4eaf78f1cedcf2c26ad659`). Проверка сверяет SHA-256 входов, состав channels.csv (26 записей,
статусы из перечисленных, `mos_sobyanin` и `operativ_crimea` = official_gov, шесть radar =
radar_private, `insurancenew` = insurance), работу детектора и территорий на контрольных
случаях из REASONING §D/§J («БЕЗОПАСНОСТЬ» не ловится, «опасность для жизни» не ловится,
lookbehind БЕЗ работает, часы из текста перезаписывают время), инвариант — полное
совпадение пересобранных событий с `events.csv`, отсутствие констант-путей в модулях.
Кода расчёта ответа в ней нет.

## Правила

- Входные файлы не менять. `work/series/`, `data/`, `tools/` не менять. wxlib не трогать.
- Запуск `python -I` из корня стенда, не из каталога с выгрузкой.
- В библиотеке нет абсолютных путей к стенду; пороги и пути — параметры.

## Когда остановиться и спросить

- Хеш ключей событий не совпал с events.csv и причина не найдена с первой попытки.
- Правило можно прочитать двумя способами, и от выбора меняется результат.
- Объём библиотеки заметно больше 400 строк.
- Нужны файлы вне списка входов.

## Вне рамок

- Менять логику детектора, добавлять каналы, чинить «прочее», спекулятивность, quirks
  словаря — это T02/T03.
- Строить ряды, ноутбук, модели.

## Отчёт

`tasks/T00_tdlib_core/REPORT.md`:

1. Список созданных файлов.
2. Команда проверки и её полный вывод.
3. Инвариант: сошёлся ли; если были расхождения — какие и почему.
4. Что переносилось, что отличается от tools/ (именования, структура), решения;
   список перенесённых quirks (хвостовые пробелы в SUBJ, DANGER не используется и т.п.).
5. Строка `скрипт перезапущен после последней правки — да` либо `… — нет`.

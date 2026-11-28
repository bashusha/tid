# Задание T21: слияние реестров каналов в tdlib v2 + пин инварианта T00 на исходные 26 каналов

Постановщик — этот чат (ZCode), проект «Страхование терроризма и диверсий (РФ)», 27.11.2026.
Исполнитель — воркер ZCode. Проверяющий — Cursor (отдельная сессия, не видела работу).
Сеть не требуется (всё на диске). Текст самодостаточный.

## Цель

Слить все скачанные каналы в единый реестр `tdlib/channels.csv` (v2), расширить
словарь статусов, добавить в `tdlib/events.py` параметр фильтрации каналов (пин
инварианта T00), свести reconciliation data/tg ↔ реестры, дать preview покрытия по
территориям. Это инфраструктурное звено перед T01 (дневной ряд) и T02v2 (картина
покрытия). T23 (РНПК-ряд) — задел на будущее (решение заказчика), к этому заданию
не относится.

## Состав на момент выдачи (data/tg, ~60 каталогов)

- Исходные 26 (заморожены, первые 26 строк channels.csv v2, порядок и значения
  status/default_territory сохраняются).
- T03: Aksenov82 (official_gov), razvozhaev (official_gov), alertsev (radar_private),
  operativ_crimea (уже в 26).
- T14v1/T16: astrapress (independent_media, 64 709 строк).
- Постановщик: ssluchay (insurance, 4 678 строк, 2022-12-23…2026-11-27);
  mchs_volgograd (official_mchs, 3 439 строк, 2024-06-24…2026-04-13, заморожен
  13.04; unblock постановщиком 27.11 — 0-байт placeholder relocated).
- T19a (registry_known.csv, 9): gusev_36, dmilyaev, busargin_r, Klychkov_Andrey,
  Shapsha_VV, glebnikitin_nn (official_gov); mchs_bryansk, mchs_rostov
  (official_mchs, заморожены); radar_plus_bpla (radar_private).
- T19b (registry_found.csv, ~15): Yuri_Slusar, rostovregion, E_V_Kovalchuk,
  PervyshovEA, volgadmin, govvrn36 (official_gov); mchs36, mchs71tula, mchs34,
  mchs_64, mchs_orel, mchs40, mchs52, gu_mchs_tambov (official_mchs, большинство
  заморожены весной 2026).

**Внимание:** 0-байтные маркеры и пустые placeholder'ы — не каналы (relocation в
markers_0byte уже выполнена T19a/постановщиком; если встретятся ещё — note, не
регистрировать). data/ukr (5 каналов) — отдельный слой, в channels.csv НЕ идет.

## Порядок работы

1. **Reconciliation.** Перечислить все каталоги data/tg с messages.csv (строк > 0);
   свести с registry_update.csv (T03), registry_known.csv (T19a), registry_found.csv
   (T19b) + два сеттерских (ssluchay, mchs_volgograd — строки ниже). Итог:
   `tasks/T21_merge_registry/registry_reconciliation.csv`: username;source_task;
   status;author_role;default_territory;basis;messages_rows;first_post;last_post;note.
   **Стоп-условие:** каталог с сообщениями без строки реестра — СТОП, не додумывать
   статус; строка реестра без каталога (downloaded=да) — СТОП.
2. **tdlib/channels.csv v2.** Первые 26 строк — исходные (порядок/значения сохранены),
   далее новые в порядке: T03 (3), astrapress, ssluchay, T19a (9), T19b (~15),
   mchs_volgograd. Колонки без изменений: username;status;author_role;
   default_territory;basis. basis — дословно из исходных реестров; для ssluchay:
   «страховой канал-разбор (атрибуции к Ъ/Ведомости/рынку), второй страховой после
   insurancenew»; для mchs_volgograd: «ГУ МЧС Волгоградской области; unblock
   постановщиком 27.11 (0-байт placeholder T14v1 relocated, pull v2 — 3 439 строк)».
3. **tdlib/channels.py:** STATUS_VOCAB — 5 значений (+ independent_media).
4. **tdlib/events.py:** `load_messages(root, usernames=None)` — None = все из
   channels.csv; список = фильтр. Остальная логика БЕЗ ИЗМЕНЕНИЙ (инвариант T00).
5. **Coverage preview** (в REPORT): сводка registry v2 по default_territory (число
   каналов на территорию), список территорий с ≥ 1 official каналом; сверка со
   списком 17 тёмных территорий из REPORT T19b §5 — какие закрылись слиянием.
6. **Документация superseded (в REPORT, отдельный раздел):** после слияния
   замороженные проверки T00/T13/T15/T16/T19a/T19b/T20, хеширующие
   tdlib/channels.csv (MD5 2661feb1…), при перезапуске падают на этом хеше — это
   EXPECTED (реестр вырос), не регрессия; инвариант T00 (26 каналов == events.csv)
   перенесён в проверку T21 (пин 26); T00-тест остаётся замороженным артефактом
   приёмки 27.11. Правило: хеш каналов в проверках = срез на момент приёмки.
7. **REPORT.md** по формату ниже.

## Сеттерские строки реестра (добавить дословно)

`ssluchay;insurance;страховой канал-разбор (атрибуции к Ъ/Ведомости/рынку);РФ (страховой контур);скачан постановщиком 27.11 (4 678 строк, 2022-12-23…2026-11-27), второй страховой после insurancenew;да;4678;2022-12-23;2026-11-27;–;РНПК/лимитный ряд — решение 48`

`mchs_volgograd;official_mchs;ГУ МЧС Волгоградской области;Волгоградская область;unblock постановщиком 27.11: 0-байт placeholder T14v1 relocated (mv), pull v2 — 3 439 строк;да;3439;2024-06-24;2026-04-13;1475;заморожен 13.04.2026`

(Проверить по факту: registry_found.csv мог уже содержать mchs_volgograd со
downloaded=нет — тогда строку заменить/дополнитьnote, не дублировать username.)

## Приёмочная проверка

    python -I projects/2026-11_ru-terrorism/tasks/T21_merge_registry/test_merge_registry.py

(из корня стенда `D:\misc\bench9_zcode`). Задание выполнено, когда последняя строка —
`ИТОГ: принято проверкой`. Файл проверки не менять (MD5 `3d4d471c0f4b2ece63b71391d8c2f344`). Проверка
сверяет: замороженные входы (26 оригинальных каналов, tdlib/__init__/territories/
detector, tools ×3, events.csv, base_index.csv), channels.csv v2 (первые 26 строк ==
закреплённые тройки username/status/default_territory; статусы из 5-vocab; нет дублей
username), reconciliation (каждый data/tg-каталог с сообщениями имеет строку реестра и
наоборот; data/ukr отсутствует в channels.csv), пин-инвариант T00 (rebuild с
usernames=26 == events.csv побайтово), поведение usernames-фильтра, полный rebuild
(событий > 6 763, территорий > 19), наличие registry_reconciliation.csv и REPORT.md.
Кода расчёта ответа в ней нет.

## Правила

- **Абсолютный запрет на удаление** (rm/rmdir/del/rmtree — ни в Bash, ни в скриптах).
  Симлинки/junction запрещены. Окружение не чиним — противоречие реальности — СТОП.
- Не менять: оригинальные 26 channels data/tg, data/ukr, work/series (кроме чтения),
  tools/, замороженные тесты предыдущих заданий. Пишет: tdlib/channels.csv,
  tdlib/channels.py, tdlib/events.py, tasks/T21_merge_registry/.
- Запуск `python -I` из корня стенда. Полные rebuild'ы занимают минуты — detached
  не нужен (локально), но вывод прогресса в stdout приветствуется.
- Имена переменных без подчёркивания в начале; в коде tdlib — краткие docstring
  заголовки; магия — в REPORT.

## Когда остановиться и спросить

- Незарегистрированный каталог с сообщениями / строка реестра без каталога.
- Пин-инвариант T00 не сошёлся после слияния (причина не найдена с первой попытки).
- Регистры T19 противоречат диску (числа строк не совпадают).
- Нужны файлы вне списка; объём больше заявленного; сессия близка к обрыву — состояние
  на диск (reconciliation + channels.csv v2 дописаны) + честный итог.

## Вне рамок

- Пересборка base_week/base_index и дневной ряд (T01). Картина покрытия неделя×
  территория×слой (T02v2). Скачивание новых каналов. РНПК-ряд (T23 — задел).
- Ветвь 2 (web/trackers). Изменение detector/territories.

## Отчёт

`tasks/T21_merge_registry/REPORT.md`:

1. Список созданных/изменённых файлов.
2. Команда проверки и её полный вывод.
3. Reconciliation: число каталогов ↔ строк реестра; расхождения (если были) и как
   разрешены; сеттерские строки (ssluchay, mchs_volgograd) — добавлены/дополнены.
4. Coverage preview: территории с ≥ 1 official каналом (число), топ по числу каналов;
   какие из 17 тёмных (T19b §5) закрылись.
5. Superseded documentation (п. 6 порядка) — дословно.
6. Что не удалось / двусмысленности.
7. Строка `скрипт перезапущен после последней правки — да` либо `… — нет`.

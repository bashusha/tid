# Задание T32: синхронизация break'ов v2 — breaks.py, разные мощности, pre-registration

Постановщик — этот чат (ZCode), 28.11.2026. Исполнитель — воркер. Проверка —
test_sync_breaks.py. Python: `.venv/Scripts/python.exe` (numpy, pandas;
wxlib/breaks.py — read-only).

## Цель

Формальный тест синхронизации смен режима по решению 80: единый детектор
`wxlib/breaks.py` (структуры line/hinge/two_lines, NIG + log marginal
likelihood, равномерный приор) на разных мощностях; сверка найденных tau с
глазом-приором (2024-08-01, 2026-05-30); 4 исхода; «не определено» при малой
мощности. Параметры фиксируются ДО прогона (pre-registration, ниже).

## Pre-registration (фиксировано, не менять по ходу)

- Сетки: недельная (ISO, MSK, понедельник) для алертов/radar; **квартальная
  только для суммарного**; агрегаты — из work/index2 (sync_weekly, base2_week,
  base2_day) и work/series2/layer_day.csv (radar).
- Min-сегмент: алерты 6 нед; radar 4 нед; суммарный 6 нед / 2 квартала;
  аэропорты — episode-rate (Пуассон на начала эпизодов/неделю), min 4 нед.
- Детектор: breaks.py, перебор tau по всем точкам сетки, выбор структуры по
  max logml; сравнение структур между собой.
- Допуск: ±1 неделя (месячная сетка — ±1 месяц); «не определено» — если
  событий в окне мало (< 30).
- Глаз-приор: 2024-08-01, 2026-05-30 — сверка, не подгонка.

## Вход (заморожены)

work/index2/{sync_weekly.csv, base2_week.csv, base2_day.csv},
work/series2/layer_day.csv, work/coverage_v2/chain_layers.csv,
projects/2026-11_ru-airspace/work/synthetic/airport_closures.csv,
tdlib/events2.py — только чтение. SHA-256 — в тесте.

## Выход

`work/sync2/`:
1. `breaks_alerts_weekly.csv` — tau, kind, logml, сегменты;
2. `breaks_total_weekly.csv` + `breaks_total_quarterly.csv` — суммарный;
3. `breaks_radar_weekly.csv`;
4. `breaks_airports.py`? нет — `airports_episode_rate.csv` (недельные начала
   эпизодов + break'и);
5. `sync_verdict.md` — таблица «ряд × break'и × tau», сверка с глазом,
   исходы (внешнее/внутреннее/их артефакт/не определено), вывод.
`tasks/T32_sync_breaks/{sync_breaks.py, REPORT.md, progress.log}`.

## Приёмочная проверка

    python -I projects/2026-11_ru-terrorism/tasks/T32_sync_breaks/test_sync_breaks.py

(системный python). ИТОГ. MD5 `01c1f3d367f85e78f74f9251cc4b0bb5`. Проверяет: хеши входов;
структуру 5 CSV (колонки, tau/KPI); pre-registration (min-сегменты, сетки) в
sync_verdict.md; 4 исхода; воспроизводимость (перегон sync_breaks.py →
breaks_alerts_weekly.csv бит-в-бит).

## Правила

- .venv python, `python -I`; wxlib read-only; абсолютный запрет удаления;
  входы не менять; пишет только work/sync2/ и tasks/T32_sync_breaks/.
- Стоп: пины/вход изменены; breaks.py не даёт logml; «не определено» без
  причины; обрыв — состояние на диск.

## Вне рамок

NB-итерация, бюджет T11, модели S3; изменение wxlib.

## Отчёт

REPORT.md: файлы; вывод проверки; таблица break'ов; сверка с глазом; 4 исхода;
строка «скрипт перезапущен — да/нет».
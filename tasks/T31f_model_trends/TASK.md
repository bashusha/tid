# Задание T31f: модель «трендовые формы» (банк 6/6)

Постановщик — этот чат (ZCode), 28.11.2026. Исполнитель — воркер. Проверка —
общая (test_models_bank.py). Python: `.venv/Scripts/python.exe` (numpy, pandas).

## Цель

Сравнение форм тренда на суммарном недельном ряде: линейный / логарифмический
(лог-линейный) / экспоненциальный — с режимными дамми; AIC/BIC; backtest
rolling 2024–2025 с PIT; вывод, какая форма адекватна (или ни одна — режимная).

## Вход (заморожен)

`work/index2/sync_weekly.csv` (week;events) — только чтение.

## Выход

`work/models/trends/`:
1. `fit.json` — model, params (по формам: coef, AIC/BIC), input_sha, date;
2. `backtest.csv` — year;predicted;actual;pit (по лучшей форме или всем);
3. `REPORT.md` (≥ 2 КБ) — с разделом «Актуарный смысл» (форма тренда →
  поведение тарифа: ускорение/насыщение).

## Правила

- .venv python, python -I; numpy/pandas; wxlib read-only; абсолютный запрет
  удаления; входы не менять; пишет только work/models/trends/ и tasks/T31f_model_trends/.
- Тест: python -I projects/2026-11_ru-terrorism/tasks/T31a_model_poisson/test_models_bank.py — прогнать; падает на других — твоя часть готова; тест не менять.
- Стоп: вход изменён; формы не считаются; backtest без PIT; обрыв.

## Вне рамок

NB, иерархическая (T31d/e); S3+.

## Отчёт

REPORT.md; строка «скрипт перезапущен — да/нет».
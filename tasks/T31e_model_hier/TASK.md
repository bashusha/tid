# Задание T31e: модель «иерархическая (partial pooling)» (банк 5/6)

Постановщик — этот чат (ZCode), 28.11.2026. Исполнитель — воркер. Проверка —
общая (test_models_bank.py). Python: `.venv/Scripts/python.exe` (numpy, pandas).

## Цель

Иерархическая модель: территория как группа (partial pooling) — Γ-Пуассон
(empirical Bayes): общий уровень + региональные отклонения с усадкой; режимные
дамми; backtest rolling 2024–2025 с PIT.

## Вход (заморожен)

`work/index2/base2_day.csv`, `base2_week.csv` — только чтение.

## Выход

`work/models/hier/`:
1. `fit.json` — model, params (hyper, α, region effects), input_sha, date;
2. `backtest.csv` — year;predicted;actual;pit;
3. `REPORT.md` (≥ 2 КБ) — с разделом «Актуарный смысл» (что даёт усадка:
  устойчивость малых территорий, заимствование силы).

## Правила

- .venv python, python -I; numpy/pandas; wxlib read-only; абсолютный запрет
  удаления; входы не менять; пишет только work/models/hier/ и tasks/T31e_model_hier/.
- Тест: python -I projects/2026-11_ru-terrorism/tasks/T31a_model_poisson/test_models_bank.py — прогнать; падает на других — твоя часть готова; тест не менять.
- Стоп: вход изменён; усадка не сходится; backtest без PIT; обрыв.

## Вне рамок

NB, тренды (T31d/f); S3+.

## Отчёт

REPORT.md; строка «скрипт перезапущен — да/нет».
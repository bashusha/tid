# Задание T31d: модель «NB (отрицательное биномиальное)» (банк 4/6)

Постановщик — этот чат (ZCode), 28.11.2026. Исполнитель — воркер. Проверка —
общая (test_models_bank.py). Python: `.venv/Scripts/python.exe` (numpy, pandas).

## Цель

NB-GLM (log-link, 2 параметра: mean + dispersion α) на индексном ряду S2 —
итерация после φ = 2,03 у Пуассона (T31a). Тот же дизайн: региональные FE +
режимные дамми; α оценивается; backtest rolling 2024–2025 с PIT (quasi-NB).

## Вход (заморожен)

`work/index2/base2_day.csv`, `base2_week.csv`, `sync_weekly.csv` — только чтение.

## Выход

`work/models/nb/`:
1. `fit.json` — model, params (β, α, φ), input_sha, date;
2. `backtest.csv` — year;predicted;actual;pit (2024–2025, pit ∈ [0,1]);
3. `REPORT.md` (≥ 2 КБ) — с разделом «Актуарный смысл» (что модель может
  показать для тарифа: частота + неопределённость, NB vs Пуассон).

## Правила

- .venv python, python -I; numpy/pandas (statsmodels — если есть в .venv,
  можно; иначе IRLS на numpy); wxlib read-only; абсолютный запрет удаления;
  входы не менять; пишет только work/models/nb/ и tasks/T31d_model_nb/.
- Тест: python -I projects/2026-11_ru-terrorism/tasks/T31a_model_poisson/test_models_bank.py — прогнать; падает на других моделях — твоя часть готова; тест не менять.
- Стоп: вход изменён; α не оценивается; backtest без PIT; обрыв.

## Вне рамок

Иерархическая, тренды (T31e/f); S3+.

## Отчёт

REPORT.md; строка «скрипт перезапущен — да/нет».
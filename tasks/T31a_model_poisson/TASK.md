# Задание T31a: модель «Пуассон + диагностика дисперсии» (банк моделей, 1/3)

Постановщик — этот чат (ZCode), 28.11.2026. Исполнитель — воркер. Проверка —
общая (test_models_bank.py). Python: `.venv/Scripts/python.exe` (numpy, pandas).

## Цель

Первая модель банка: Пуассон (log-link) на индексном ряду S2 (events2, бпла+
ракетная) с региональными фиксированными эффектами и режимными дамми; диагностика
дисперсии φ (Pearson χ²/df); NB — следующей итерацией при φ > 2 (не делаем).

## Вход (заморожен)

`work/index2/base2_day.csv` (date;territory;events), `base2_week.csv`,
`sync_weekly.csv` — только чтение. SHA-256 — в тесте.

## Выход

`work/models/poisson/`:
1. `fit.json` — модель, параметры (коэффициенты, φ, число наблюдений), хеш
   входа, дата;
2. `backtest.csv` — rolling 2024–2025 (train до года, predict год): year,
   predicted, actual, pit (значения в [0,1]);
3. `REPORT.md` (≥ 2 КБ): модель, зачем, fit (коэффициенты/φ), backtest/PIT,
  ограничения (короткий ряд, режимы, экспозиция).

## Правила

- .venv python, `python -I`; stdlib+numpy+pandas; wxlib read-only
  (`wxlib/evaluation.py` — rolling_backtest/PIT по возможности);
  абсолютный запрет удаления; входы не менять; пишет только work/models/poisson/.
- Стоп: пины/вход изменены; φ не считается; backtest без PIT; обрыв — состояние
  на диск.

## Вне рамок

NB, Markov-switching, Hawkes, фрагменты (T31b/T31c); S3+.

## Отчёт

REPORT.md по формату выше; строка «скрипт перезапущен — да/нет».
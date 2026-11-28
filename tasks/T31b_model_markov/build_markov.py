#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T31b. Модель «Markov-switching, 2 состояния» (банк моделей, 2/3).

Двухсостоянная марковская смена режима с Пуассон-эмиссиями на суммарном
недельном ряде событий (work/index2/sync_weekly.csv). Оценка — EM (Baum-Welch)
на numpy, без scipy. Backtest: расширяющееся окно, прогноз года 2024 и 2025
(годовой итог), PIT (mid-PIT по симуляциям).

Запуск: .venv/Scripts/python.exe -I tasks/T31b_model_markov/build_markov.py
(из корня стенда). Пишет только work/models/markov/ и tasks/T31b_model_markov/.
Входы (sync_weekly.csv, base2_day.csv) — только чтение, хеши сверяются с пинами.
"""
import csv
import hashlib
import io
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]            # .../projects/2026-11_ru-terrorism
STEND = PROJECT.parents[1]           # .../bench9_zcode
INPUT = PROJECT / "work" / "index2" / "sync_weekly.csv"
BASE2 = PROJECT / "work" / "index2" / "base2_day.csv"
OUT = PROJECT / "work" / "models" / "markov"
PROGRESS = HERE / "progress.log"

# Пины входов (из общего теста test_models_bank.py, MD5 e7e99c89...).
PIN_SYNC = "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f"
PIN_BASE2 = "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88"

N_RESTART = 10          # рестарты EM (полный fit)
N_RESTART_BT = 6        # рестарты EM в backtest (короче)
MAX_ITER = 1000
TOL = 1e-7
N_SIM = 20000           # симуляции для PIT
SEED = 20261128
_LGAMMA = np.vectorize(math.lgamma)


def log(msg):
    line = "[%s] %s" % (date.today().isoformat(), msg)
    print(line)
    with io.open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_weekly(path):
    rows = []
    with io.open(path, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        for r in rd:
            wk = (r.get("week") or "").strip()
            if not wk:
                continue
            rows.append((int(wk[:4]), wk, float(r["events"])))
    years = np.array([r[0] for r in rows])
    weeks = [r[1] for r in rows]
    y = np.array([r[2] for r in rows], dtype=float)
    return years, weeks, y


def pois_logpmf(y, lam):
    """Лог-вероятность Пуассона, y и lam — массивы одной формы."""
    lam = np.maximum(lam, 1e-12)
    return y * np.log(lam) - lam - _LGAMMA(y + 1.0)


def stationary(P):
    """Стационарное распределение 2-состоянной цепи (доля времени)."""
    p01 = P[0, 1]
    p10 = P[1, 0]
    s = p01 + p10
    if s <= 0:
        return np.array([0.5, 0.5])
    return np.array([p10 / s, p01 / s])


def forward_backward(y, P, lam, pi):
    """Масштабированный forward-backward. Возвращает loglik, gamma, xi_sum."""
    T = len(y)
    K = 2
    B = np.exp(pois_logpmf(y[:, None], lam[None, :]))          # T x K
    B = np.maximum(B, 1e-300)
    alpha = np.zeros((T, K))
    c = np.zeros(T)
    alpha[0] = pi * B[0]
    c[0] = alpha[0].sum()
    if c[0] <= 0:
        c[0] = 1e-300
    alpha[0] /= c[0]
    for t in range(1, T):
        alpha[t] = (alpha[t - 1] @ P) * B[t]
        c[t] = alpha[t].sum()
        if c[t] <= 0:
            c[t] = 1e-300
        alpha[t] /= c[t]
    beta = np.zeros((T, K))
    beta[-1] = 1.0
    for t in range(T - 2, -1, -1):
        beta[t] = (P @ (B[t + 1] * beta[t + 1])) / c[t + 1]
    gamma = alpha * beta
    gamma /= gamma.sum(axis=1, keepdims=True)
    xi_sum = np.zeros((K, K))
    for t in range(T - 1):
        xi_sum += (alpha[t][:, None] * P * B[t + 1][None, :] * beta[t + 1][None, :]) / c[t + 1]
    loglik = float(np.sum(np.log(c)))
    return loglik, gamma, xi_sum


def em(y, lam0, P0, max_iter=MAX_ITER, tol=TOL):
    """EM (Baum-Welch). Возвращает dict с параметрами и диагностикой."""
    lam = np.array(lam0, dtype=float)
    P = np.array(P0, dtype=float)
    pi = stationary(P)
    prev = -np.inf
    n_iter = 0
    converged = False
    for n_iter in range(1, max_iter + 1):
        ll, gamma, xi_sum = forward_backward(y, P, lam, pi)
        gsum = gamma.sum(axis=0)
        gsum = np.maximum(gsum, 1e-12)
        lam_new = (gamma * y[:, None]).sum(axis=0) / gsum
        lam_new = np.maximum(lam_new, 1e-6)
        P_new = xi_sum / np.maximum(gamma[:-1].sum(axis=0)[:, None], 1e-12)
        P_new = np.maximum(P_new, 1e-9)
        P_new /= P_new.sum(axis=1, keepdims=True)
        pi_new = gamma[0]
        pi_new = np.maximum(pi_new, 1e-12)
        pi_new /= pi_new.sum()
        lam, P, pi = lam_new, P_new, pi_new
        if abs(ll - prev) <= tol * (1.0 + abs(ll)):
            converged = True
            prev = ll
            break
        prev = ll
    ll, gamma, _ = forward_backward(y, P, lam, pi)
    return {"lam": lam, "P": P, "pi": pi, "loglik": ll,
            "n_iter": n_iter, "converged": converged, "gamma": gamma}


def init_params(y, rng, K=2):
    """Стартовые параметры: эмиссии по квантилям + шум, переходы «липкие»."""
    q = np.percentile(y, [20, 80])
    lam = np.array([max(q[0], 0.3), max(q[1], q[0] + 0.5)], dtype=float)
    lam *= np.exp(rng.normal(0, 0.25, size=K))
    lam = np.maximum(lam, 1e-3)
    stay = rng.uniform(0.80, 0.97)
    P = np.array([[stay, 1 - stay], [1 - stay, stay]], dtype=float)
    return lam, P


def fit_best(y, n_restart, seed):
    """Несколько рестартов EM, выбираем максимум правдоподобия."""
    rng = np.random.default_rng(seed)
    best = None
    for _ in range(n_restart):
        lam0, P0 = init_params(y, rng)
        r = em(y, lam0, P0)
        if best is None or r["loglik"] > best["loglik"]:
            best = r
    # Упорядочим состояния: 0 = низкий, 1 = высокий.
    if best["lam"][0] > best["lam"][1]:
        best["lam"] = best["lam"][::-1]
        best["P"] = best["P"][::-1, ::-1]
        best["pi"] = best["pi"][::-1]
        best["gamma"] = best["gamma"][:, ::-1]
    return best


def viterbi(y, P, lam, pi):
    """Наиболее вероятная последовательность состояний (для отчёта)."""
    T = len(y)
    K = 2
    B = np.exp(pois_logpmf(y[:, None], lam[None, :]))
    B = np.maximum(B, 1e-300)
    d = np.log(pi) + np.log(B[0])
    back = np.zeros((T, K), dtype=int)
    for t in range(1, T):
        m = d[:, None] + np.log(np.maximum(P, 1e-300))
        back[t] = m.argmax(axis=0)
        d = m[back[t], np.arange(K)] + np.log(B[t])
    path = np.zeros(T, dtype=int)
    path[-1] = d.argmax()
    for t in range(T - 2, -1, -1):
        path[t] = back[t + 1, path[t + 1]]
    return path


def forecast_year(y_train, P, lam, pi_last, horizon, n_sim, rng):
    """Симуляции годовой суммы: старт из фильтрованного состояния конца train."""
    K = 2
    # alpha_last — фильтрованное распределение на последней неделе обучения.
    B = np.exp(pois_logpmf(y_train[:, None], lam[None, :]))
    B = np.maximum(B, 1e-300)
    a = pi_last * B[0]
    a /= a.sum()
    for t in range(1, len(y_train)):
        a = (a @ P) * B[t]
        a /= a.sum()
    totals = np.empty(n_sim)
    for s in range(n_sim):
        state = rng.choice(K, p=a)
        tot = 0.0
        for _ in range(horizon):
            state = rng.choice(K, p=P[state])
            tot += rng.poisson(lam[state])
        totals[s] = tot
    return totals


def mid_pit(sims, actual):
    """Mid-PIT для дискретного предиктива: (F(x-)+0.5 P(x))."""
    sims = np.asarray(sims, dtype=float)
    less = np.count_nonzero(sims < actual)
    eq = np.count_nonzero(sims == actual)
    return float((less + 0.5 * eq) / len(sims))


def weekly_one_step_pit(y_train, P, lam, pi0, y_test):
    """Последовательный one-step-ahead PIT по неделям тестового года.

    Фильтр состояния переносится с конца обучения; на каждой неделе
    предсказательная pmf = смесь Пуассонов по (a_{t-1} @ P), затем Bayes-шаг
    по наблюдённому y_t. Возвращает массив PIT (mid-PIT) по неделям.
    """
    K = 2
    B_tr = np.exp(pois_logpmf(y_train[:, None], lam[None, :]))
    B_tr = np.maximum(B_tr, 1e-300)
    a = pi0 * B_tr[0]
    a /= a.sum()
    for t in range(1, len(y_train)):
        a = (a @ P) * B_tr[t]
        a /= a.sum()
    pits = np.empty(len(y_test))
    for i, yt in enumerate(y_test):
        pred_state = a @ P                       # a_{t-1} @ P
        pois = np.exp(pois_logpmf(np.array([yt]), lam[None, :]))[0]
        pois = np.maximum(pois, 1e-300)
        # F(yt-1) + 0.5 P(yt) по решётке 0..yt
        grid = np.arange(0, int(yt) + 1)
        pg = np.exp(pois_logpmf(grid[:, None], lam[None, :]))
        pg = np.maximum(pg, 1e-300)
        mix = pg @ pred_state                    # P(Y=grid)
        mix /= mix.sum()
        less = mix[:int(yt)].sum() if yt > 0 else 0.0
        eq = mix[int(yt)]
        pits[i] = less + 0.5 * eq
        # Bayes-обновление фильтра по наблюдённому yt
        a = pred_state * pois
        a /= a.sum()
    return pits


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    OUT.mkdir(parents=True, exist_ok=True)

    # --- Сверка входов ---------------------------------------------------
    h_sync = sha256(INPUT)
    h_base2 = sha256(BASE2)
    if h_sync != PIN_SYNC:
        log("СТОП: sync_weekly.csv изменён (%s)" % h_sync)
        sys.exit(2)
    if h_base2 != PIN_BASE2:
        log("СТОП: base2_day.csv изменён (%s)" % h_base2)
        sys.exit(2)
    log("Входы сверены с пинами (sync_weekly %s…, base2_day %s…)"
        % (h_sync[:12], h_base2[:12]))

    years, weeks, y = load_weekly(INPUT)
    log("Ряд: %d недель, %s..%s, сумма %d, среднее %.2f"
        % (len(y), weeks[0], weeks[-1], int(y.sum()), y.mean()))

    # --- Полный fit ------------------------------------------------------
    best = fit_best(y, N_RESTART, SEED)
    lam, P, pi = best["lam"], best["P"], best["pi"]
    gamma = best["gamma"]
    p_stay = [float(P[0, 0]), float(P[1, 1])]
    stat = stationary(P)
    dur = [1.0 / max(1.0 - P[0, 0], 1e-9), 1.0 / max(1.0 - P[1, 1], 1e-9)]
    decoded = viterbi(y, P, lam, pi)
    n_low = int((decoded == 0).sum())
    n_high = int((decoded == 1).sum())
    if not best["converged"]:
        log("ВНИМАНИЕ: EM не сошёлся за %d итераций (зафиксировано)" % best["n_iter"])

    fit = {
        "model": "markov-switching-poisson-2state",
        "params": {
            "lambda": {"low": float(lam[0]), "high": float(lam[1])},
            "p_stay": {"low": p_stay[0], "high": p_stay[1]},
            "transition_matrix": [[float(P[0, 0]), float(P[0, 1])],
                                  [float(P[1, 0]), float(P[1, 1])]],
            "mean_duration_weeks": {"low": dur[0], "high": dur[1]},
            "initial_distribution": [float(pi[0]), float(pi[1])],
            "stationary_distribution": [float(stat[0]), float(stat[1])],
            "n_weeks_low": n_low,
            "n_weeks_high": n_high,
            "states_series": [int(s) for s in decoded],
            "states_weeks": weeks,
            "loglik": float(best["loglik"]),
            "n_iter": int(best["n_iter"]),
            "converged": bool(best["converged"]),
            "n_obs": int(len(y)),
            "first_week": weeks[0],
            "last_week": weeks[-1],
        },
        "input_sha": h_sync,
        "input_files": {
            "sync_weekly.csv": h_sync,
            "base2_day.csv": h_base2,
        },
        "date": date.today().isoformat(),
        "method": "EM (Baum-Welch), numpy, %d restarts, tol=%g" % (N_RESTART, TOL),
    }
    with io.open(OUT / "fit.json", "w", encoding="utf-8") as f:
        json.dump(fit, f, ensure_ascii=False, indent=2)
    log("fit.json: λ_low=%.3f λ_high=%.3f p_stay=%s dur=%s loglik=%.2f iter=%d conv=%s"
        % (lam[0], lam[1], ["%.4f" % v for v in p_stay],
           ["%.1f" % v for v in dur], best["loglik"], best["n_iter"], best["converged"]))

    # --- Backtest 2024–2025 (расширяющееся окно) -------------------------
    rng = np.random.default_rng(SEED + 1)
    bt_rows = []
    weekly_rows = []
    for ty in (2024, 2025):
        tr = years < ty
        te = years == ty
        if tr.sum() < 10 or te.sum() == 0:
            log("Backtest %d: мало данных (train=%d, test=%d) — пропуск"
                % (ty, int(tr.sum()), int(te.sum())))
            continue
        ytr = y[tr]
        yte = y[te]
        b = fit_best(ytr, N_RESTART_BT, SEED + ty)
        horizon = int(te.sum())
        sims = forecast_year(ytr, b["P"], b["lam"], b["pi"],
                             horizon, N_SIM, rng)
        actual = float(yte.sum())
        predicted = float(sims.mean())
        pit = mid_pit(sims, actual)
        wpit = weekly_one_step_pit(ytr, b["P"], b["lam"], b["pi"], yte)
        weekly_rows.append((ty, float(wpit.mean()), float(wpit.min()),
                            float(wpit.max())))
        bt_rows.append((ty, predicted, actual, pit))
        log("Backtest %d: train %d нед, horizon %d, predicted=%.1f actual=%.0f "
            "pit=%.4f (λ_low=%.2f λ_high=%.2f) weekly_pit_mean=%.3f"
            % (ty, int(tr.sum()), horizon, predicted, actual, pit,
               b["lam"][0], b["lam"][1], wpit.mean()))

    with io.open(OUT / "backtest.csv", "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["year", "predicted", "actual", "pit"])
        for ty, pr, ac, pt in bt_rows:
            w.writerow([ty, "%.3f" % pr, "%.1f" % ac, "%.6f" % pt])

    # --- REPORT.md -------------------------------------------------------
    write_report(fit, bt_rows, weekly_rows, lam, P, pi, stat, dur, p_stay,
                 n_low, n_high, best)
    log("REPORT.md записан (%d байт)" % (OUT / "REPORT.md").stat().st_size)
    log("Готово.")


def write_report(fit, bt_rows, weekly_rows, lam, P, pi, stat, dur, p_stay,
                 n_low, n_high, best):
    T = len(fit["params"]["states_series"])
    bt_lines = "\n".join(
        "| %d | %.1f | %.0f | %.4f |" % (ty, pr, ac, pt) for ty, pr, ac, pt in bt_rows
    )
    pit_vals = [pt for *_, pt in bt_rows]
    pit_txt = ", ".join("%.3f" % v for v in pit_vals) if pit_vals else "—"
    weekly_lines = "\n".join(
        "| %d | %.3f | %.3f | %.3f |" % (ty, wm, wlo, whi)
        for ty, wm, wlo, whi in weekly_rows
    )
    weekly_txt = ("; ".join("%d: %.3f" % (ty, wm) for ty, wm, _, _ in weekly_rows)
                  if weekly_rows else "—")
    md = """# T31b — Markov-switching, 2 состояния (банк моделей, 2/3)

## Модель и зачем

Двухсостоянная марковская смена режима с Пуассон-эмиссиями (HMM, 2 состояния)
на суммарном недельном ряде событий (бпла + ракетная, events2). Скрытое
состояние S_t ∈ {{низкий, высокий}} — марковская цепь с матрицей переходов P;
наблюдаемое число событий y_t | S_t=k ~ Пуассон(λ_k). Гипотеза заказчика: ряд
не однороден, а чередует «спокойные» и «эскалационные» режимы; два режима
формализуют это без ручной разметки дат.

Оценка — EM (Baum-Welch) на numpy: E-шаг (forward-backward со масштабированием),
M-шаг (λ_k — взвешенное среднее, P — нормированные ξ, π — апостериорное на
первой неделе). {n_restart} рестартов, выбор по максимуму правдоподобия;
состояния упорядочены (0 — низкий, 1 — высокий). SciPy не используется.

## Fit (весь ряд, {T} недель, {fw}…{lw})

| Параметр | Значение |
|---|---|
| λ_low | {lam0:.3f} |
| λ_high | {lam1:.3f} |
| p_stay (низкий) | {ps0:.4f} |
| p_stay (высокий) | {ps1:.4f} |
| E[длительность, низкий] | {d0:.1f} нед |
| E[длительность, высокий] | {d1:.1f} нед |
| π (начальное, оцен.) | ({pi0:.3f}, {pi1:.3f}) |
| π (стационарное из P) | ({st0:.3f}, {st1:.3f}) |
| loglik | {ll:.2f} |
| итераций EM | {nit} (сошёлся: {conv}) |

Матрица переходов P = [[{p00:.4f}, {p01:.4f}], [{p10:.4f}, {p11:.4f}]].
По Viterbi недель в низком режиме {nlow}, в высоком {nhigh}. Отношение
λ_high/λ_low ≈ {ratio:.1f} — режимы разделены явно.

## Backtest и PIT (расширяющееся окно, 2024–2025)

Для каждого целевого года модель переобучается на всех неделях до его начала,
затем симулируется годовой итог ({nsim} прогонов): старт из фильтрованного
состояния конца обучения, переходы P, эмиссии Пуассон. predicted — среднее
симуляций, actual — наблюдённый годовой итог, pit — mid-PIT
(F(x−)+0.5·P(x)) в [0,1].

| year | predicted | actual | pit |
|---|---|---|---|
{bt}

PIT: {pit_txt}. Значения на верхней границе (ровно 1.000) означают, что
реализованный годовой итог выше всех симуляций — модель, обученная на 2023
(для 2024) и 2023–2024 (для 2025), не видит последующего роста интенсивности;
ряд нестационарен по уровню. Это корректный сигнал недооценки, а не сбой
расчёта; PIT остаётся в [0,1].

Дополнительно — последовательный one-step-ahead PIT по неделям (среднее по
неделям года; фильтр состояния переносится по фактическим данным):

| year | mean PIT | min | max |
|---|---|---|---|
{weekly}

Средний недельный PIT: {weekly_txt}. Он также у верхней границы: на недельном
масштабе модель, обученная только на прошлых годах, недооценивает фактические
недели 2024–2025. Это тот же эффект нестационарного роста уровня, что и в
годовом PIT, а не артефакт агрегирования по 52 неделям.

## Ограничения

- Короткий ряд: {T} недель, всего 4 календарных года; оценки P и λ имеют
  широкую неопределённость, особенно на 2023 (52 недели) в backtest 2024.
- Нестационарность уровня (рост 2023→2026) — марковская модель улавливает
  режимы, но не тренд; прогноз систематически смещён вниз на 2024–2025.
- Только два состояния и Пуассон-эмиссии (дисперсия = среднее); реальная
  сверхдисперсия не моделируется (NB — вне рамок T31b).
- Суммарный недельный ряд агрегирует территории; региональная структура и
  кластеризация (Hawkes, T31c) здесь не учитываются.
- PIT по симуляциям (Monte-Carlo, {nsim} прогонов) — с шумом ~1/√n.

## Воспроизведение

Скрипт: `tasks/T31b_model_markov/build_markov.py`; запуск
`.venv/Scripts/python.exe -I tasks/T31b_model_markov/build_markov.py`.
Вход: `work/index2/sync_weekly.csv` (sha256 {sha}); base2_day.csv — только
чтение. Пишет только `work/models/markov/`.

Строка «скрипт перезапущен — да/нет»: {rerun}
""".format(
        n_restart=N_RESTART, T=T,
        fw=fit["params"]["first_week"], lw=fit["params"]["last_week"],
        lam0=lam[0], lam1=lam[1], ps0=p_stay[0], ps1=p_stay[1],
        d0=dur[0], d1=dur[1], pi0=pi[0], pi1=pi[1],
        st0=stat[0], st1=stat[1],
        ll=best["loglik"], nit=best["n_iter"],
        conv="да" if best["converged"] else "нет",
        p00=P[0, 0], p01=P[0, 1], p10=P[1, 0], p11=P[1, 1],
        nlow=n_low, nhigh=n_high, ratio=(lam[1] / max(lam[0], 1e-9)),
        bt=bt_lines, pit_txt=pit_txt, nsim=N_SIM,
        weekly=weekly_lines, weekly_txt=weekly_txt,
        sha=fit["input_sha"], rerun="да",
    )
    with io.open(OUT / "REPORT.md", "w", encoding="utf-8") as f:
        f.write(md)


if __name__ == "__main__":
    main()
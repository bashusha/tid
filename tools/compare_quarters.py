#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Короткий горизонт: те же 6 моделей на НЕДЕЛЬНОЙ сетке, предиктант — квартал.

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/compare_quarters.py

Почему недельная сетка: дневную фактуру при сравнении терять можно (решение
заказчика); на одной неделе = одна ячейка, горизонт квартала = 13 недель,
любой горизонт — срез. Модели те же по форме, что в банке (Пуассон/NB/иерархия
с режимными дамми, Markov 2-сост., Hawkes эксп., тренд линейный), но fit на
недельном ряду. Это НЕ переделка банка — банк остаётся принятым; здесь проверка
одного вопроса: калибруется ли модель на квартале.

Цели: 2024Q3 … 2025Q4 (полные). 2026Q4 неполный (до 27.11) — исключён.
Выход: work/compare/{backtest_quarters.csv,summary_quarters.csv,summary_quarters.json}
"""
import io
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
OUT = PROJ / "work" / "compare"
sys.path.insert(0, str(STEND))
from wxlib import evaluation as wx  # noqa: E402
from wxlib.seasonal import crps_ensemble  # noqa: E402

N_SIM = 4000
SEED = 7
RUN_DATE = date(2026, 11, 28).isoformat()
REGIMES = [("2024-08", date(2024, 8, 1)), ("2026-05-30", date(2026, 5, 30))]


def regime_week(cd):
    return date.fromisocalendar(*cd.isocalendar()[:3])


def log(m):
    print(m, flush=True)


def qkey(d):
    return (d.year, (d.month - 1) // 3 + 1)


def quarter_bounds(y, q):
    sm = 3 * (q - 1) + 1
    s = date(y, sm, 1)
    ny, nq = (y + 1, 1) if q == 4 else (y, q + 1)
    return s, date(ny, 3 * (nq - 1) + 1, 1)


def monday(w):
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def load_weekly():
    m = load("T31b_model_markov/build_markov.py", "cq_markov")
    return m.load_weekly(m.INPUT)


def load(rel, name):
    import importlib.util
    spec = importlib.util.spec_from_file_location(name, TASKS / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


TASKS = PROJ / "tasks"


# ------------------------------------------------------------------ модели
def design(weeks):
    """const + t + режимные дамми; weeks — список ISO-недель."""
    n = len(weeks)
    cols = [np.ones(n), np.arange(n, dtype=float)]
    for cname, cd in REGIMES:
        rw = regime_week(cd)
        cols.append(np.array([1.0 if monday(w) >= rw else 0.0 for w in weeks]))
    return np.column_stack(cols)


def fit_poisson(X, y, max_iter=200, tol=1e-9):
    n, p = X.shape
    beta = np.zeros(p)
    beta[0] = math.log(max(y.mean(), 1e-6))
    dev_prev, it = None, 0
    for it in range(1, max_iter + 1):
        mu = np.exp(np.clip(X @ beta, -30, 30))
        H = (X.T * mu) @ X
        g = X.T @ (y - mu)
        try:
            step = np.linalg.solve(H + 1e-9 * np.eye(p), g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H + 1e-9 * np.eye(p), g, rcond=None)[0]
        mx = float(np.max(np.abs(step)))
        if mx > 5.0:
            step = step * (5.0 / mx)
        beta = beta + step
        mu = np.exp(np.clip(X @ beta, -30, 30))
        dev = 2.0 * float(np.sum(y * np.log(np.where(y > 0, y / mu, 1.0)) - (y - mu)))
        if dev_prev is not None and abs(dev - dev_prev) < tol * (1.0 + abs(dev)):
            break
        dev_prev = dev
    mu = np.exp(np.clip(X @ beta, -30, 30))
    phi = float(np.sum((y - mu) ** 2 / mu)) / (n - p)
    return beta, mu, phi


def sim_negbin(lam, phi, n, rng):
    if phi <= 1.0 + 1e-9:
        return rng.poisson(lam, n).astype(float)
    r = lam / (phi - 1.0)
    return rng.negative_binomial(r, 1.0 / phi, n).astype(float)


def f_poisson(ytr, Xtr, Xte, h, rng, phi=None):
    beta, mu, ph = fit_poisson(Xtr, ytr)
    ph = max(ph, 1.0) if phi is None else phi
    mu_te = np.exp(np.clip(Xte @ beta, -30, 30))
    return sim_negbin(float(mu_te.sum()), ph, N_SIM, rng), float(mu_te.sum()), ph


def f_nb(ytr, Xtr, Xte, h, rng, phi=None):
    beta, mu, ph = fit_poisson(Xtr, ytr)
    a = max(ph - 1.0, 1e-6)
    mu_te = np.exp(np.clip(Xte @ beta, -30, 30))
    lam = float(mu_te.sum())
    r = 1.0 / a
    p = r / (r + lam)
    return rng.negative_binomial(r, p, N_SIM).astype(float), lam, a


def f_hier(ytr, Xtr, Xte, h, rng, phi=None):
    beta, mu, ph = fit_poisson(Xtr, ytr)
    a = max(1.0 / max(ph - 1.0, 1e-6), 1e-3)
    mu_te = np.exp(np.clip(Xte @ beta, -30, 30))
    lam = float(mu_te.sum())
    # апостериорное theta по обучающему окну → Gamma-Poisson на тесте
    th = rng.gamma(a, 1.0 / a, size=len(ytr))
    lam_tr = float(mu.sum())
    th_mean = float(th.mean())
    # предиктив: NB с mean=lam*th_mean, var=lam*th_mean + (lam)^2/a
    m = lam * th_mean
    v = m + (lam ** 2) / a
    if v <= m + 1e-9:
        return rng.poisson(m, N_SIM).astype(float), m, a
    r = m * m / (v - m)
    p = r / (r + m)
    return rng.negative_binomial(r, p, N_SIM).astype(float), m, a


def f_markov(ytr, Xtr, Xte, h, rng, phi=None):
    m = sys.modules["cq_markov"]
    best = None
    for s in range(10):
        r = np.random.default_rng(100 + s)
        lam = np.array([max(ytr.mean() * 0.3, 1e-3), max(ytr.mean() * 2.0, 1e-3)])
        P = np.array([[0.95, 0.05], [0.05, 0.95]])
        pi = np.array([0.5, 0.5])
        prev = -1e18
        T = len(ytr)
        for _ in range(300):
            al = np.zeros((T, 2))
            al[0] = pi * np.exp(-lam + ytr[0] * np.log(lam) - math.lgamma(ytr[0] + 1.0))
            for t in range(1, T):
                emit = np.exp(-lam + ytr[t] * np.log(lam) - math.lgamma(ytr[t] + 1.0))
                al[t] = (al[t - 1] @ P) * emit
                sm = al[t].sum()
                if sm > 0:
                    al[t] /= sm
            ll = float(np.log(max(al[T - 1].sum(), 1e-300)))
            be = np.ones((T, 2))
            for t in range(T - 2, -1, -1):
                emit = np.exp(-lam + ytr[t + 1] * np.log(lam) - math.lgamma(ytr[t + 1] + 1.0))
                be[t] = P @ (emit * be[t + 1])
                mx = be[t].max()
                if mx > 0:
                    be[t] /= mx
            g = al * be
            g /= np.maximum(g.sum(axis=1, keepdims=True), 1e-300)
            xi = np.zeros((T - 1, 2, 2))
            for t in range(T - 1):
                emit = np.exp(-lam + ytr[t + 1] * np.log(lam) - math.lgamma(ytr[t + 1] + 1.0))
                num = np.outer(al[t], emit * be[t + 1]) * P
                xi[t] = num / max(num.sum(), 1e-300)
            P = xi.sum(axis=0) + 1e-9
            P /= P.sum(axis=1, keepdims=True)
            pi = g[0]
            lam = np.maximum((g * ytr[:, None]).sum(axis=0) / np.maximum(g.sum(axis=0), 1e-9), 1e-3)
            if abs(ll - prev) < 1e-6 * (1 + abs(ll)):
                prev = ll
                break
            prev = ll
        if best is None or prev > best[0]:
            best = (prev, lam, P, pi)
    _, lam, P, pi = best
    stat = np.linalg.solve((np.eye(2) - P.T + np.ones((2, 2))), np.array([1.0, 1.0]))
    stat = np.maximum(stat, 0.0)
    stat /= stat.sum()
    tot = np.zeros(N_SIM)
    s = int(rng.choice(2, p=stat))
    for _ in range(h):
        tot += rng.poisson(lam[s], N_SIM)
        s = int(rng.choice(2, p=P[s]))
    return tot, float(np.dot(stat, lam) * h), float(lam.max())


def f_hawkes(ytr, Xtr, Xte, h, rng, S=None, E=None):
    from datetime import datetime
    m = load("T31c_model_hawkes/build_hawkes.py", "cq_hawkes")
    base2, _, _ = m.load_base2()
    t_all = np.sort(m.to_days(base2))
    O = m.ORIGIN
    S = datetime(S.year, S.month, S.day)
    E = datetime(E.year, E.month, E.day)
    hist = m.hist_before(t_all, S)
    f = m.fit_hawkes(hist, maxiter=1200, n_starts=4)
    smp = m.simulate_counts(f, t_all, S, E, N_SIM, m.SEED)
    pred = m.hawkes_mean_count(f, S, E, t_all)
    if not math.isfinite(pred):
        pred = float(smp.mean())
    return smp.astype(float), float(pred), float(f["branch_ratio"])


def f_trends(ytr, Xtr, Xte, h, rng, phi=None):
    beta, *_ = np.linalg.lstsq(Xtr, ytr, rcond=None)
    mu = Xtr @ beta
    rss = float(((ytr - mu) ** 2).sum())
    s2 = rss / max(len(ytr) - Xtr.shape[1], 1)
    mu_te = Xte @ beta
    tot = rng.normal(float(mu_te.sum()), math.sqrt(s2 * h), N_SIM)
    return np.maximum(tot, 0.0), float(mu_te.sum()), s2


METHODS = [("poisson", "Пуассон (недельный)"), ("nb", "NB (недельный)"),
           ("hier", "Иерархия (недельный)"), ("markov", "Markov 2-сост."),
           ("hawkes", "Hawkes"), ("trends", "Тренд (линейный)")]
FNS = {"poisson": f_poisson, "nb": f_nb, "hier": f_hier, "markov": f_markov,
       "hawkes": f_hawkes, "trends": f_trends}


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    years, weeks, y = load_weekly()
    wk_mon = [monday(w) for w in weeks]
    log("недель %d (%s…%s), сумма %d" % (len(weeks), weeks[0], weeks[-1], int(y.sum())))

    rows = []
    for ty in (2024, 2025):
        for q in (1, 2, 3, 4):
            s, e = quarter_bounds(ty, q)
            tr = np.array([d < s for d in wk_mon])
            te = np.array([s <= d < e for d in wk_mon])
            if tr.sum() < 8 or te.sum() == 0:
                continue
            h = int(te.sum())
            ytr = y[tr]
            Xtr = design([weeks[i] for i in np.where(tr)[0]])
            Xte = design([weeks[i] for i in np.where(te)[0]])
            act = float(y[te].sum())
            log("%dQ%d: train %d нед, test %d нед, факт %.0f" % (ty, q, tr.sum(), h, act))
            for name, label in METHODS:
                rng = np.random.default_rng(SEED + ty * 10 + q)
                if name == "hawkes":
                    smp, point, extra = f_hawkes(ytr, Xtr, Xte, h, rng, S=s, E=e)
                else:
                    smp, point, extra = FNS[name](ytr, Xtr, Xte, h, rng)
                qs = np.quantile(smp, np.linspace(0.005, 0.995, 199))
                p = float(wx.pit(qs, act))
                cr = float(crps_ensemble(smp, act))
                rows.append({"year": ty, "quarter": q, "model": name, "label": label,
                             "predicted": point, "actual": act, "pit": p, "crps": cr,
                             "q05": float(np.quantile(smp, 0.05)),
                             "q95": float(np.quantile(smp, 0.95)), "n_weeks": h})
                log("  %-8s pred %7.0f fact %6.0f PIT %.3f CRPS %7.1f"
                    % (name, point, act, p, cr))

    with io.open(OUT / "backtest_quarters.csv", "w", encoding="utf-8", newline="") as f:
        f.write("year;quarter;model;label;predicted;actual;pit;crps;q05;q95;n_weeks\n")
        for r in rows:
            f.write("%d;%d;%s;%s;%.1f;%.0f;%.4f;%.1f;%.1f;%.1f;%d\n"
                    % (r["year"], r["quarter"], r["model"], r["label"], r["predicted"],
                       r["actual"], r["pit"], r["crps"], r["q05"], r["q95"], r["n_weeks"]))

    summary = []
    for name, _ in METHODS:
        rs = [r for r in rows if r["model"] == name]
        summary.append({"model": name,
                        "pit_mean": float(np.mean([r["pit"] for r in rs])),
                        "crps_mean": float(np.mean([r["crps"] for r in rs])),
                        "cov90": float(np.mean([1.0 if r["q05"] <= r["actual"] <= r["q95"]
                                                else 0.0 for r in rs])),
                        "rel_bias": float(np.mean([(r["predicted"] - r["actual"]) / r["actual"]
                                                   for r in rs]))})
    summary.sort(key=lambda x: x["crps_mean"])
    with io.open(OUT / "summary_quarters.json", "w", encoding="utf-8") as f:
        json.dump({"date": RUN_DATE, "horizon": "quarter", "n_sim": N_SIM,
                   "models": summary}, f, ensure_ascii=False, indent=1)
    with io.open(OUT / "summary_quarters.csv", "w", encoding="utf-8", newline="") as f:
        f.write("model;pit_mean;crps_mean;cov90;rel_bias\n")
        for r in summary:
            f.write("%s;%.4f;%.1f;%.3f;%.4f\n" % (r["model"], r["pit_mean"],
                                                  r["crps_mean"], r["cov90"], r["rel_bias"]))
    for r in summary:
        log("  %-8s CRPS %7.1f PIT %.3f cov90 %.2f bias %+.1f%%"
            % (r["model"], r["crps_mean"], r["pit_mean"], r["cov90"],
               100 * r["rel_bias"]))


if __name__ == "__main__":
    main()
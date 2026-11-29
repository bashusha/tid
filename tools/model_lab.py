#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Лаборатория моделей частоты (оценка внутри ноутбука — прототип).

Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/model_lab.py
Вход read-only: work/index2/{sync_weekly.csv, base2_week.csv, base2_day.csv}.
Часть 1: данные, Пуассон-GLM, NB2, piecewise trend.
"""
import csv
import io
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
IDX = PROJ / "work" / "index2"
REGIMES = [("2024-08", date(2024, 8, 1)), ("2026-05-30", date(2026, 5, 30))]


def load_weekly():
    with io.open(IDX / "sync_weekly.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    weeks = [r["week"] for r in rows]
    y = np.array([float(r["events"]) for r in rows])
    return weeks, y


def monday(w):
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def design(weeks, train_mask=None):
    n = len(weeks)
    cols = [np.ones(n), np.arange(n, dtype=float)]
    names = ["const", "t"]
    for nm, d in REGIMES:
        cols.append(np.array([1.0 if monday(w) >= d else 0.0 for w in weeks]))
        names.append("regime[%s]" % nm)
    return np.column_stack(cols), names


def fit_poisson(X, y, max_iter=100, tol=1e-9):
    n, p = X.shape
    beta = np.zeros(p)
    beta[0] = math.log(max(y.mean(), 1e-6))
    for _ in range(max_iter):
        mu = np.exp(np.clip(X @ beta, -30, 30))
        H = (X.T * mu) @ X
        g = X.T @ (y - mu)
        step = np.linalg.solve(H + 1e-9 * np.eye(p), g)
        beta = beta + step
        if np.max(np.abs(step)) < tol:
            break
    mu = np.exp(np.clip(X @ beta, -30, 30))
    phi = float(np.sum((y - mu) ** 2 / mu) / (n - p))
    ll = float(np.sum(y * np.log(mu) - mu - np.array([math.lgamma(v + 1) for v in y])))
    return {"beta": beta, "mu": mu, "phi": phi, "ll": ll, "aic": -2 * ll + 2 * p}


def _nb_ll(y, mu, alpha):
    r = 1.0 / alpha
    ll = 0.0
    for i, v in enumerate(y):
        ll += (math.lgamma(v + r) - math.lgamma(r) - math.lgamma(v + 1)
               + r * math.log(r / (r + mu[i])) + v * math.log(mu[i] / (r + mu[i])))
    return ll


def fit_nb(X, y, n_outer=3, max_iter=40, tol=1e-8):
    """NB2: alpha по максимуму правдоподобия (golden), beta — IRLS."""
    f = fit_poisson(X, y)
    beta, mu = f["beta"].copy(), f["mu"]
    alpha = 0.5
    for _ in range(n_outer):
        lo, hi = 1e-4, 5.0
        gr = (math.sqrt(5) - 1) / 2
        c, d = hi - gr * (hi - lo), lo + gr * (hi - lo)
        fc, fd = _nb_ll(y, mu, c), _nb_ll(y, mu, d)
        for _ in range(30):
            if fc > fd:
                hi, d, fd = d, c, fc
                c = hi - gr * (hi - lo)
                fc = _nb_ll(y, mu, c)
            else:
                lo, c, fc = c, d, fd
                d = lo + gr * (hi - lo)
                fd = _nb_ll(y, mu, d)
        alpha = (lo + hi) / 2
        for _ in range(max_iter):
            W = mu / (1.0 + alpha * mu)
            H = (X.T * W) @ X
            g = X.T @ ((y - mu) / (1.0 + alpha * mu))
            step = np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
            beta = beta + step
            mu = np.exp(np.clip(X @ beta, -30, 30))
            if np.max(np.abs(step)) < tol:
                break
    ll = _nb_ll(y, mu, alpha)
    return {"beta": beta, "mu": mu, "alpha": alpha, "ll": ll,
            "aic": -2 * ll + 2 * (X.shape[1] + 1)}


def fit_piecewise_trend(weeks, y, taus):
    """Тренд до/после точки: y = b0 + b1*t + b2*max(0,t-tau) + режимы."""
    n = len(y)
    t = np.arange(n, dtype=float)
    best = None
    for tau in taus:
        X = np.column_stack([np.ones(n), t, np.maximum(0.0, t - tau)] +
                            [np.array([1.0 if monday(w) >= d else 0.0 for w in weeks]) for _, d in REGIMES])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        rss = float(resid @ resid)
        k = X.shape[1] + 1
        aic = n * math.log(rss / n) + 2 * k
        if best is None or aic < best["aic"]:
            best = {"tau": tau, "beta": beta, "rss": rss, "aic": aic, "b1": beta[1], "b2": beta[2]}
    return best


def load_panel():
    """Панель день x территория (как в принятых T31a/T31d)."""
    with io.open(IDX / "base2_day.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    terr = sorted({r["territory"] for r in rows})
    dates = sorted({r["date"] for r in rows})
    tmap = {t: i for i, t in enumerate(terr)}
    dmap = {d: i for i, d in enumerate(dates)}
    y = np.zeros((len(dates), len(terr)))
    for r in rows:
        y[dmap[r["date"]], tmap[r["territory"]]] = float(r["events"])
    return dates, terr, y


def design_panel(dates, terr):
    """const + territory FE + regime dummies (панель день x территория)."""
    n = len(dates) * len(terr)
    X = np.zeros((n, 1 + len(terr) + len(REGIMES)))
    X[:, 0] = 1.0
    k = 1
    for i in range(1, len(terr)):
        X[:, k] = np.tile(np.eye(len(terr))[i], len(dates))
        k += 1
    for _, d in REGIMES:
        col = np.array([1.0 if date.fromisoformat(dt) >= d else 0.0 for dt in dates])
        X[:, k] = np.repeat(col, len(terr))
        k += 1
    return X




def fit_markov(y, n_restart=6, seed=1, tol=1e-6, max_iter=300):
    """2-состояние Markov-switching Poisson (EM, Baum-Welch)."""
    T = len(y)
    best = None
    for s in range(n_restart):
        rng = np.random.default_rng(seed + s)
        lam = np.array([max(y.mean() * 0.3, 1e-3), max(y.mean() * 2.0, 1e-3)])
        P = np.array([[0.95, 0.05], [0.05, 0.95]])
        pi = np.array([0.5, 0.5])
        prev = -1e18
        for _ in range(max_iter):
            al = np.zeros((T, 2))
            lg = np.array([math.lgamma(v + 1) for v in y])
            emit0 = np.exp(-lam[None, :] + y[:, None] * np.log(lam)[None, :] - lg[:, None])
            al[0] = pi * emit0[0]
            for t in range(1, T):
                al[t] = (al[t - 1] @ P) * emit0[t]
                sm = al[t].sum()
                if sm > 0:
                    al[t] /= sm
            ll = float(np.log(max(al[T - 1].sum(), 1e-300)))
            be = np.ones((T, 2))
            for t in range(T - 2, -1, -1):
                be[t] = P @ (emit0[t + 1] * be[t + 1])
                mx = be[t].max()
                if mx > 0:
                    be[t] /= mx
            g = al * be
            g /= np.maximum(g.sum(axis=1, keepdims=True), 1e-300)
            xi = np.zeros((T - 1, 2, 2))
            for t in range(T - 1):
                num = np.outer(al[t], emit0[t + 1] * be[t + 1]) * P
                xi[t] = num / max(num.sum(), 1e-300)
            P = xi.sum(axis=0) + 1e-9
            P /= P.sum(axis=1, keepdims=True)
            pi = g[0]
            lam = np.maximum((g * y[:, None]).sum(axis=0) / np.maximum(g.sum(axis=0), 1e-9), 1e-3)
            if abs(ll - prev) < tol * (1 + abs(ll)):
                prev = ll
                break
            prev = ll
        if best is None or prev > best[0]:
            best = (prev, lam, P, pi)
    ll, lam, P, pi = best
    stat = np.linalg.solve((np.eye(2) - P.T + np.ones((2, 2))), np.array([1.0, 1.0]))
    stat = np.maximum(stat, 0.0)
    stat /= stat.sum()
    return {"ll": ll, "lam": lam, "P": P, "pi": pi, "stat": stat}


def fit_hier(dates, terr, yp, starts=(2.0, 5.0, 20.0), free=(0, 1, 2, 3)):
    """Иерархия Gamma-Poisson: mu_it = exp(lam + d1*1[t>=2024-08] + d2*1[t>=2026-05-30]) * theta_i."""
    da = np.array([date.fromisoformat(d) for d in dates])
    per_cell = np.where((da >= REGIMES[1][1])[:, None], 2,
                        np.where((da >= REGIMES[0][1])[:, None], 1, 0))
    per_cell = np.repeat(per_cell, len(terr), axis=1)
    n = np.stack([(per_cell == j).sum(axis=0) for j in range(3)], axis=1)
    y = yp.sum(axis=0)
    # theta_i ~ Gamma(a, rate=a); маргинальное NB
    def nll(x):
        lam, d1, d2, la = math.exp(x[0]), x[1], x[2], math.exp(x[3])
        a = la
        m = lam * (n[:, 0] + math.exp(d1) * n[:, 1] + math.exp(d1 + d2) * n[:, 2])
        ll = 0.0
        for i in range(len(terr)):
            r = a
            mu = m[i]
            ll += (math.lgamma(y[i] + r) - math.lgamma(r) - math.lgamma(y[i] + 1)
                   + r * math.log(r / (r + mu)) + y[i] * math.log(mu / (r + mu)))
        return -ll
    best = None
    for a0 in starts:
        x0 = np.array([math.log(max(y.sum() / max(n.sum(), 1), 1e-6)), 0.0, 0.0, math.log(a0)])
        x, f = _nelder(nll, x0)
        if best is None or f < best[1]:
            best = (x, f)
    x = best[0]
    return {"lam": math.exp(x[0]), "d1": x[1], "d2": x[2], "a": math.exp(x[3]), "nll": best[1]}


def _nelder(f, x0, step=0.4, tol=1e-7, maxiter=2000):
    n = len(x0)
    pts = [np.array(x0, dtype=float)]
    for i in range(n):
        p = np.array(x0, dtype=float)
        p[i] += step
        pts.append(p)
    vals = [f(p) for p in pts]
    for _ in range(maxiter):
        order = np.argsort(vals)
        pts = [pts[i] for i in order]
        vals = [vals[i] for i in order]
        if abs(vals[-1] - vals[0]) < tol * (1 + abs(vals[0])):
            break
        cen = np.mean(pts[:-1], axis=0)
        xr = cen + (cen - pts[-1])
        fr = f(xr)
        if fr < vals[0]:
            xe = cen + 2 * (xr - cen)
            fe = f(xe)
            pts[-1], vals[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < vals[-2]:
            pts[-1], vals[-1] = xr, fr
        else:
            xc = cen + 0.5 * (pts[-1] - cen)
            fc = f(xc)
            if fc < vals[-1]:
                pts[-1], vals[-1] = xc, fc
            else:
                for i in range(1, len(pts)):
                    pts[i] = pts[0] + 0.5 * (pts[i] - pts[0])
                    vals[i] = f(pts[i])
    i = int(np.argmin(vals))
    return pts[i], vals[i]




def load_events():
    sys.path.insert(0, str(STEND))
    import tdlib.events2 as e2
    msgs = e2.load_messages2(str(PROJ / "data" / "tg"))
    ev = e2.cluster2(msgs)
    base = e2.base_events2(ev)
    origin = e2.ORIGIN if hasattr(e2, "ORIGIN") else None
    from datetime import datetime
    origin = origin or datetime(2023, 1, 1)
    tt = np.sort(np.array([(e["t"] - origin).total_seconds() / 86400.0 for e in base]))
    return tt


def fit_hawkes_pw(tt, K=3, starts=None, maxiter=900):
    bounds = np.array([0.0] + [ (date(2024,8,1) - date(2023,1,1)).days,
                                (date(2026,5,30) - date(2023,1,1)).days ] + [tt[-1]])
    seg = np.searchsorted(bounds[1:-1], tt, side="right")

    def nll(th):
        mu = np.exp(th[:K])
        al, be = math.exp(th[K]), math.exp(th[K + 1])
        R = 0.0
        prev = tt[0]
        ll = 0.0
        for i in range(len(tt)):
            if i:
                R = math.exp(-be * (tt[i] - prev)) * (1.0 + R)
            lam = mu[seg[i]] + al * R
            ll += math.log(lam) - lam
            prev = tt[i]
        return -ll

    if starts is None:
        starts = [np.array([0.29, 2.04, 2.96, 1.32, 2.10]),
                  np.array([0.0, 1.0, 2.0, 0.0, 0.0]),
                  np.array([-1.0, 1.0, 2.0, 1.0, 1.0])]
    best = None
    for s0 in starts:
        x, f = _nelder(nll, s0, maxiter=maxiter)
        if best is None or f < best[1]:
            best = (x, f)
    x = best[0]
    mu = np.exp(x[:K])
    al, be = math.exp(x[K]), math.exp(x[K + 1])
    return {"mu": list(mu), "alpha": al, "beta": be, "branch": al / be, "nll": best[1]}


def fit_campaigns():
    with io.open(IDX / "fragments.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    cnt = {}
    for r in rows:
        y, w, _ = date.fromisoformat(r["start"]).isocalendar()
        cnt["%dW%03d" % (y, w)] = cnt.get("%dW%03d" % (y, w), 0) + 1
    weeks = sorted(cnt)
    y = np.array([cnt[w] for w in weeks], dtype=float)
    X = np.column_stack([np.ones(len(y)), np.array([1.0 if w >= "2024W031" else 0.0 for w in weeks]),
                         np.array([1.0 if w >= "2026W022" else 0.0 for w in weeks])])
    f = fit_nb(X, y)
    return {"n": len(y), "total": int(y.sum()), "alpha": f["alpha"]}


def main():
    weeks, y = load_weekly()
    fp = fit_poisson(*design(weeks)[:1], y) if False else None
    X, _ = design(weeks)
    fp = fit_poisson(X, y)
    fn = fit_nb(X, y)
    taus = list(range(8, len(y) - 9, 4))
    pw = fit_piecewise_trend(weeks[:-1], y[:-1], taus)  # W48 неполная — исключена
    print("недельный ряд: Пуассон phi=%.2f | NB alpha=%.3f" % (fp["phi"], fn["alpha"]))
    print("piecewise trend (без W48): tau=%s b1=%.2f b2=%.2f" %
          (weeks[int(pw["tau"])], pw["b1"], pw["b2"]))
    dates, terr, yp = load_panel()
    Xp = design_panel(dates, terr)
    yv = yp.reshape(-1)
    fpp = fit_poisson(Xp, yv)
    fnp = fit_nb(Xp, yv)
    print("панель день x территория: Пуассон phi=%.2f (ожидаем ~2.03) | NB alpha=%.3f (ожидаем ~0.65)"
          % (fpp["phi"], fnp["alpha"]))
    mk = fit_markov(y)
    print("Markov: lambda %.1f/%.1f | P(stay) %.3f/%.3f | ll %.1f"
          % (mk["lam"][0], mk["lam"][1], mk["P"][0, 0], mk["P"][1, 1], mk["ll"]))
    hh = fit_hier(dates, terr, yp)
    print("Иерархия: lambda=%.2f d1=%.2f d2=%.2f a=%.2f nll=%.1f"
          % (hh["lam"], hh["d1"], hh["d2"], hh["a"], hh["nll"]))
    tt = load_events()
    hw = fit_hawkes_pw(tt)
    print("Hawkes (кусочный фон): mu=%s alpha=%.2f beta=%.2f alpha/beta=%.3f nll=%.1f"
          % ([round(v, 2) for v in hw["mu"]], hw["alpha"], hw["beta"], hw["branch"], hw["nll"]))
    cp = fit_campaigns()
    print("Кампании: %d нед, %d кампаний, NB alpha=%.2f" % (cp["n"], cp["total"], cp["alpha"]))


if __name__ == "__main__":
    main()
# dmo.lab1 v1
# Оценка моделей ВНУТРИ ноутбука: данные, Пуассон, NB2, piecewise trend.
import csv
import io
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def find_project():
    starts = [Path.cwd().resolve()]
    try:
        starts.append(Path(__file__).resolve())
    except NameError:
        pass
    for s in starts:
        for p in s.parents:
            if p.name == "2026-11_ru-terrorism":
                return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
IDX = PROJECT / "work" / "index2"
REGIMES = [("2024-08", date(2024, 8, 1)), ("2026-05-30", date(2026, 5, 30))]


def load_weekly():
    with io.open(IDX / "sync_weekly.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    weeks = [r["week"] for r in rows]
    y = np.array([float(r["events"]) for r in rows])
    return weeks, y


def monday(w):
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def design(weeks):
    n = len(weeks)
    cols = [np.ones(n), np.arange(n, dtype=float)]
    for _, d in REGIMES:
        cols.append(np.array([1.0 if monday(w) >= d else 0.0 for w in weeks]))
    return np.column_stack(cols)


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
    return beta, mu, phi


def _nb_ll(y, mu, alpha):
    r = 1.0 / alpha
    s = 0.0
    for i, v in enumerate(y):
        s += (math.lgamma(v + r) - math.lgamma(r) - math.lgamma(v + 1)
              + r * math.log(r / (r + mu[i])) + v * math.log(mu[i] / (r + mu[i])))
    return s


def fit_nb(X, y, n_outer=2):
    beta, mu, _ = fit_poisson(X, y)
    alpha = 0.5
    for _ in range(n_outer):
        lo, hi = 1e-4, 5.0
        gr = (math.sqrt(5) - 1) / 2
        c, d = hi - gr * (hi - lo), lo + gr * (hi - lo)
        fc, fd = _nb_ll(y, mu, c), _nb_ll(y, mu, d)
        for _ in range(25):
            if fc > fd:
                hi, d, fd = d, c, fc
                c = hi - gr * (hi - lo)
                fc = _nb_ll(y, mu, c)
            else:
                lo, c, fc = c, d, fd
                d = lo + gr * (hi - lo)
                fd = _nb_ll(y, mu, d)
        alpha = (lo + hi) / 2
        for _ in range(30):
            W = mu / (1.0 + alpha * mu)
            H = (X.T * W) @ X
            g = X.T @ ((y - mu) / (1.0 + alpha * mu))
            step = np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
            beta = beta + step
            mu = np.exp(np.clip(X @ beta, -30, 30))
            if np.max(np.abs(step)) < 1e-8:
                break
    return beta, mu, alpha


def fit_piecewise_trend(weeks, y, taus):
    n = len(y)
    t = np.arange(n, dtype=float)
    best = None
    for tau in taus:
        X = np.column_stack([np.ones(n), t, np.maximum(0.0, t - tau)] +
                            [np.array([1.0 if monday(w) >= d else 0.0 for w in weeks]) for _, d in REGIMES])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ beta
        rss = float(resid @ resid)
        aic = n * math.log(rss / n) + 2 * (X.shape[1] + 1)
        if best is None or aic < best["aic"]:
            best = {"tau": int(tau), "b1": float(beta[1]), "b2": float(beta[2]), "aic": aic, "rss": rss}
    return best


def fit_markov(y, n_restart=5, seed=1, tol=1e-6, max_iter=250):
    T = len(y)
    best = None
    for s in range(n_restart):
        rng = np.random.default_rng(seed + s)
        lam = np.array([max(y.mean() * 0.3, 1e-3), max(y.mean() * 2.0, 1e-3)])
        P = np.array([[0.95, 0.05], [0.05, 0.95]])
        pi = np.array([0.5, 0.5])
        prev = -1e18
        for _ in range(max_iter):
            lg = np.array([math.lgamma(v + 1) for v in y])
            emit = np.exp(-lam[None, :] + y[:, None] * np.log(lam)[None, :] - lg[:, None])
            al = np.zeros((T, 2))
            al[0] = pi * emit[0]
            for t in range(1, T):
                al[t] = (al[t - 1] @ P) * emit[t]
                sm = al[t].sum()
                if sm > 0:
                    al[t] /= sm
            ll = float(np.log(max(al[T - 1].sum(), 1e-300)))
            be = np.ones((T, 2))
            for t in range(T - 2, -1, -1):
                be[t] = P @ (emit[t + 1] * be[t + 1])
                mx = be[t].max()
                if mx > 0:
                    be[t] /= mx
            g = al * be
            g /= np.maximum(g.sum(axis=1, keepdims=True), 1e-300)
            xi = np.zeros((T - 1, 2, 2))
            for t in range(T - 1):
                num = np.outer(al[t], emit[t + 1] * be[t + 1]) * P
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
            best = (prev, lam, P)
    ll, lam, P = best
    stat = np.linalg.solve((np.eye(2) - P.T + np.ones((2, 2))), np.array([1.0, 1.0]))
    stat = np.maximum(stat, 0.0)
    stat /= stat.sum()
    return lam, P, stat


def _nelder(f, x0, step=0.4, tol=1e-7, maxiter=1500):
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


def load_panel():
    with io.open(IDX / "base2_day.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    terr = sorted({r["territory"] for r in rows})
    dates = sorted({r["date"] for r in rows})
    tmap = {t: i for i, t in enumerate(terr)}
    dmap = {d: i for i, d in enumerate(dates)}
    yp = np.zeros((len(dates), len(terr)))
    for r in rows:
        yp[dmap[r["date"]], tmap[r["territory"]]] = float(r["events"])
    return dates, terr, yp


def fit_hier(dates, terr, yp):
    da = np.array([date.fromisoformat(d) for d in dates])
    per = np.where((da >= REGIMES[1][1])[:, None], 2, np.where((da >= REGIMES[0][1])[:, None], 1, 0))
    per = np.repeat(per, len(terr), axis=1)
    n = np.stack([(per == j).sum(axis=0) for j in range(3)], axis=1)
    y = yp.sum(axis=0)

    def nll(x):
        lam, d1, d2, a = math.exp(x[0]), x[1], x[2], math.exp(x[3])
        m = lam * (n[:, 0] + math.exp(d1) * n[:, 1] + math.exp(d1 + d2) * n[:, 2])
        s = 0.0
        for i in range(len(terr)):
            r = a
            mu = m[i]
            s += (math.lgamma(y[i] + r) - math.lgamma(r) - math.lgamma(y[i] + 1)
                  + r * math.log(r / (r + mu)) + y[i] * math.log(mu / (r + mu)))
        return -s

    best = None
    for a0 in (2.0, 5.0, 20.0):
        x0 = np.array([math.log(max(y.sum() / max(n.sum(), 1), 1e-6)), 0.0, 0.0, math.log(a0)])
        x, f = _nelder(nll, x0)
        if best is None or f < best[1]:
            best = (x, f)
    x = best[0]
    return {"lam": math.exp(x[0]), "d1": x[1], "d2": x[2], "a": math.exp(x[3])}


def fit_campaigns():
    with io.open(IDX / "fragments.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    cnt = {}
    for r in rows:
        y, w, _ = date.fromisoformat(r["start"]).isocalendar()
        k = "%dW%03d" % (y, w)
        cnt[k] = cnt.get(k, 0) + 1
    ks = sorted(cnt)
    yc = np.array([cnt[k] for k in ks], dtype=float)
    Xc = np.column_stack([np.ones(len(yc)),
                          np.array([1.0 if k >= "2024W031" else 0.0 for k in ks]),
                          np.array([1.0 if k >= "2026W022" else 0.0 for k in ks])])
    _, _, ac = fit_nb(Xc, yc)
    return len(ks), int(yc.sum()), ac



weeks, y = load_weekly()
dates, terr, yp = load_panel()
X = design(weeks)


def sim_poisson(mu, n, rng, phi=1.0):
    lam = float(mu.sum())
    if phi <= 1.0 + 1e-9:
        return rng.poisson(lam, n).astype(float)
    r = lam / (phi - 1.0)
    return rng.negative_binomial(r, 1.0 / phi, n).astype(float)


def sim_nb(mu, alpha, n, rng):
    lam = float(mu.sum())
    a = max(alpha, 1e-6)
    r = 1.0 / a
    return rng.negative_binomial(r, r / (r + lam), n).astype(float)


def pit_mid(smp, actual):
    return float((np.mean(smp < actual) + 0.5 * np.mean(smp == actual)))


def crps(smp, y):
    s = np.sort(np.asarray(smp, dtype=float))
    n = len(s)
    return float(np.mean(np.abs(s - y)) - np.sum((2 * np.arange(1, n + 1) - n - 1) * s) / (n * n))

# -*- coding: utf-8 -*-
"""T41. Дизайн-проба (НЕ оценка истории): устойчивость спецификаций индикатора.

Считает только нулевое и альтернативное распределения на симулированных исходах
(условно на фактическом y_{w-1}); реальные исходы не оцениваются. Нужна, чтобы
зафиксировать спецификацию до предрегистрации: 8 отдельных лагов против
агрегатов (средние по группам) при коллинеарности лагов с уровнем ряда.
"""
import math
import sys

import numpy as np

sys.path.insert(0, ".")
import t41_lib as L  # noqa: E402
import t41_prereg_power as PP  # noqa: E402

R = 150
SEED = 20261128


def xform(x, transform):
    if transform == "level":
        return np.log1p(x)
    d = np.full(len(x), np.nan)
    d[1:] = np.log1p(x[1:]) - np.log1p(x[:-1])
    return d


def design_cols(y, x, h, origin, lags, groups=None, transform="level"):
    """Предикторы на origin для target origin+h; groups=None -> отдельные лаги."""
    if groups is None:
        groups = [[L_] for L_ in lags]
    xv = xform(x, transform)
    vals = [math.log1p(y[origin])]
    for g in groups:
        vals.append(float(np.mean([xv[origin - L_] for L_ in g])))
    return np.array(vals)


def fit_spec(y, x, h, upto, lags, groups=None, ridge_lags=1e-3, transform="level"):
    n = len(y)
    rows = []
    for s in range(max(lags) if groups is None else max(max(g) for g in groups), n - h):
        if s + h > upto:
            break
        xv = xform(x, transform)
        ok = all(np.isfinite(xv[s - L_]) for L_ in lags)
        if ok:
            rows.append(s)
    idx = np.array(rows)
    Y = y[idx + h]
    X = np.array([design_cols(y, x, h, s, lags, groups, transform) for s in idx])
    mu = X.mean(axis=0)
    sd = X.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Xs = np.column_stack([np.ones(len(idx)), (X - mu) / sd])
    beta, alpha = L.fit_nb(Xs, Y, ridge=1e-3, ridge_lags=ridge_lags if groups is None else 1e-3)
    return {"beta": beta, "alpha": alpha, "mu": mu, "sd": sd}


def mu_at(model, y, x, origin, h, lags, groups=None, transform="level"):
    v = design_cols(y, x, h, origin, lags, groups, transform)
    z = (v - model["mu"]) / model["sd"]
    eta = model["beta"][0] + z @ model["beta"][1:]
    return math.exp(min(max(eta, -20), 20))


def main():
    labels, y, meta = L.load_sync()
    T = len(y) - 1
    acled = L.indicator_series(labels, L.indicator_map(L.ACLED, "week", "events"))
    o_max = T - 4
    origins = list(range(o_max - 25, o_max + 1))
    lags = tuple(range(1, 9))
    specs = {
        "M8": {"groups": None, "ridge_lags": 1e-3},
        "M8_ridge100": {"groups": None, "ridge_lags": 100.0},
        "M8_ridge1000": {"groups": None, "ridge_lags": 1000.0},
        "Mavg8": {"groups": [[1, 2, 3, 4, 5, 6, 7, 8]], "ridge_lags": 1e-3},
        "M2x4": {"groups": [[1, 2, 3, 4], [5, 6, 7, 8]], "ridge_lags": 1e-3},
        "M3x": {"groups": [[1, 2], [3, 4, 5], [6, 7, 8]], "ridge_lags": 1e-3},
        "Mlag4": {"groups": [[4]], "ridge_lags": 1e-3},
        "D8": {"groups": None, "ridge_lags": 1e-3, "transform": "diff"},
        "Davg8": {"groups": [[1, 2, 3, 4, 5, 6, 7, 8]], "ridge_lags": 1e-3, "transform": "diff"},
        "Dlag4": {"groups": [[4]], "ridge_lags": 1e-3, "transform": "diff"},
    }
    m1 = L.fit_model(y, acled, 1, (), T)
    b1 = float(m1["beta"][1] / m1["sd"][0])
    b0 = float(m1["beta"][0] - b1 * m1["mu"][0])
    prev = np.arange(origins[0], T + 1)
    mu_path = np.exp(np.clip(b0 + b1 * np.log1p(y[prev - 1]), -20, 20))
    z_all = np.log1p(acled)
    z_mu, z_sd = float(np.nanmean(z_all)), float(np.nanstd(z_all))
    z8 = (z_all[prev - 8] - z_mu) / z_sd   # эффект через лаг 8 к цели (лаг 4 к origin при h=4)
    da = np.full(len(acled), np.nan)
    da[1:] = np.log1p(acled[1:]) - np.log1p(acled[:-1])
    d_mu, d_sd = float(np.nanmean(da)), float(np.nanstd(da))
    zd8 = (da[prev - 8] - d_mu) / d_sd
    assert np.all(np.isfinite(z8))
    rng = np.random.default_rng(SEED)
    apath = float(sys.argv[1]) if len(sys.argv) > 1 else float(m1["alpha"])
    r = 1.0 / apath
    Ynull = rng.negative_binomial(r, r / (r + mu_path), size=(R, len(mu_path)))
    Yalt = rng.negative_binomial(r, r / (r + mu_path * np.exp(0.10 * z8)), size=(R, len(mu_path)))
    Yalt_d = rng.negative_binomial(r, r / (r + mu_path * np.exp(0.10 * zd8)), size=(R, len(mu_path)))
    base_fits = [L.fit_model(y, acled, 4, (), o) for o in origins]
    base_mu = np.array([mu_at(b, y, acled, o, 4, ()) for b, o in zip(base_fits, origins)])
    base_a = np.array([b["alpha"] for b in base_fits])
    print("base mu %.1f..%.1f" % (base_mu.min(), base_mu.max()))
    idx_t = np.array(origins) - origins[0] + 4
    for name, sp in specs.items():
        tr = sp.get("transform", "level")
        fits = [fit_spec(y, acled, 4, o, lags, sp["groups"], sp["ridge_lags"], tr) for o in origins]
        mus = np.array([mu_at(f, y, acled, o, 4, lags, sp["groups"], tr) for f, o in zip(fits, origins)])
        alphas = np.array([f["alpha"] for f in fits])
        ratios = mus / base_mu
        Yn = Ynull[:, idx_t]
        Ya = (Yalt if tr == "level" else Yalt_d)[:, idx_t]
        bn = np.column_stack([PP.score_matrix([base_mu[j]], base_a[j], Yn[:, j:j + 1], "logscore")[:, 0] for j in range(26)])
        inn = np.column_stack([PP.score_matrix([mus[j]], alphas[j], Yn[:, j:j + 1], "logscore")[:, 0] for j in range(26)])
        reln = (inn.mean(1) - bn.mean(1)) / np.abs(bn.mean(1)) * 100
        ba = np.column_stack([PP.score_matrix([base_mu[j]], base_a[j], Ya[:, j:j + 1], "logscore")[:, 0] for j in range(26)])
        ina = np.column_stack([PP.score_matrix([mus[j]], alphas[j], Ya[:, j:j + 1], "logscore")[:, 0] for j in range(26)])
        rela = (ina.mean(1) - ba.mean(1)) / np.abs(ba.mean(1)) * 100
        X = max(0.1, math.ceil(np.percentile(reln, 95) * 10) / 10)
        p = (1 + np.sum(reln[None, :] >= rela[:, None], axis=1)) / (R + 1)
        power = float(np.mean((rela >= X) & (p <= 0.05)))
        print("%-12s ratio %.2f..%.2f alpha %.3f..%.3f | null %+.1f%% sd %.1f q95 %+.1f%% | alt %+.1f%% power %.2f (X %.1f)"
              % (name, ratios.min(), ratios.max(), alphas.min(), alphas.max(),
                 reln.mean(), reln.std(ddof=1), np.percentile(reln, 95), rela.mean(), power, X))


if __name__ == "__main__":
    main()

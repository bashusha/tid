# -*- coding: utf-8 -*-
"""Кондициональная мощность (НЕ оценка истории): тренд уровня — фактический,
эффект индикатора задаётся, история пересимулируется и модели переобучаются.
Используется только для выбора спецификации до предрегистрации."""
import math
import sys

import numpy as np

sys.path.insert(0, ".")
import t41_lib as L  # noqa: E402
import t41_prereg_power as PP  # noqa: E402

R = 60
SEED = 20261128
H = 4
LAGS = tuple(range(1, 9))

SPECS = {
    "Davg8": {"groups": [[1, 2, 3, 4, 5, 6, 7, 8]], "transform": "diff"},
    "D8_growth": {"groups": None, "transform": "diff"},
}


def xform(x, transform):
    if transform == "level":
        return np.log1p(x)
    d = np.full(len(x), np.nan)
    d[1:] = np.log1p(x[1:]) - np.log1p(x[:-1])
    return d


def fit_eval(ytr, x, upto, groups, transform, ridge_lags=1e-3):
    xv = xform(x, transform)
    Lmax = 8
    idx = [s for s in range(Lmax, len(ytr) - H) if s + H <= upto and np.isfinite(xv[s - 1]) and np.isfinite(xv[s - Lmax])]
    Y = ytr[np.array(idx) + H]
    X = np.array([[math.log1p(ytr[s])] + [float(np.mean([xv[s - L_] for L_ in g])) for g in groups] for s in idx])
    mu = X.mean(0); sd = X.std(0); sd[sd < 1e-12] = 1.0
    beta, alpha = L.fit_nb(np.column_stack([np.ones(len(idx)), (X - mu) / sd]), Y, ridge_lags=ridge_lags)
    return {"beta": beta, "alpha": alpha, "mu": mu, "sd": sd}


def mu_eval(model, ytr, x, origin, groups, transform):
    xv = xform(x, transform)
    v = np.array([math.log1p(ytr[origin])] + [float(np.mean([xv[origin - L_] for L_ in g])) for g in groups])
    z = (v - model["mu"]) / model["sd"]
    return math.exp(min(max(model["beta"][0] + z @ model["beta"][1:], -20), 20))


def main():
    labels, y, meta = L.load_sync()
    T = len(y) - 1
    ac = L.indicator_series(labels, L.indicator_map(L.ACLED, "week", "events"))
    f = np.empty(len(y))
    f[0] = math.log1p(y[0])
    for i in range(1, len(y)):
        f[i] = 0.8 * f[i - 1] + 0.2 * math.log1p(y[i])
    da = xform(ac, "diff")
    z = (da - np.nanmean(da)) / np.nanstd(da)
    origins = list(range(T - 4 - 25, T - 4 + 1))
    rng = np.random.default_rng(SEED)
    alpha_dgp = 0.08
    r = 1.0 / alpha_dgp
    for name, sp in SPECS.items():
        groups = sp["groups"] or [[L_] for L_ in LAGS]
        for delta in (0.0, 0.20):
            dl = []
            for rep in range(R):
                mu = np.exp(f + delta * np.nan_to_num(z, nan=0.0))
                mu = np.clip(mu, 1, 5000)
                ystar = rng.negative_binomial(r, r / (r + mu))
                bs, ins = [], []
                for o in origins:
                    mb = fit_eval(ystar, ac, o, [], "level")
                    mi = fit_eval(ystar, ac, o, groups, sp["transform"])
                    bs.append(mu_eval(mb, ystar, ac, o, [], "level"))
                    ins.append(mu_eval(mi, ystar, ac, o, groups, sp["transform"]))
                yt = ystar[np.array(origins) + H]
                b = np.array([PP.score_matrix([bs[j]], mb["alpha"], np.array([[yt[j]]]), "crps")[0, 0] for j in range(26)])
                ii = np.array([PP.score_matrix([ins[j]], mi["alpha"], np.array([[yt[j]]]), "crps")[0, 0] for j in range(26)])
                dl.append((b.mean() - ii.mean()) / abs(b.mean()) * 100)
            dl = np.array(dl)
            print("%-12s delta=%.2f mean %+.2f%% sd %.2f q05 %+.2f q95 %+.2f"
                  % (name, delta, dl.mean(), dl.std(ddof=1), np.percentile(dl, 5), np.percentile(dl, 95)))


if __name__ == "__main__":
    main()

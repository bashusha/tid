#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T39 — rolling-origin валидация + leave-region-out + SBC.

Запуск (из корня стенда, по фазам):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T39_rolling_validation/run_t39.py --phase rolling
    ... --phase lor
    ... --phase sbc
    ... --phase report
    ... --phase check

Входы read-only (пины sha256 сверяются, иначе СТОП):
    work/index2/sync_weekly.csv   2b197cba…
    work/index2/base2_day.csv     107b01b5…

Модели не переписываются: T31a (Пуассон+режимные), T31d (NB2), T31b (Markov-
switching), T31f (линейный тренд), T31e (иерархия Γ-Пуассон) импортируются как
модули из принятых build-скриптов (образец — tools/compare_models.py).

Целевой ряд rolling-origin — недельный суммарный ряд (sync_weekly.csv,
204 недели, 17 359 событий). Для Пуассона/NB спецификация T31a/T31d применена
к недельным счётчикам (режимные дамми; FE территорий на недельном агрегате не
определены — зафиксировано в REPORT). Hawkes НЕ включён: точечный процесс на
событиях, а не модель счётчиков недель (решение 88 — отдельный контур).

Пишет только в каталог задания: rolling_origin.csv, lor_summary.csv,
lor_region.csv, sbc.json, REPORT.md, progress.log.
Входы не меняются; ничего не удаляется.
"""
import argparse
import csv
import hashlib
import importlib.util
import io
import json
import math
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[4]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
TASKS = PROJ / "tasks"
HERE = Path(__file__).resolve().parent
OUT = HERE
LOG = OUT / "progress.log"

SYNC = PROJ / "work" / "index2" / "sync_weekly.csv"
DAY = PROJ / "work" / "index2" / "base2_day.csv"
HIER_FIT = PROJ / "work" / "models" / "hier" / "fit.json"

PIN_SYNC = "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f"
PIN_DAY = "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88"

HORIZONS = (1, 4, 13, 52)
MODELS = ("poisson", "nb", "markov", "trend_linear")
N_SIM = 2000
SEED = 20261128
RUN_DATE = date(2026, 11, 28).isoformat()

sys.path.insert(0, str(STEND))
from wxlib.seasonal import crps_ensemble  # noqa: E402


# ------------------------------------------------------------------ служебное
def log(msg):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    with io.open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        print(line.encode("ascii", "replace").decode("ascii"), flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_pins():
    h1, h2 = sha256(SYNC), sha256(DAY)
    log("input sync_weekly sha256=%s md5=%s" % (h1, md5(SYNC)))
    log("input base2_day  sha256=%s md5=%s" % (h2, md5(DAY)))
    if h1 != PIN_SYNC:
        raise SystemExit("STOP: sync_weekly.csv changed vs pin")
    if h2 != PIN_DAY:
        raise SystemExit("STOP: base2_day.csv changed vs pin")
    log("pins OK")
    return h1, h2


def load_module(name, rel):
    path = TASKS / rel
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def modules():
    return (
        load_module("t39_poisson", "T31a_model_poisson/build_poisson.py"),
        load_module("t39_nb", "T31d_model_nb/build_nb.py"),
        load_module("t39_markov", "T31b_model_markov/build_markov.py"),
        load_module("t39_trends", "T31f_model_trends/build_trends.py"),
        load_module("t39_hier", "T31e_model_hier/build_hier.py"),
    )


# ------------------------------------------------------------------- метрики
def mid_pit(sims, actual):
    """Mid-PIT для дискретного/симулированного предиктива."""
    s = np.asarray(sims, dtype=float)
    less = float(np.count_nonzero(s < actual))
    eq = float(np.count_nonzero(s == actual))
    return (less + 0.5 * eq) / len(s)


def metrics(sims, actual):
    sims = np.asarray(sims, dtype=float)
    q05, q95 = np.quantile(sims, [0.05, 0.95])
    pred = float(np.mean(sims))
    crps = float(crps_ensemble(sims, actual))
    pit = mid_pit(sims, actual)
    cov = bool(q05 <= actual <= q95)
    bias = (pred - actual) / actual if actual > 0 else pred - actual
    return {"crps": crps, "pit": pit, "cov90": int(cov), "bias": float(bias),
            "pred_mean": pred, "q05": float(q05), "q95": float(q95)}


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1.0 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, c - h), min(1.0, c + h))


def ks_uniform(u):
    """KS-тест равномерности (асимптотика Колмогорова), без scipy."""
    u = np.sort(np.asarray(u, dtype=float))
    n = len(u)
    i = np.arange(1, n + 1, dtype=float)
    d_plus = float(np.max(i / n - u))
    d_minus = float(np.max(u - (i - 1) / n))
    D = max(d_plus, d_minus)
    lam = (math.sqrt(n) + 0.12 + 0.11 / math.sqrt(n)) * D
    s = 0.0
    for j in range(1, 201):
        s += ((-1.0) ** (j - 1)) * math.exp(-2.0 * j * j * lam * lam)
    p = min(1.0, max(0.0, 2.0 * s))
    return D, p


def hist10(vals):
    vals = np.asarray(vals, dtype=float)
    cnt, _ = np.histogram(vals, bins=np.linspace(0.0, 1.0, 11))
    return [int(c) for c in cnt]


# ======================================================= 1. ROLLING-ORIGIN
def weekly_regime_X(d):
    """Дизайн недельной модели: const + режимные дамми (правило T31f)."""
    return np.column_stack([
        np.ones(len(d)),
        d["D_2024-08"].to_numpy(float),
        d["D_2026-05-30"].to_numpy(float),
    ])


def phase_rolling(mp, mn, mm, mt, _mh):
    d = mt.load_weekly(SYNC)
    events = d["events"].to_numpy(float)
    mons = list(d["monday"])
    n = len(d)
    origin_idx = [i for i in range(n) if date(2024, 1, 1) <= mons[i] <= date(2026, 9, 1)][::4]
    log("rolling: %d weeks, %d origins (%s..%s), horizons %s"
        % (n, len(origin_idx), mons[origin_idx[0]], mons[origin_idx[-1]], list(HORIZONS)))

    Xreg = weekly_regime_X(d)
    Xtr_full, names_tr = mt.design("linear", d)
    path = OUT / "rolling_origin.csv"
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write("origin;horizon;model;crps;pit;cov90;bias;n_train;actual;pred_mean;q05;q95\n")
        f.flush()

        for k, oi in enumerate(origin_idx):
            ytr = events[:oi]
            keep = [0] + [j for j in range(1, Xreg.shape[1]) if np.ptp(Xreg[:oi, j]) > 0]
            Xt = Xreg[:, keep]

            fitp = mp.fit_poisson(Xt[:oi], ytr)
            fitn = mn.fit_nb(Xt[:oi], ytr)
            bm = mm.fit_best(ytr, mm.N_RESTART_BT, mm.SEED + oi)

            keep_tr = [0] + [j for j in range(1, Xtr_full.shape[1])
                             if np.ptp(Xtr_full[:oi, j]) > 0]
            Xtt = Xtr_full[:, keep_tr]
            beta_tr, *_ = np.linalg.lstsq(Xtt[:oi], ytr, rcond=None)
            mu_tr = Xtt[:oi] @ beta_tr
            rss = float(((ytr - mu_tr) ** 2).sum())
            ptr = Xtt.shape[1]
            s2 = rss / (oi - ptr)
            cov_tr = s2 * np.linalg.pinv(Xtt[:oi].T @ Xtt[:oi]) + 1e-12 * np.eye(ptr)
            try:
                L_tr = np.linalg.cholesky(cov_tr)
            except np.linalg.LinAlgError:
                L_tr = np.linalg.cholesky(cov_tr + 1e-9 * np.eye(ptr))
            log("rolling origin %d/%d: %s (train %d weeks, Poisson phi=%.2f, NB alpha=%.3f, "
                "trend sigma2=%.1f)"
                % (k + 1, len(origin_idx), mons[oi], oi, float(fitp["phi"]),
                   float(fitn["alpha"]), s2))

            for h in HORIZONS:
                if oi + h > n:
                    continue
                actual = float(events[oi:oi + h].sum())
                Xte = Xt[oi:oi + h]
                Xte_tr = Xtt[oi:oi + h]

                # -- poisson + regimes (T31a spec on weekly totals): quasi-Poisson phi
                rng = np.random.default_rng(SEED + oi * 100 + h)
                lam = float(np.exp(np.clip(Xte @ fitp["beta"], -30, 30)).sum())
                phi = max(float(fitp["phi"]), 1.0)
                if phi <= 1.0 + 1e-9:
                    sims = rng.poisson(lam, N_SIM).astype(float)
                else:
                    sims = rng.negative_binomial(lam / (phi - 1.0), 1.0 / phi, N_SIM).astype(float)
                m = metrics(sims, actual)
                f.write("%s;%d;poisson;%.4f;%.5f;%d;%.5f;%d;%.1f;%.2f;%.1f;%.1f\n"
                        % (mons[oi].isoformat(), h, m["crps"], m["pit"], m["cov90"],
                           m["bias"], oi, actual, m["pred_mean"], m["q05"], m["q95"]))
                f.flush()

                # -- NB2 (T31d): quasi-NB effective alpha on the horizon sum
                rng = np.random.default_rng(SEED + oi * 100 + h + 11)
                mu = np.exp(np.clip(Xte @ fitn["beta"], -30, 30))
                lam2 = float(mu.sum())
                a = float(fitn["alpha"])
                a_eff = a * float((mu ** 2).sum()) / (lam2 * lam2) if lam2 > 0 else a
                if a_eff <= 1e-9:
                    sims = rng.poisson(lam2, N_SIM).astype(float)
                else:
                    r = 1.0 / a_eff
                    sims = rng.negative_binomial(r, r / (r + lam2), N_SIM).astype(float)
                m = metrics(sims, actual)
                f.write("%s;%d;nb;%.4f;%.5f;%d;%.5f;%d;%.1f;%.2f;%.1f;%.1f\n"
                        % (mons[oi].isoformat(), h, m["crps"], m["pit"], m["cov90"],
                           m["bias"], oi, actual, m["pred_mean"], m["q05"], m["q95"]))
                f.flush()

                # -- Markov-switching 2 states (T31b), h weeks ahead
                rng = np.random.default_rng(SEED + oi * 100 + h + 23)
                sims = mm.forecast_year(ytr, bm["P"], bm["lam"], bm["pi"],
                                        h, N_SIM, rng)
                m = metrics(sims, actual)
                f.write("%s;%d;markov;%.4f;%.5f;%d;%.5f;%d;%.1f;%.2f;%.1f;%.1f\n"
                        % (mons[oi].isoformat(), h, m["crps"], m["pit"], m["cov90"],
                           m["bias"], oi, actual, m["pred_mean"], m["q05"], m["q95"]))
                f.flush()

                # -- linear trend (T31f): Gaussian on weekly level, beta + residual
                rng = np.random.default_rng(SEED + oi * 100 + h + 37)
                z = rng.standard_normal((N_SIM, ptr))
                beta_s = beta_tr[None, :] + z @ L_tr.T
                eta = beta_s @ Xte_tr.T
                ys = np.maximum(eta + rng.standard_normal((N_SIM, h)) * math.sqrt(s2), 0.0)
                sims = ys.sum(axis=1)
                m = metrics(sims, actual)
                f.write("%s;%d;trend_linear;%.4f;%.5f;%d;%.5f;%d;%.1f;%.2f;%.1f;%.1f\n"
                        % (mons[oi].isoformat(), h, m["crps"], m["pit"], m["cov90"],
                           m["bias"], oi, actual, m["pred_mean"], m["q05"], m["q95"]))
                f.flush()

    summarize_rolling()
    log("rolling: done -> %s" % path)


def read_csv(path):
    with io.open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f, delimiter=";"))


def summarize_rolling():
    rows = read_csv(OUT / "rolling_origin.csv")
    path = OUT / "lor_summary.csv"
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write("horizon;model;n;pit_hist_0_0.1;pit_hist_0.1_0.2;pit_hist_0.2_0.3;"
                "pit_hist_0.3_0.4;pit_hist_0.4_0.5;pit_hist_0.5_0.6;pit_hist_0.6_0.7;"
                "pit_hist_0.7_0.8;pit_hist_0.8_0.9;pit_hist_0.9_1;cov90;cov90_lo;"
                "cov90_hi;crps_mean;pit_mean;bias_mean;pred_actual_ratio\n")
        for h in HORIZONS:
            for mdl in MODELS:
                sub = [r for r in rows if int(r["horizon"]) == h and r["model"] == mdl]
                if not sub:
                    continue
                pits = [float(r["pit"]) for r in sub]
                cov = sum(int(r["cov90"]) for r in sub)
                lo, hi = wilson(cov, len(sub))
                crps = float(np.mean([float(r["crps"]) for r in sub]))
                bias = float(np.mean([float(r["bias"]) for r in sub]))
                ratio = float(np.mean([float(r["pred_mean"]) / float(r["actual"])
                                       for r in sub]))
                f.write("%d;%s;%d;%s;%d;%.4f;%.4f;%.3f;%.4f;%.4f;%.4f\n"
                        % (h, mdl, len(sub), ";".join(str(v) for v in hist10(pits)),
                           cov, lo, hi, crps, float(np.mean(pits)), bias, ratio))
    log("rolling: summary -> %s" % path)


# ======================================================= 2. LEAVE-REGION-OUT
def period_counts(mh, sub):
    d = sub["date"].values
    per = np.where(d >= mh.D2, 2, np.where(d >= mh.D1, 1, 0))
    return float((per == 0).sum()), float((per == 1).sum()), float((per == 2).sum())


def fit_excl(mh, panel, excl):
    t, nn, yy = mh.sufficient(panel)
    keep = np.array([(x != excl) and (nn[i].sum() > 0) for i, x in enumerate(t)])
    t2 = [x for x, k in zip(t, keep) if k]
    nn2, yy2 = nn[keep], yy[keep]
    free = [0, 3]
    if nn2[:, 1].sum() > 0:
        free.append(1)
    if nn2[:, 2].sum() > 0:
        free.append(2)
    lam0 = max(yy2.sum() / max(nn2.sum(), 1.0), 1e-6)
    starts = [np.array([math.log(lam0), 0.0, 0.0, math.log(a0)]) for a0 in (2.0, 5.0, 20.0)]
    x, nll = mh.fit_hier(nn2, yy2, starts, free)
    return x, nll


def nb2_pmf0(mu, alpha):
    r = 1.0 / alpha
    p = r / (r + mu)
    return math.exp(r * math.log(p))


def nb2_quantile(mu, alpha, q):
    if alpha <= 1e-10:
        pmf = math.exp(-mu)
        cdf, k = pmf, 0
        while cdf < q and k < 1000000:
            k += 1
            pmf *= mu / k
            cdf += pmf
        return k
    r = 1.0 / alpha
    p = r / (r + mu)
    pmf = math.exp(r * math.log(p))
    cdf, k = pmf, 0
    while cdf < q and k < 1000000:
        k += 1
        pmf *= (k - 1.0 + r) / k * (1.0 - p)
        cdf += pmf
    return k


def phase_lor(_mp, mn, _mm, _mt, mh):
    df = mh.load_record()
    grid = mh.load_grid(df)
    terr = sorted(df["territory"].unique())
    with io.open(HIER_FIT, encoding="utf-8") as f:
        hfit = json.load(f)
    wmap = {r["territory"]: float(r["shrink_w"]) for r in hfit["params"]["region_effects"]}
    top5 = [r["territory"] for r in hfit["params"]["region_effects"][:5]]
    small = [t for t in terr if wmap.get(t, 1.0) < 0.5]
    log("LOR: %d territories, top5=%d, small w<0.5=%d; variants record/grid"
        % (len(terr), len(top5), len(small)))

    rows = []
    for variant, panel in (("record", df), ("grid", grid)):
        for year in (2024, 2025):
            train = panel[panel["year"] < year]
            log("LOR %s %d: train rows=%d" % (variant, year, len(train)))
            for t in terr:
                x, nll = fit_excl(mh, train, t)
                lam, e1, e2, a = math.exp(x[0]), math.exp(x[1]), math.exp(x[2]), math.exp(x[3])
                sub = panel[(panel["territory"] == t) & (panel["year"] == year)]
                n0, n1, n2 = period_counts(mh, sub)
                m = lam * (n0 + e1 * n1 + e1 * e2 * n2)
                actual = float(df[(df["territory"] == t) & (df["year"] == year)]["events"].sum())
                alpha = 1.0 / a
                if m <= 1e-9:
                    # вырожденный предиктив: точка в нуле (нет экспозиции в году)
                    q05 = q95 = 0.0
                    pit = 0.5 if actual == 0 else 0.0
                else:
                    q05 = nb2_quantile(m, alpha, 0.05)
                    q95 = nb2_quantile(m, alpha, 0.95)
                    c_lo = mn.nb_cdf(actual - 1.0, m, alpha)
                    c_hi = mn.nb_cdf(actual, m, alpha)
                    pit = c_lo + 0.5 * (c_hi - c_lo)
                rel = (m - actual) / actual if actual > 0 else float("nan")
                grp = "top5" if t in top5 else ("small_w" if wmap.get(t, 1.0) < 0.5 else "other")
                rows.append({"variant": variant, "year": year, "territory": t,
                             "exposure_days": n0 + n1 + n2, "m_pred": m, "actual": actual,
                             "pred_mean_events": m, "pit": pit, "cov90": int(q05 <= actual <= q95),
                             "q05": q05, "q95": q95, "rel_err": rel,
                             "w_full": wmap.get(t, float("nan")), "group": grp,
                             "lambda_train": lam, "a_train": a})

    path = OUT / "lor_region.csv"
    with io.open(path, "w", encoding="utf-8", newline="") as f:
        f.write("variant;year;territory;exposure_days;m_pred;actual;pred_mean_events;"
                "pit;cov90;q05;q95;rel_err;w_full;group;lambda_train;a_train\n")
        for r in rows:
            f.write("%s;%d;%s;%.1f;%.4f;%.0f;%.4f;%.5f;%d;%.1f;%.1f;%.5f;%.4f;%s;%.5f;%.4f\n"
                    % (r["variant"], r["year"], r["territory"], r["exposure_days"],
                       r["m_pred"], r["actual"], r["pred_mean_events"], r["pit"],
                       r["cov90"], r["q05"], r["q95"], r["rel_err"], r["w_full"],
                       r["group"], r["lambda_train"], r["a_train"]))
    log("LOR: done -> %s (%d rows)" % (path, len(rows)))


# ================================================================= 3. SBC
def nb2_pit(k, mu, alpha, nbmod):
    if k < 0:
        return 0.0
    c_lo = nbmod.nb_cdf(k - 1.0, mu, alpha)
    c_hi = nbmod.nb_cdf(float(k), mu, alpha)
    return c_lo + 0.5 * (c_hi - c_lo)


def phi_std(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def phase_sbc(_mp, mn, _mm, mt, _mh):
    d = mt.load_weekly(SYNC)
    X = weekly_regime_X(d)
    n = len(d)
    b_true = np.array([math.log(8.0), math.log(5.0), math.log(2.0)])  # 8 -> 40 -> 80
    mu = np.exp(X @ b_true)
    log("SBC: n=%d weeks, true beta=%s, true alpha=0.5; 100 NB2 + 100 Poisson"
        % (n, ["%.4f" % v for v in b_true]))

    def one(rep, family):
        rng = np.random.default_rng(SEED + 9000 + rep)
        if family == "nb2":
            alpha = 0.5
            r = 1.0 / alpha
            y = rng.negative_binomial(r, r / (r + mu)).astype(float)
        else:
            y = rng.poisson(mu).astype(float)
        fit = mn.fit_nb(X[:n - 1], y[:n - 1])
        beta_hat = np.asarray(fit["beta"], float)
        se = np.sqrt(np.maximum(np.diag(fit["cov"]), 0.0))
        mu_last = float(math.exp(np.clip(X[n - 1] @ beta_hat, -30, 30)))
        pit = nb2_pit(int(y[n - 1]), mu_last, float(fit["alpha"]), mn)
        return {"alpha_hat": float(fit["alpha"]), "se_alpha": float(fit["se_alpha"]),
                "beta_hat": [float(v) for v in beta_hat], "se_beta": [float(v) for v in se],
                "pit": float(pit)}

    out = {}
    for family in ("nb2", "poisson"):
        res = [one(rep, family) for rep in range(100)]
        alphas = np.array([r["alpha_hat"] for r in res])
        pits = np.array([r["pit"] for r in res])
        true_a = 0.5 if family == "nb2" else 0.0
        se = np.array([r["se_alpha"] for r in res])
        ok = np.isfinite(se) & (se > 0)
        ranks = np.array([phi_std((true_a - res[i]["alpha_hat"]) / se[i])
                          for i in range(len(res)) if ok[i]])
        cov = None
        if family == "nb2":
            cov = float(np.mean(np.abs(alphas[ok] - true_a) <= 1.96 * se[ok]))
        beta_stats = []
        for j in range(3):
            bh = np.array([r["beta_hat"][j] for r in res])
            sb = np.array([r["se_beta"][j] for r in res])
            okb = np.isfinite(sb) & (sb > 0)
            ranks_b = np.array([phi_std((b_true[j] - res[i]["beta_hat"][j]) / sb[i])
                                for i in range(len(res)) if okb[i]])
            D, p = ks_uniform(ranks_b)
            beta_stats.append({"index": j, "true": float(b_true[j]),
                               "mean": float(bh.mean()), "sd": float(bh.std(ddof=1)),
                               "bias": float(bh.mean() - b_true[j]),
                               "rmse": float(np.sqrt(np.mean((bh - b_true[j]) ** 2))),
                               "sbc_rank_ks_D": D, "sbc_rank_ks_p": p,
                               "sbc_rank_hist": hist10(ranks_b)})
        D, p = ks_uniform(pits)
        Da, pa = ks_uniform(ranks) if len(ranks) > 10 else (float("nan"), float("nan"))
        out[family] = {
            "n_rep": len(res),
            "true_alpha": true_a,
            "alpha_hat": {"mean": float(alphas.mean()), "sd": float(alphas.std(ddof=1)),
                          "median": float(np.median(alphas)),
                          "q05": float(np.quantile(alphas, 0.05)),
                          "q95": float(np.quantile(alphas, 0.95)),
                          "bias": float(alphas.mean() - true_a),
                          "rmse": float(np.sqrt(np.mean((alphas - true_a) ** 2))),
                          "share_lt_0.01": float(np.mean(alphas < 0.01)),
                          "n_se_valid": int(ok.sum())},
            "ci95_coverage_alpha": cov,
            "beta_hat": beta_stats,
            "sbc_rank_alpha": {"ks_D": Da, "ks_p": pa, "hist": hist10(ranks)},
            "predictive_pit": {"mean": float(pits.mean()), "sd": float(pits.std(ddof=1)),
                               "ks_D": D, "ks_p": p, "hist": hist10(pits),
                               "share_lt_0.05": float(np.mean(pits < 0.05)),
                               "share_gt_0.95": float(np.mean(pits > 0.95))},
        }
        log("SBC %s: alpha mean=%.5f sd=%.5f; PIT KS D=%.4f p=%.3f; alpha-rank KS p=%.3f"
            % (family, alphas.mean(), alphas.std(ddof=1), D, p, pa))

    sbc = {"date": RUN_DATE, "input_sha_sync": sha256(SYNC),
           "design": "weekly totals, const + regime dummies (2024-08, 2026-05-30)",
           "true_beta": [float(v) for v in b_true],
           "alpha_true_nb2": 0.5, "n_weeks": n,
           "fit": "T31d fit_nb on weeks 1..n-1; predictive PIT of week n",
           "nb2": out["nb2"], "poisson": out["poisson"],
           "note": "SBC — тест кода оценщика и предиктива, а не теста мира: "
                   "синтетика без тренда сверх режимов и без региональной структуры; "
                   "SBC-ранг alpha — через асимптотическую нормаль (alpha_hat, se_alpha), "
                   "не через байесовский posterior"}
    with io.open(OUT / "sbc.json", "w", encoding="utf-8") as f:
        json.dump(sbc, f, ensure_ascii=False, indent=1)
    log("SBC: done -> %s" % (OUT / "sbc.json"))


# ================================================================ 4. REPORT
def fmt(x, nd=3):
    return ("%." + str(nd) + "f") % x


def phase_report():
    check_pins()
    roll = read_csv(OUT / "rolling_origin.csv")
    lor = read_csv(OUT / "lor_region.csv")
    with io.open(OUT / "sbc.json", encoding="utf-8") as f:
        sbc = json.load(f)

    def roll_sub(h, model):
        return [r for r in roll if int(r["horizon"]) == h and r["model"] == model]

    lines = []
    A = lines.append
    A("# T39 — rolling-origin валидация, leave-region-out, SBC")
    A("")
    A("Проект «Страхование терроризма и диверсий (РФ)». Постановщик — сеттер, "
      "исполнитель — воркер ZCode, %s." % RUN_DATE)
    A("Ответ на внешнюю рецензию (решение 108): две точки годового бэктеста — не "
      "валидация; нужны сотни PIT, leave-region-out и проверка кода на синтетике.")
    A("")
    A("## 1. Входы (read-only, пины сверены)")
    A("")
    A("| Файл | SHA-256 | MD5 |")
    A("|---|---|---|")
    A("| `work/index2/sync_weekly.csv` | `%s` | `%s` |" % (sha256(SYNC), md5(SYNC)))
    A("| `work/index2/base2_day.csv` | `%s` | `%s` |" % (sha256(DAY), md5(DAY)))
    A("")
    A("Модели импортированы как модули из принятых скриптов (T31a, T31b, T31d, "
      "T31e, T31f), не переписаны. Целевой ряд rolling-origin — недельный "
      "суммарный ряд (204 недели 2023W001–2026W048, 17 359 событий).")
    A("")
    A("**Hawkes не включён:** это точечный процесс на событиях (время и "
      "кластеризация), а не модель недельных счётчиков; в rolling-origin по "
      "счётчикам он не входит (сравнение Hawkes с банком — решение 88, "
      "отдельный контур).")
    A("")
    A("## 2. Rolling-origin")
    A("")
    A("Схема: origins — каждая 4-я неделя с 2024-01-01 по 2026-09-01 "
      "(35 origins); train = все недели до origin; test = горизонты 1 / 4 / 13 / "
      "52 недели; 2 000 симуляций предиктива на origin×horizon. Для горизонта 52 "
      "доступны 26 origins (ряд кончается 2026W048 — окно должно уместиться "
      "целиком). Метрики: CRPS (эмпирический ансамбль), mid-PIT, покрытие 90 % "
      "(5–95 % квантили), bias = (среднее предиктива − факт)/факт.")
    A("")
    A("Спецификации: `poisson` — Пуассон GLM + режимные дамми, предиктив "
      "quasi-Poisson с φ (T31a); `nb` — NB2 с оценкой α (T31d); `markov` — "
      "2-состояния, EM (T31b); `trend_linear` — μ = b0 + b1·t + γ'D, гауссов "
      "предиктив с неопределённостью β и остатка (T31f). Все модели — на "
      "недельных суммарных счётчиках; FE территорий в недельном агрегате не "
      "определены, поэтому от T31a/T31d взяты Пуассон/NB-механика и режимные "
      "дамми (а не панельный дизайн).")
    A("")
    A("### 2.1 Сводка по horizon × model")
    A("")
    A("| Модель | h | n | CRPS | PIT ср. | Покрытие 90 % [95 % ДИ] | bias |")
    A("|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        for mdl in MODELS:
            sub = roll_sub(h, mdl)
            if not sub:
                continue
            cov = sum(int(r["cov90"]) for r in sub)
            lo, hi = wilson(cov, len(sub))
            crps = float(np.mean([float(r["crps"]) for r in sub]))
            pit = float(np.mean([float(r["pit"]) for r in sub]))
            bias = float(np.mean([float(r["bias"]) for r in sub]))
            A("| `%s` | %d | %d | %.1f | %.3f | %d/%d = %.2f [%.2f; %.2f] | %+.1f%% |"
              % (mdl, h, len(sub), crps, pit, cov, len(sub), cov / len(sub), lo, hi,
                 100 * bias))
    A("")
    A("PIT-гистограмма (доли по корзинам 0,1):")
    A("")
    A("| Модель | h | 0–.1 | .1–.2 | .2–.3 | .3–.4 | .4–.5 | .5–.6 | .6–.7 | .7–.8 | .8–.9 | .9–1 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    for h in HORIZONS:
        for mdl in MODELS:
            sub = roll_sub(h, mdl)
            if not sub:
                continue
            cnt = hist10([float(r["pit"]) for r in sub])
            tot = float(sum(cnt))
            A("| `%s` | %d | %s |" % (mdl, h, " | ".join("%.2f" % (c / tot) for c in cnt)))
    A("")
    calibrated = []
    for h in HORIZONS:
        for mdl in MODELS:
            sub = roll_sub(h, mdl)
            if not sub:
                continue
            cov = sum(int(r["cov90"]) for r in sub)
            lo, hi = wilson(cov, len(sub))
            if lo <= 0.90 <= hi:
                calibrated.append((mdl, h, cov / len(sub)))
    if calibrated:
        A("Покрытие 90 % статистически неотличимо от номинала (биномиальный "
          "95 % ДИ накрывает 0,90) у: " +
          ", ".join("`%s` h=%d (%.2f)" % (m, h, c) for m, h, c in calibrated) + ".")
    else:
        A("Ни одна модель ни на одном горизонте не имеет покрытия 90 %, "
          "статистически неотличимого от номинала: все интервалы систематически "
          "узки относительно факта.")
    A("")
    A("## 3. Leave-region-out (иерархия T31e)")
    A("")
    A("Схема: для каждой из 36 территорий модель Γ-Пуассона (T31e) обучается "
      "без неё на годах < Y, затем прогнозируется её уровень на год Y "
      "(Y = 2024, 2025) из априорного θ ~ Gamma(a, a); предиктив — "
      "NegBin(mean m_i, var m_i + m_i²/a). Две конвенции экспозиции: "
      "`record` — дни с сообщением (как в принятой T31e; экспозиция целевого "
      "года известна post factum), `grid` — календарные дни (экспозиция "
      "известна заранее; чувствительность к эндогенности экспозиции). "
      "Группы: топ-5 по событиям и 10 территорий с w < 0,5 (малые) из "
      "полного фита T31e.")
    A("")
    A("| Вариант | Группа | Ячеек | Покрытие 90 % [95 % ДИ] | Средняя отн. ошибка | Медиана отн. ошибки | Нулевых фактов |")
    A("|---|---|---|---|---|---|---|")
    for variant in ("record", "grid"):
        for grp in ("all", "top5", "small_w", "other"):
            sub = [r for r in lor if r["variant"] == variant
                   and (grp == "all" or r["group"] == grp)]
            if not sub:
                continue
            cov = sum(int(r["cov90"]) for r in sub)
            lo, hi = wilson(cov, len(sub))
            rels = [float(r["rel_err"]) for r in sub if float(r["actual"]) > 0]
            zeros = sum(1 for r in sub if float(r["actual"]) == 0)
            mean_rel = float(np.mean(rels)) if rels else float("nan")
            med_rel = float(np.median(rels)) if rels else float("nan")
            A("| `%s` | %s | %d | %d/%d = %.2f [%.2f; %.2f] | %+.1f%% | %+.1f%% | %d |"
              % (variant, grp, len(sub), cov, len(sub), cov / len(sub), lo, hi,
                 100 * mean_rel, 100 * med_rel, zeros))
    A("")
    A("Две технические оговорки к таблице. **(1) `record`, 2024:** фит на одном "
      "2023 годе уходит в границу `a → ∞` — это не сбой T39, а свойство "
      "принятого оценщика T31e на коротком окне (в её собственном бэктесте "
      "`a_train` для 2024 = 2,2·10⁹). При `a → ∞` предиктив вырождается в "
      "пуассоновский, интервалы сужаются, и покрытие топ-5 падает до 2/10: "
      "цифра честная, но обязана этой границе, а не свойству регионов. "
      "**(2) `grid`:** холодный старт даёт `m_i` уровня «средней территории» "
      "(λ на календарный день, `a` мало → тяжёлый хвост): для малых территорий "
      "это переоценка в разы (медиана +5308 % при фактах 0–2), для топ-5 — "
      "недооценка (медиана −92 %). Средняя относительная ошибка в `grid` не "
      "интерпретируется (малые знаменатели) — смотреть медиану и покрытие.")
    A("")
    A("Смысл: априорное среднее θ = 1 — прогноз «средней территории»; для топ-5 "
      "(θ̂ 2,5–2,9 в полном фите) это систематический недобор, для малых "
      "территорий — оценка около общего уровня. Покрытие интервала проверяет, "
      "достаточна ли априорная неопределённость Γ(a) для холодного старта. "
      "Итог: холодный старт иерархии покрывает 90 % в целом (64/72 в обеих "
      "конвенциях) за счёт широких интервалов малых территорий, но **не "
      "покрывает тяжёлые регионы** — заимствовать уровень у соседей нельзя, "
      "для топ-5 нужна собственная история (или внешняя экспозиция).")
    A("")
    A("## 4. SBC на синтетике (тест кода, не мира)")
    A("")
    A("Сгенерировано по 100 недельных рядов (204 недели, дизайн const + режимные "
      "дамми, μ = 8 → 40 → 80): NB2 с α = 0,5 и контрольный Пуассон. Оценщик — "
      "`fit_nb` из T31d на неделях 1–203; проверяются восстановление α и β, "
      "SBC-ранг α (асимптотическая нормаль), предиктивный PIT недели 204 (KS).")
    A("")
    A("| Семейство | α истинное | α̂ среднее (SD) | 95 % ДИ покрывает α | KS PIT (D, p) |")
    A("|---|---|---|---|---|")
    for fam, label in (("nb2", "NB2"), ("poisson", "Poisson")):
        s = sbc[fam]
        cov = s["ci95_coverage_alpha"]
        cov_txt = "%.0f%%" % (100 * cov) if cov is not None else "— (α на границе 0)"
        A("| %s | %.1f | %.3f (%.3f) | %s | %.3f, p=%.3f |"
          % (label, s["true_alpha"], s["alpha_hat"]["mean"], s["alpha_hat"]["sd"],
             cov_txt, s["predictive_pit"]["ks_D"], s["predictive_pit"]["ks_p"]))
    A("")
    A("β-восстановление и SBC-ранги коэффициентов:")
    A("")
    A("| Семейство | β | истинное | среднее | SD | bias | KS ранга (p) |")
    A("|---|---|---|---|---|---|---|")
    for fam, label in (("nb2", "NB2"), ("poisson", "Poisson")):
        for b in sbc[fam]["beta_hat"]:
            A("| %s | b%d | %.3f | %.3f | %.3f | %+.4f | p=%.3f |"
              % (label, b["index"], b["true"], b["mean"], b["sd"], b["bias"],
                 b["sbc_rank_ks_p"]))
    A("")
    A("PIT-гистограммы SBC (доли по корзинам 0,1):")
    A("")
    A("| Семейство | 0–.1 | .1–.2 | .2–.3 | .3–.4 | .4–.5 | .5–.6 | .6–.7 | .7–.8 | .8–.9 | .9–1 |")
    A("|---|---|---|---|---|---|---|---|---|---|---|")
    for fam, label in (("nb2", "NB2"), ("poisson", "Poisson")):
        cnt = sbc[fam]["predictive_pit"]["hist"]
        tot = float(sum(cnt))
        A("| %s | %s |" % (label, " | ".join("%.2f" % (c / tot) for c in cnt)))
    A("")
    A("## 5. Что означает картина для «квартал/год»")
    A("")
    A("Квартальный горизонт — это h = 13 недель, годовой — h = 52. По таблице "
      "2.1 на этих горизонтах видно, какие модели держат покрытие, а какие "
      "систематически занижают: это прямой ответ на вопрос о переносе "
      "калибровки с недельного на квартальный/годовой масштаб. Ключевой эффект — "
      "нестационарность: расширяющееся окно не видит следующего скачка, поэтому "
      "PIT у режимных моделей концентрируется у 1, а покрытие падает с ростом "
      "горизонта; трендовая форма частично переносит рост, но остаточная "
      "дисперсия её интервалов узка.")
    A("")
    A("## 6. Ограничения")
    A("")
    A("* **Соседние PIT коррелированы:** origins каждые 4 недели, окна теста "
      "перекрываются (особенно h = 52) — эффективный размер выборки меньше "
      "числа строк; 35 origins — не тысячи.")
    A("* **Ревизий данных нет (vintages):** используется сегодняшняя версия ряда "
      "для всех исторических origin; эффект пересмотров не измеряется.")
    A("* **Mid-PIT** для дискретных предиктивов; 2 000 симуляций — MC-шум "
      "порядка 1/√2000 на отдельную оценку.")
    A("* **Leave-region-out:** в конвенции `record` экспозиция целевого года — "
      "дни с сообщением (эндогенна, как в принятой T31e); `grid` — контроль "
      "календарной экспозицией. Априорное θ = 1 означает холодный старт «как "
      "средняя территория» — для тяжёлых регионов недобор по построению.")
    A("* **SBC** — тест кода оценщика и предиктива на синтетике без тренда "
      "сверх режимов и без региональной структуры; α на границе 0 (Пуассон) "
      "делает Wald-покрытие/ранг α вырожденными — содержательны PIT и ранги β.")
    A("* **Hawkes** в rolling-origin не включён по построению (точечный процесс "
      "на событиях, не счётчики); его apparent criticality проверяется T38, "
      "а не этим заданием.")
    A("* **Не проверено:** история ревизий ряда, независимость источников "
      "событий, влияние выбора 4-недельного шага origins.")
    A("")
    A("## 7. Артефакты")
    A("")
    A("* `rolling_origin.csv` — %d строк (origin×horizon×model)." % len(roll))
    A("* `lor_summary.csv` — сводка horizon×model (PIT-гистограмма, покрытие с "
      "биномиальным 95 % ДИ, средний CRPS, bias).")
    A("* `lor_region.csv` — %d строк leave-region-out (36 территорий × 2 года × "
      "2 конвенции экспозиции)." % len(lor))
    A("* `sbc.json` — SBC: параметры, восстановление, KS, гистограммы.")
    A("* `run_t39.py` — скрипт (фазы rolling / lor / sbc / report / check).")
    A("* `progress.log` — журнал прогона.")
    A("")
    with io.open(OUT / "REPORT.md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
    log("report: done -> %s" % (OUT / "REPORT.md"))


# ================================================================= 5. CHECK
def phase_check():
    check_pins()
    roll = read_csv(OUT / "rolling_origin.csv")
    lor = read_csv(OUT / "lor_region.csv")
    with io.open(OUT / "sbc.json", encoding="utf-8") as f:
        sbc = json.load(f)
    n_exp = 0
    weeks = 0
    # ожидаемое число строк: 35 origins, h<=13; h=52 -> 26 origins
    n_exp = 35 * 3 * 4 + 26 * 4
    assert len(roll) == n_exp, "rolling rows %d != %d" % (len(roll), n_exp)
    assert all(0.0 <= float(r["pit"]) <= 1.0 for r in roll), "PIT out of [0,1]"
    assert len(lor) == 36 * 2 * 2, "LOR rows %d" % len(lor)
    assert all(0.0 <= float(r["pit"]) <= 1.0 for r in lor), "LOR PIT out of [0,1]"
    assert sbc["nb2"]["n_rep"] == 100 and sbc["poisson"]["n_rep"] == 100
    for h in HORIZONS:
        for mdl in MODELS:
            sub = [r for r in roll if int(r["horizon"]) == h and r["model"] == mdl]
            if sub:
                weeks += len(sub)
    log("check OK: rolling=%d (expected %d), lor=%d, sbc reps=100/100, pit in [0,1], "
        "cells=%d" % (len(roll), n_exp, len(lor), weeks))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--phase", required=True,
                    choices=["rolling", "lor", "sbc", "report", "check", "all"])
    args = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)
    log("T39 phase=%s start (%s)" % (args.phase, RUN_DATE))
    check_pins()
    mp, mn, mm, mt, mh = modules()
    if args.phase in ("rolling", "all"):
        phase_rolling(mp, mn, mm, mt, mh)
    if args.phase in ("lor", "all"):
        phase_lor(mp, mn, mm, mt, mh)
    if args.phase in ("sbc", "all"):
        phase_sbc(mp, mn, mm, mt, mh)
    if args.phase in ("report", "all"):
        phase_report()
    if args.phase in ("check", "all"):
        phase_check()
    log("T39 phase=%s done" % args.phase)


if __name__ == "__main__":
    main()

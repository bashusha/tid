#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ячейка сравнения моделей (начало S3): 6 моделей, одна шкала.

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/compare_models.py

Принцип: модели НЕ переписываются. Каждая модель импортируется из своего
принятого build-скрипта (T31a…T31f) и прогоняется тем же кодом, что дал
принятый fit. Общий предиктант — сумма недель целевого года (это и есть годовой
итог), поэтому сравнение честное: одна шкала, 4 000 симуляций, expanding window
(train = годы < target; target 2024 и 2025).

Метрики: CRPS (wxlib.evaluation.crps_ensemble) — число, чем меньше тем лучше;
PIT (доля симуляций <= факта) — калибровка, 0,5 = несмещённо; 1,0 = систематический
недобор. Плюс точечный прогноз и факт.

Модель фрагментов (984) НЕ входит — у неё свой контур (решение 75).
Выход: work/compare/{backtest_compare.csv, summary.json, summary.csv}.
Вход не изменяется, ничего не удаляется.
"""
import hashlib
import importlib.util
import io
import json
import math
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
TASKS = PROJ / "tasks"
OUT = PROJ / "work" / "compare"
DAY_CSV = PROJ / "work" / "index2" / "base2_day.csv"
BASE2 = PROJ / "work" / "index2" / "base2_day.csv"

sys.path.insert(0, str(STEND))
from wxlib import evaluation as wx  # noqa: E402
from wxlib.seasonal import crps_ensemble  # noqa: E402

N_SIM = 4000
SEED = 1
TARGETS = (2024, 2025)
RUN_DATE = date(2026, 11, 28).isoformat()


def log(msg):
    try:
        print(msg, flush=True)
    except UnicodeEncodeError:
        enc = sys.stdout.encoding or "ascii"
        print(msg.encode(enc, "replace").decode(enc, "replace"), flush=True)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def load_module(name, rel):
    path = TASKS / rel
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------------ модели
def run_poisson():
    m = load_module("cmp_poisson", "T31a_model_poisson/build_poisson.py")
    raw, panel, terr = m.load_panel()
    counts = panel.groupby("territory")["events"].sum().sort_values(ascending=False)
    ref_idx = terr.index(counts.index[0])
    regime_cols = [(nm, np.datetime64(d)) for nm, d in m.REGIMES]

    def fn(ty, n, rng):
        train = panel[panel["year"] < ty]
        Xt, _ = m.build_X(train, terr, ref_idx, regime_cols)
        ft = m.fit_poisson(Xt, train["events"].values)
        test = panel[panel["year"] == ty]
        Xs, _ = m.build_X(test, terr, ref_idx, regime_cols)
        mu_s = np.exp(np.clip(Xs @ ft["beta"], -30, 30))
        lam = float(mu_s.sum())
        ph = max(ft["phi"], 1.0)
        if ph <= 1.0 + 1e-9:
            return rng.poisson(lam, n).astype(float), lam, ph
        r = lam / (ph - 1.0)
        p = 1.0 / ph
        return rng.negative_binomial(r, p, n).astype(float), lam, ph

    actual = {ty: float(panel.loc[panel["year"] == ty, "events"].sum()) for ty in TARGETS}
    return "poisson", "Пуассон + режимные (φ)", fn, actual


def run_nb():
    m = load_module("cmp_nb", "T31d_model_nb/build_nb.py")
    raw, panel, terr = m.load_panel()
    counts = panel.groupby("territory")["events"].sum().sort_values(ascending=False)
    ref_idx = terr.index(counts.index[0])
    regime_cols = [(nm, np.datetime64(d)) for nm, d in m.REGIMES]
    cache = {}

    def fn(ty, n, rng):
        if ty not in cache:
            train = panel[panel["year"] < ty]
            Xt, _ = m.build_X(train, terr, ref_idx, regime_cols)
            cache[ty] = m.fit_nb(Xt, train["events"].values.astype(float))
        ft = cache[ty]
        test = panel[panel["year"] == ty]
        Xs, _ = m.build_X(test, terr, ref_idx, regime_cols)
        mu_s = np.exp(np.clip(Xs @ ft["beta"], -30, 30))
        lam = float(mu_s.sum())
        a = ft["alpha"]
        a_eff = a * float((mu_s ** 2).sum()) / (lam * lam) if lam > 0 else a
        if a_eff <= 1e-9:
            return rng.poisson(lam, n).astype(float), lam, a
        r = 1.0 / a_eff
        p = r / (r + lam)
        return rng.negative_binomial(r, p, n).astype(float), lam, a

    actual = {ty: float(panel.loc[panel["year"] == ty, "events"].sum()) for ty in TARGETS}
    return "nb", "NB (α = %.2f)" % 0.65, fn, actual


def run_hier():
    m = load_module("cmp_hier", "T31e_model_hier/build_hier.py")
    df = m.load_record()

    def fit_on(ty):
        sub = df[df["year"] < ty]
        t, nn, yy = m.sufficient(sub)
        kp = nn.sum(axis=1) > 0
        t, nn, yy = [a_ for a_, k in zip(t, kp) if k], nn[kp], yy[kp]
        free = [0, 3]
        if nn[:, 1].sum() > 0:
            free.append(1)
        if nn[:, 2].sum() > 0:
            free.append(2)
        lam0 = max(yy.sum() / max(nn.sum(), 1.0), 1e-6)
        st = [np.array([math.log(lam0), 0.0, 0.0, math.log(a0)]) for a0 in (2.0, 5.0, 20.0)]
        xb, _ = m.fit_hier(nn, yy, st, free)
        return t, nn, yy, xb

    def fn(ty, n, rng):
        ts, ns, ys, xb = fit_on(ty)
        a_t = math.exp(xb[3])
        m_tr = math.exp(xb[0]) * (ns[:, 0] + math.exp(xb[1]) * ns[:, 1]
                                  + math.exp(xb[1] + xb[2]) * ns[:, 2])
        sub = df[df["year"] == ty]
        t2, n2, _ = m.sufficient(sub)
        idx = {t: i for i, t in enumerate(ts)}
        lam_t, e1_t, e2_t = math.exp(xb[0]), math.exp(xb[1]), math.exp(xb[2])
        m_te = np.array([lam_t * (n2[k, 0] + e1_t * n2[k, 1] + e1_t * e2_t * n2[k, 2])
                         for k in range(len(t2))])
        # апостериорное theta_i = (a + Y_i)/(a + m_i); точечный прогноз (m_te*th).sum()
        th = np.array([(a_t + ys[idx[t]].sum()) / (a_t + m_tr[idx[t]]) if t in idx else 1.0
                       for t in t2])
        shape = a_t + np.array([ys[idx[t]].sum() if t in idx else 0.0 for t in t2])
        rate = a_t + np.array([m_tr[idx[t]] if t in idx else 0.0 for t in t2])
        draws = rng.gamma(shape, 1.0 / rate, size=(n, len(t2)))
        return rng.poisson(draws * m_te[None, :]).sum(axis=1).astype(float), float((m_te * th).sum()), a_t

    actual = {ty: float(df.loc[df["year"] == ty, "events"].sum()) for ty in TARGETS}
    return "hier", "Иерархия Gamma-Poisson", fn, actual


def run_markov():
    m = load_module("cmp_markov", "T31b_model_markov/build_markov.py")
    years, weeks, y = m.load_weekly(m.INPUT)

    def fn(ty, n, rng):
        tr = years < ty
        b = m.fit_best(y[tr], m.N_RESTART_BT, m.SEED + ty)
        horizon = int((years == ty).sum())
        sims = m.forecast_year(y[tr], b["P"], b["lam"], b["pi"], horizon, n, rng)
        return sims, float(sims.mean()), float(b["lam"][1])

    actual = {ty: float(y[years == ty].sum()) for ty in TARGETS}
    return "markov", "Markov-switching (2 сост.)", fn, actual


def run_hawkes():
    m = load_module("cmp_hawkes", "T31c_model_hawkes/build_hawkes.py")
    base2, n_msgs, n_ev = m.load_base2()
    ev_dt = m.to_days(base2)
    t_all = np.sort(ev_dt)
    ORIGIN = m.ORIGIN

    def fn(ty, n, rng):
        S, E = m.YEAR_START[ty], m.YEAR_END[ty]
        hist = m.hist_before(t_all, S)
        f = m.fit_hawkes(hist, maxiter=1200, n_starts=4)
        pred = m.hawkes_mean_count(f, S, E, t_all)
        smp = m.simulate_counts(f, t_all, S, E, n, m.SEED + ty)
        if not math.isfinite(pred):
            pred = float(smp.mean())
        return smp.astype(float), float(pred), float(f["branch_ratio"])

    actual = {ty: float(((ev_dt >= (m.YEAR_START[ty] - ORIGIN).total_seconds() / 86400.0)
                         & (ev_dt < (m.YEAR_END[ty] - ORIGIN).total_seconds() / 86400.0)).sum())
              for ty in TARGETS}
    return "hawkes", "Hawkes (α/β = 0,977)", fn, actual


def run_trends():
    m = load_module("cmp_trends", "T31f_model_trends/build_trends.py")
    d = m.load_weekly(m.IN_CSV)

    def fn(ty, n, rng):
        train = d["year"].to_numpy() < ty
        test = d["year"].to_numpy() == ty
        X, names = m._prep("linear", d)
        keep = [0] + [j for j in range(1, X.shape[1]) if np.ptp(X[train, j]) > 0]
        Xt = X[:, keep]
        y = d["events"].to_numpy(float)
        beta, *_ = np.linalg.lstsq(Xt[train], y[train], rcond=None)
        mu_tr = Xt[train] @ beta
        rss = float(((y[train] - mu_tr) ** 2).sum())
        ntr, ptr = Xt[train].shape
        s2 = rss / (ntr - ptr)
        mu_te = Xt[test] @ beta
        pred = float(mu_te.sum())
        tot = rng.normal(pred, math.sqrt(s2 * int(test.sum())), n)
        return np.maximum(tot, 0.0), pred, s2

    actual = {ty: float(d.loc[d["year"] == ty, "events"].sum()) for ty in TARGETS}
    return "trends", "Тренд (линейный)", fn, actual


RUNNERS = [run_poisson, run_nb, run_hier, run_markov, run_hawkes, run_trends]


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log("сравнение моделей: %s" % RUN_DATE)
    log("вход base2_day sha256=%s" % sha256(DAY_CSV)[:16])

    rows = []
    for runner in RUNNERS:
        name, label, fn, actual = runner()
        for ty in TARGETS:
            rng = np.random.default_rng(SEED + ty)
            smp, point, extra = fn(ty, N_SIM, rng)
            q = np.quantile(smp, np.linspace(0.005, 0.995, 199))
            p = float(wx.pit(q, actual[ty]))
            cr = float(crps_ensemble(smp, actual[ty]))
            rows.append({"year": ty, "model": name, "label": label,
                         "predicted": point, "actual": actual[ty], "pit": p, "crps": cr,
                         "extra": extra,
                         "q05": float(np.quantile(smp, 0.05)),
                         "q95": float(np.quantile(smp, 0.95))})
            log("  %-8s %d pred %8.0f fact %6.0f  PIT %.3f  CRPS %8.1f"
                % (name, ty, point, actual[ty], p, cr))

    with io.open(OUT / "backtest_compare.csv", "w", encoding="utf-8", newline="") as f:
        f.write("year;model;label;predicted;actual;pit;crps;q05;q95\n")
        for r in rows:
            f.write("%d;%s;%s;%.3f;%.0f;%.4f;%.3f;%.1f;%.1f\n"
                    % (r["year"], r["model"], r["label"], r["predicted"], r["actual"],
                       r["pit"], r["crps"], r["q05"], r["q95"]))

    summary = []
    seen = []
    for r in rows:
        if r["model"] not in [s["model"] for s in seen]:
            seen.append({"model": r["model"], "label": r["label"]})
    for s in seen:
        rs = [r for r in rows if r["model"] == s["model"]]
        summary.append({"model": s["model"], "label": s["label"],
                        "pit_mean": float(np.mean([r["pit"] for r in rs])),
                        "crps_mean": float(np.mean([r["crps"] for r in rs])),
                        "rel_bias": float(np.mean([(r["predicted"] - r["actual"]) / r["actual"]
                                                   for r in rs]))})
    summary.sort(key=lambda x: x["crps_mean"])

    with io.open(OUT / "summary.json", "w", encoding="utf-8") as f:
        json.dump({"date": RUN_DATE, "n_sim": N_SIM, "targets": list(TARGETS),
                   "models": summary,
                   "note": "одна шкала: сумма недель года; AIC/BIC не сравниваются "
                           "(разная единица наблюдения у моделей)"},
                  f, ensure_ascii=False, indent=1)
    with io.open(OUT / "summary.csv", "w", encoding="utf-8", newline="") as f:
        f.write("model;label;pit_mean;crps_mean;rel_bias\n")
        for r in summary:
            f.write("%s;%s;%.4f;%.3f;%.4f\n" % (r["model"], r["label"], r["pit_mean"],
                                                r["crps_mean"], r["rel_bias"]))
    log("готово: %s" % OUT)
    for r in summary:
        log("  %-8s CRPS %8.1f  PIT %.3f  bias %+.1f%%"
            % (r["model"], r["crps_mean"], r["pit_mean"], 100 * r["rel_bias"]))


if __name__ == "__main__":
    main()
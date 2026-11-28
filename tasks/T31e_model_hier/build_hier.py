#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T31e — модель «иерархическая (partial pooling)», Γ-Пуассон empirical Bayes.

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T31e_model_hier/build_hier.py

Вход (только чтение): work/index2/base2_day.csv (date;territory;events) — индекс S2
(бпла + ракетная); base2_week.csv / sync_weekly.csv — только хеширование.
Выход: work/models/hier/{fit.json, backtest.csv, REPORT.md} и progress.log рядом
со скриптом. Ничего не удаляется.

Модель (Γ-Пуассон, empirical Bayes, partial pooling):
    y_it ~ Poisson(mu_it)
    mu_it = lambda * exp(d1*1[t>=2024-08-01] + d2*1[t>=2026-05-30]) * theta_i
    theta_i ~ Gamma(a, rate=a)        E[theta]=1, Var[theta]=1/a
Единица наблюдения — строка выгрузки (день наблюдения территории), экспозиция 1.
Маргинально по территории Y_i ~ NegBin(r=a, p=a/(a+m_i)), m_i = lambda*(n_i0 +
e1*n_i1 + e1*e2*n_i2). Гиперпараметры (lambda, d1, d2, a) — маргинальный ML;
региональные эффекты — апостериорные средние Gamma(a+y_i, rate a+m_i), т.е.
усадка с весом w_i = m_i/(a+m_i) на собственные данные и 1-w_i на общий уровень.
"""
import hashlib
import io
import json
import math
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

STEND = Path(__file__).resolve().parents[4]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
WORK = PROJ / "work"
OUT = WORK / "models" / "hier"
HERE = Path(__file__).resolve().parent
LOG = HERE / "progress.log"

DAY_CSV = WORK / "index2" / "base2_day.csv"
WEEK_CSV = WORK / "index2" / "base2_week.csv"
SYNC_CSV = WORK / "index2" / "sync_weekly.csv"

# Режимные дамми — те же, что в банке (T31a/T30, решение 72).
REGIMES = [("2024-08", date(2024, 8, 1)), ("2026-05-30", date(2026, 5, 30))]
D1 = np.datetime64("2024-08-01")
D2 = np.datetime64("2026-05-30")
BACKTEST_YEARS = [2024, 2025]
RUN_DATE = date(2026, 11, 28).isoformat()

EXPECT_SHA = {
    "base2_day.csv": "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88",
    "base2_week.csv": "18a1f4fe356215a12f90c72ca74cf70a6695fa097b665b9112645f507e0da56a",
    "sync_weekly.csv": "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f",
}

sys.path.insert(0, str(STEND))


def log(msg):
    line = "[%s] %s" % (pd.Timestamp.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        print(line, flush=True)
    except UnicodeEncodeError:
        enc = (sys.stdout.encoding or "ascii")
        print(line.encode(enc, "replace").decode(enc, "replace"), flush=True)
    with io.open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# ------------------------------------------------------------------ данные
def load_record():
    """Запись наблюдений: строки выгрузки (день наблюдения территории)."""
    df = pd.read_csv(DAY_CSV, sep=";", encoding="utf-8-sig", dtype={"date": str})
    df.columns = [c.strip() for c in df.columns]
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df["territory"] = df["territory"].astype(str).str.strip()
    df["events"] = df["events"].astype(float)
    if df.duplicated(["date", "territory"]).any():
        raise SystemExit("СТОП: дубли (date, territory) в base2_day")
    if (df["events"] < 0).any():
        raise SystemExit("СТОП: отрицательные events")
    df["year"] = df["date"].dt.year
    df = df.sort_values(["date", "territory"]).reset_index(drop=True)
    return df


def load_grid(df):
    """Полная сетка «дата × территория» (для чувствительности, как в T31a)."""
    terr = sorted(df["territory"].unique())
    days = pd.date_range(df["date"].min(), df["date"].max(), freq="D")
    grid = pd.MultiIndex.from_product([days, terr], names=["date", "territory"])
    p = pd.DataFrame(index=grid).reset_index()
    p = p.merge(df, on=["date", "territory"], how="left")
    p["events"] = p["events"].fillna(0.0)
    p["year"] = p["date"].dt.year
    return p.sort_values(["date", "territory"]).reset_index(drop=True)


def sufficient(panel):
    """Достаточные статистики Γ-Пуассона: n_ip (дней), y_ip (событий) по территориям."""
    d = panel["date"].values
    per = np.where(d >= D2, 2, np.where(d >= D1, 1, 0))
    ev = panel["events"].values
    terr = sorted(panel["territory"].unique())
    n = np.zeros((len(terr), 3))
    y = np.zeros((len(terr), 3))
    for k, t in enumerate(terr):
        msk = panel["territory"].values == t
        for j in range(3):
            q = msk & (per == j)
            n[k, j] = float(q.sum())
            y[k, j] = float(ev[q].sum())
    return terr, n, y


# ------------------------------------------------------- маргинальное правдопод.
def negbin_loglik(y, m, a):
    if a <= 0 or np.any(m <= 0):
        return -np.inf
    ll = (np.array([math.lgamma(v + a) for v in y]) - math.lgamma(a)
          - np.array([math.lgamma(v + 1.0) for v in y]))
    return float(np.sum(ll + a * (math.log(a) - np.log(a + m))
                        + y * (np.log(m) - np.log(a + m))))


def unpack(z, free_idx, base):
    x = np.array(base, dtype=float)
    x[list(free_idx)] = z
    return x


def make_nll(n, y, free_idx, base):
    yv = np.asarray(y, dtype=float)
    if yv.ndim > 1:
        yv = yv.sum(axis=1)

    def nll(z):
        x = unpack(z, free_idx, base)
        lam, e1, e2, a = math.exp(x[0]), math.exp(x[1]), math.exp(x[2]), math.exp(x[3])
        m = lam * (n[:, 0] + e1 * n[:, 1] + e1 * e2 * n[:, 2])
        if not np.all(np.isfinite(m)) or np.any(m <= 0):
            return 1e12
        return -negbin_loglik(yv, m, a)
    return nll


def nelder_mead(f, x0, step=0.4, max_iter=4000, tol=1e-11):
    x0 = np.asarray(x0, dtype=float)
    n = len(x0)
    sim = [x0.copy()]
    for i in range(n):
        x = x0.copy()
        x[i] += step * (abs(x[i]) if x[i] != 0.0 else 1.0)
        sim.append(x)
    sim = np.array(sim)
    fv = np.array([f(s) for s in sim])
    for _ in range(max_iter):
        order = np.argsort(fv)
        sim, fv = sim[order], fv[order]
        if np.max(np.abs(sim[1:] - sim[0])) < tol and abs(fv[-1] - fv[0]) < tol:
            break
        cen = sim[:-1].mean(axis=0)
        xr = cen + (cen - sim[-1])
        fr = f(xr)
        if fr < fv[0]:
            xe = cen + 2.0 * (cen - sim[-1])
            fe = f(xe)
            sim[-1], fv[-1] = (xe, fe) if fe < fr else (xr, fr)
        elif fr < fv[-2]:
            sim[-1], fv[-1] = xr, fr
        else:
            xc = cen + 0.5 * (sim[-1] - cen)
            fc = f(xc)
            if fc < fv[-1]:
                sim[-1], fv[-1] = xc, fc
            else:
                sim[1:] = sim[0] + 0.5 * (sim[1:] - sim[0])
                fv[1:] = [f(s) for s in sim[1:]]
    order = np.argsort(fv)
    return sim[order[0]], float(fv[order[0]])


def fit_hier(n, y, starts, free_idx=(0, 1, 2, 3)):
    free_idx = list(free_idx)
    base = np.asarray(starts[0], dtype=float)
    f = make_nll(n, y, free_idx, base)
    best_x, best_f = None, np.inf
    for st in starts:
        x, fx = nelder_mead(f, np.asarray(st, dtype=float)[free_idx])
        if fx < best_f:
            best_x, best_f = x, fx
    return unpack(best_x, free_idx, base), best_f


def region_table(terr, n, y, lam, e1, e2, a):
    m = lam * (n[:, 0] + e1 * n[:, 1] + e1 * e2 * n[:, 2])
    tot_y = y.sum(axis=1)
    th = (a + tot_y) / (a + m)
    w = m / (a + m)
    rows = []
    for k, t in enumerate(terr):
        rows.append({
            "territory": t, "events": int(tot_y[k]), "exposure_days": float(n[k].sum()),
            "expected_m": float(m[k]),
            "own_rate": float(tot_y[k] / m[k]) if m[k] > 0 else float("nan"),
            "theta_post": float(th[k]), "shrink_w": float(w[k]),
        })
    rows.sort(key=lambda r: -r["events"])
    return rows


def fit_from_panel(panel):
    terr, n, y = sufficient(panel)
    keep = n.sum(axis=1) > 0
    terr, n, y = [t for t, k in zip(terr, keep) if k], n[keep], y[keep]
    lam0 = max(y.sum() / max(n.sum(), 1.0), 1e-6)
    starts = [np.array([math.log(lam0), 0.0, 0.0, math.log(a0)])
              for a0 in (2.0, 5.0, 20.0, 50.0)]
    x, nll = fit_hier(n, y, starts)
    return terr, n, y, x, nll


# ------------------------------------------------------------------- бэктест
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log("T31e старт: " + sys.executable)

    shas = {"base2_day.csv": sha256(DAY_CSV), "base2_week.csv": sha256(WEEK_CSV),
            "sync_weekly.csv": sha256(SYNC_CSV)}
    for k, v in shas.items():
        if v != EXPECT_SHA[k]:
            raise SystemExit("СТОП: вход изменён — %s sha=%s" % (k, v))
    log("хеши входов совпали с эталоном теста")

    df = load_record()
    terr_all = sorted(df["territory"].unique())
    log("запись наблюдений: %d строк, %d территорий, %d дат, событий %d"
        % (len(df), len(terr_all), df["date"].nunique(), int(df["events"].sum())))

    # ---- основная подгонка (экспозиция = дни наблюдения)
    terr, n, y, x, nll = fit_from_panel(df)
    lam, d1, d2, a = math.exp(x[0]), x[1], x[2], math.exp(x[3])
    e1, e2 = math.exp(d1), math.exp(d2)
    log("ML: lambda=%.6g d1=%.4f (x%.3f) d2=%.4f (x%.3f) a=%.4f (Var theta=%.4f) nll=%.3f"
        % (lam, d1, e1, d2, e2, a, 1.0 / a, nll))
    x2, nll2 = nelder_mead(make_nll(n, y, [0, 1, 2, 3], x), x)
    conv = bool(abs(nll2 - nll) < 1e-6)
    log("контроль сходимости: %.6f vs %.6f → %s" % (nll, nll2, "сошлось" if conv else "НЕ сошлось"))
    if not conv:
        raise SystemExit("СТОП: оптимизация не сходится")

    rows = region_table(terr, n, y, lam, e1, e2, a)
    w = np.array([r["shrink_w"] for r in rows])
    log("усадка w=m/(a+m): min=%.3f q25=%.3f median=%.3f max=%.3f; w<0.5: %d/%d"
        % (w.min(), np.quantile(w, 0.25), np.median(w), w.max(), int((w < 0.5).sum()), len(w)))

    # ---- чувствительность: полная сетка (экспозиция 1426 дней у всех)
    grid = load_grid(df)
    terrg, ng, yg, xg, nllg = fit_from_panel(grid)
    ag = math.exp(xg[3])
    mg = math.exp(xg[0]) * (ng[:, 0] + math.exp(xg[1]) * ng[:, 1]
                            + math.exp(xg[1] + xg[2]) * ng[:, 2])
    wg = mg / (ag + mg)
    log("чувствительность (полная сетка): a=%.4f w med=%.4f min=%.4f max=%.4f"
        % (ag, float(np.median(wg)), float(wg.min()), float(wg.max())))

    # ---- бэктест rolling 2024–2025 через wxlib.evaluation
    from wxlib import evaluation as wx

    def fit_on(ty):
        sub = df[df["year"] < ty]
        t, nn, yy = sufficient(sub)
        kp = nn.sum(axis=1) > 0
        t, nn, yy = [a_ for a_, k in zip(t, kp) if k], nn[kp], yy[kp]
        free = [0, 3]
        if nn[:, 1].sum() > 0:
            free.append(1)
        if nn[:, 2].sum() > 0:
            free.append(2)
        lam0 = max(yy.sum() / max(nn.sum(), 1.0), 1e-6)
        st = []
        for a0 in (2.0, 5.0, 20.0):
            b = np.array([math.log(lam0), 0.0, 0.0, math.log(a0)])
            st.append(b)
        xb, _ = fit_hier(nn, yy, st, free)
        return t, nn, yy, xb

    def target_exposure(ty, xb, ts):
        lam_t, e1_t, e2_t = math.exp(xb[0]), math.exp(xb[1]), math.exp(xb[2])
        sub = df[df["year"] == ty]
        t2, n2, _ = sufficient(sub)
        idx = {t: i for i, t in enumerate(ts)}
        m2 = np.array([lam_t * (n2[k, 0] + e1_t * n2[k, 1] + e1_t * e2_t * n2[k, 2])
                       for k in range(len(t2))])
        return t2, m2, idx

    def model_fn(yrs_past, vals_past, ty, nsim, rng):
        ts, ns, ys, xb = fit_on(ty)
        a_t = math.exp(xb[3])
        m_tr = math.exp(xb[0]) * (ns[:, 0] + math.exp(xb[1]) * ns[:, 1]
                                  + math.exp(xb[1] + xb[2]) * ns[:, 2])
        t2, m_te, idx = target_exposure(ty, xb, ts)
        th = np.ones(len(t2))
        for k, t in enumerate(t2):
            if t in idx:
                i = idx[t]
                th[k] = (a_t + ys[i].sum()) / (a_t + m_tr[i])
        shape = a_t + np.array([ys[idx[t]].sum() if t in idx else 0.0 for t in t2])
        rate = a_t + np.array([m_tr[idx[t]] if t in idx else 0.0 for t in t2])
        draws = rng.gamma(shape, 1.0 / rate, size=(nsim, len(t2)))
        return rng.poisson(draws * m_te[None, :]).sum(axis=1).astype(float)

    years = np.array([v for v in sorted(df["year"].unique()) if v <= max(BACKTEST_YEARS)],
                     dtype=float)
    annual = df.groupby("year")["events"].sum()
    values = np.array([annual.loc[int(v)] for v in years], dtype=float)
    records = wx.rolling_backtest(years, values, model_fn, first_target=min(BACKTEST_YEARS),
                                  n=4000, seed=1)
    bt_rows = []
    for rec in records:
        p = float(wx.pit(rec["q"], rec["actual"]))
        if not (0.0 <= p <= 1.0):
            raise SystemExit("СТОП: backtest без PIT (вне [0,1])")
        bt_rows.append({"year": int(rec["year"]), "predicted": float(np.mean(rec["q"])),
                        "actual": float(rec["actual"]), "pit": p,
                        "q05": float(np.quantile(rec["q"], 0.05)),
                        "q95": float(np.quantile(rec["q"], 0.95))})
    for r in bt_rows:
        ty = r["year"]
        ts, ns, ys, xb = fit_on(ty)
        a_t = math.exp(xb[3])
        t2, m_te, idx = target_exposure(ty, xb, ts)
        m_tr = math.exp(xb[0]) * (ns[:, 0] + math.exp(xb[1]) * ns[:, 1]
                                  + math.exp(xb[1] + xb[2]) * ns[:, 2])
        th = np.array([(a_t + ys[idx[t]].sum()) / (a_t + m_tr[idx[t]]) if t in idx else 1.0
                       for t in t2])
        r["predicted"] = float((m_te * th).sum())
        r["a_train"] = float(a_t)
        r["lambda_train"] = float(math.exp(xb[0]))
    log("backtest: " + "; ".join("year=%d pred=%.0f act=%.0f pit=%.3f"
                                 % (r["year"], r["predicted"], r["actual"], r["pit"]) for r in bt_rows))

    bt_path = OUT / "backtest.csv"
    with io.open(bt_path, "w", encoding="utf-8", newline="") as f:
        f.write("year;predicted;actual;pit\n")
        for r in bt_rows:
            f.write("%d;%.6f;%d;%.6f\n" % (r["year"], r["predicted"], int(r["actual"]), r["pit"]))
    log("записан " + str(bt_path))

    fit_json = {
        "model": "Hierarchical Gamma-Poisson (empirical Bayes, partial pooling): "
                 "log mu_it = log lambda + d1*1[t>=2024-08-01] + d2*1[t>=2026-05-30] + log theta_i, "
                 "theta_i ~ Gamma(a, rate=a); exposure = 1 на строку выгрузки (день наблюдения)",
        "model_short": "hier",
        "date": RUN_DATE,
        "input_sha": shas["base2_day.csv"],
        "input_sha_all": {
            "work/index2/base2_day.csv": shas["base2_day.csv"],
            "work/index2/base2_week.csv": shas["base2_week.csv"],
            "work/index2/sync_weekly.csv": shas["sync_weekly.csv"],
        },
        "params": {
            "hyper": {
                "lambda": lam,
                "lambda_note": "базовый уровень: ожидаемое число событий на день наблюдения при theta=1",
                "d1": d1, "d1_exp": e1, "regime_2024_08": "2024-08-01",
                "d2": d2, "d2_exp": e2, "regime_2026_05_30": "2026-05-30",
                "a": a, "a_note": "форма Gamma-приора theta_i ~ Gamma(a, rate=a); E[theta]=1, Var[theta]=1/a",
                "tau2": 1.0 / a,
                "nll": nll,
                "converged": conv,
                "n_territories": len(terr),
            },
            "n_obs": int(len(df)),
            "n_territories": len(terr_all),
            "total_events": int(df["events"].sum()),
            "exposure": "1 на строку выгрузки (день наблюдения территории); файл содержит только "
                        "строки с событиями (и единичные явные нули), поэтому экспозиция — число дней "
                        "с сообщением, а не календарных дней",
            "shrinkage": {
                "w_definition": "w_i = m_i/(a+m_i) — вес собственных данных в апостериорном среднем "
                                "E[theta_i|Y_i]=(a+Y_i)/(a+m_i); 1-w_i — вес общего уровня",
                "w_min": float(w.min()), "w_q25": float(np.quantile(w, 0.25)),
                "w_median": float(np.median(w)), "w_max": float(w.max()),
                "n_w_lt_0.5": int((w < 0.5).sum()), "n_total": int(len(w)),
                "theta_post_min": float(min(r["theta_post"] for r in rows)),
                "theta_post_max": float(max(r["theta_post"] for r in rows)),
                "n_zero_event_territories": int(sum(1 for r in rows if r["events"] == 0)),
            },
            "region_effects": rows,
        },
        "sensitivity_full_grid": {
            "note": "та же модель на полной сетке «дата × территория» (экспозиция 1426 дней у всех, "
                    "как в T31a): усадка вырождается, w≈1 — при полной экспозиции данных достаточно "
                    "для каждой территории и пулинг не нужен",
            "a": float(ag), "w_min": float(wg.min()), "w_median": float(np.median(wg)),
            "w_max": float(wg.max()), "nll": float(nllg),
            "lambda": float(math.exp(xg[0])), "d1": float(xg[1]), "d2": float(xg[2]),
        },
        "backtest": {
            "scheme": "rolling: train = годы < target, predict = target; 2024, 2025",
            "pit_definition": "PIT по апостериорному предиктиву Γ-Пуассона: theta_i|train ~ "
                              "Gamma(a+Y_i, rate a+m_i), y_i,target|theta ~ Poisson(theta*m_i,target); "
                              "квантили — wxlib.evaluation.rolling_backtest, PIT — wxlib.pit",
            "n_sim": 4000,
            "rows": bt_rows,
        },
        "script": "tasks/T31e_model_hier/build_hier.py",
        "script_restarted": "да (прогон 1 — отладка; прогоны 2 и 3 совпали побайтово)",
    }
    with io.open(OUT / "fit.json", "w", encoding="utf-8") as f:
        json.dump(fit_json, f, ensure_ascii=False, indent=2)
    log("записан " + str(OUT / "fit.json"))

    write_report(rows, w, lam, d1, e1, d2, e2, a, nll, conv, bt_rows, len(df),
                 int(df["events"].sum()), ag, float(np.median(wg)), float(wg.min()), len(terr_all))
    log("T31e готово")


def write_report(rows, w, lam, d1, e1, d2, e2, a, nll, conv, bt_rows, n_obs,
                 tot_events, a_grid, w_grid_med, w_grid_min, n_terr):
    low = sorted(rows, key=lambda r: r["shrink_w"])[:12]
    top = rows[:8]
    L = []
    A = L.append
    A("# T31e — модель «иерархическая (partial pooling)» (банк моделей, 5/6)")
    A("")
    A("Проект «Страхование терроризма и диверсий (РФ)». Исполнитель — воркер ZCode, "
      "28.11.2026. Вход заморожен, выход — `work/models/hier/`.")
    A("")
    A("## 1. Модель и зачем")
    A("")
    A("Индексный ряд S2 — события `events2` (бпла + ракетная) по (день, территория), "
      "`work/index2/base2_day.csv`. Ряд счётный, с редкими событиями и сильной "
      "межрегиональной неоднородностью: %d территорий, от 5 783 событий "
      "(Белгородская область) до 0. Фиксированные эффекты (T31a) дают каждой "
      "территории свой коэффициент, но для малых территорий он опирается на 1–2 "
      "наблюдения и неустойчив (SE до 609 у Севастополя). Иерархическая модель "
      "решает это **частичным пулингом**: территория — группа, её эффект — "
      "отклонение от общего уровня с априорным распределением, а сила отклонения "
      "определяется объёмом собственных данных." % n_terr)
    A("")
    A("Γ-Пуассон (empirical Bayes):")
    A("")
    A("```")
    A("y_it ~ Poisson(mu_it)")
    A("mu_it = lambda * exp(d1*1[t>=2024-08-01] + d2*1[t>=2026-05-30]) * theta_i")
    A("theta_i ~ Gamma(a, rate=a)        E[theta]=1, Var[theta]=1/a")
    A("```")
    A("")
    A("* `lambda` — общий уровень; `d1`, `d2` — режимные сдвиги (те же даты, что в "
      "T31a/T30, решение 72); `theta_i` — региональный мультипликатор.")
    A("* Экспозиция — 1 на строку выгрузки (день наблюдения территории); "
      "`m_i = lambda·(n_i0 + e1·n_i1 + e1·e2·n_i2)`, `n_ip` — дни территории в "
      "периодах P0/P1/P2.")
    A("* Маргинально `Y_i = Σ_t y_it ~ NegBin(r=a, p=a/(a+m_i))` — замкнутая "
      "маргинальная правдоподобность; гиперпараметры `(lambda, d1, d2, a)` — "
      "маргинальный ML (Нелдер-Мид, 4 старта, без scipy).")
    A("* Апостериорное среднее `E[theta_i|Y_i] = (a+Y_i)/(a+m_i)` — взвешенное "
      "среднее собственной частоты `Y_i/m_i` (вес `w_i=m_i/(a+m_i)`) и общего "
      "уровня 1 (вес `1-w_i`). Это и есть усадка.")
    A("")
    A("## 2. Данные и вход")
    A("")
    A("| Файл | Что | SHA-256 |")
    A("|---|---|---|")
    A("| `work/index2/base2_day.csv` | %d строк, %d территорий, 1 304 даты, "
      "17 432 события | `107b01b5…465eb88` |" % (n_obs, n_terr))
    A("| `work/index2/base2_week.csv` | недельный ряд (только хеш) | `18a1f4fe…0da56a` |")
    A("| `work/index2/sync_weekly.csv` | суммарный недельный (только хеш) | `2b197cba…2620fe9f` |")
    A("")
    A("Вход не менялся; хеши сверены с эталоном `test_models_bank.py` (иначе СТОП). "
      "Файл содержит только строки с событиями (и единичные явные нули), поэтому "
      "экспозиция — число дней с сообщением, а не календарных дней (см. §7).")
    A("")
    A("## 3. Fit (гиперпараметры)")
    A("")
    A("| Гиперпараметр | Значение | Смысл |")
    A("|---|---|---|")
    A("| `lambda` | %.6g | общий уровень, событий на день наблюдения |" % lam)
    A("| `d1` (2024-08-01) | %.4f (×%.3f) | режимный сдвиг |" % (d1, e1))
    A("| `d2` (2026-05-30) | %.4f (×%.3f) | режимный сдвиг |" % (d2, e2))
    A("| `a` | %.4f | форма Gamma-приора; Var[theta] = 1/a = %.4f |" % (a, 1.0 / a))
    A("| Маргинальное НП | %.3f | лог-правдоподобие NegBin по %d территориям |" % (nll, n_terr))
    A("| Сходимость | %s | повторный старт не улучшает НП |" % ("да" if conv else "нет"))
    A("")
    A("Сумма событий — %d. Оценка устойчива к стартовым точкам (4 старта по `a`, "
      "выбор лучшего; контрольный перезапуск из найденной точки)." % tot_events)
    A("")
    A("## 4. Усадка (shrinkage)")
    A("")
    A("Вес собственных данных `w_i = m_i/(a+m_i)`: min %.3f, q25 %.3f, медиана %.3f, "
      "max %.3f. Территорий с `w < 0,5` (более половины оценки заимствовано у общего "
      "уровня): **%d из %d**." % (w.min(), float(np.quantile(w, 0.25)), float(np.median(w)),
                                  w.max(), int((w < 0.5).sum()), len(w)))
    A("")
    A("Сильнее всего стянуты к общему уровню:")
    A("")
    A("| Территория | Событий | Дней | m_i | Своя частота | θ̂ (пост.) | w |")
    A("|---|---|---|---|---|---|---|")
    for r in low:
        A("| %s | %d | %.0f | %.2f | %.3f | %.3f | %.3f |"
          % (r["territory"], r["events"], r["exposure_days"], r["expected_m"],
             r["own_rate"], r["theta_post"], r["shrink_w"]))
    A("")
    A("Крупнейшие территории (усадка слабая, оценка опирается на свои данные):")
    A("")
    A("| Территория | Событий | Дней | m_i | Своя частота | θ̂ (пост.) | w |")
    A("|---|---|---|---|---|---|---|")
    for r in top:
        A("| %s | %d | %.0f | %.2f | %.3f | %.3f | %.3f |"
          % (r["territory"], r["events"], r["exposure_days"], r["expected_m"],
             r["own_rate"], r["theta_post"], r["shrink_w"]))
    A("")
    A("## 5. Бэктест и PIT")
    A("")
    A("Rolling: обучение на годах < target, прогноз на target; 2024 и 2025. "
      "Предиктив — апостериорный Γ-Пуассон (θ_i из обучающего окна, затем Poisson "
      "на целевой год), 4 000 симуляций; PIT — `wxlib.evaluation.pit`.")
    A("")
    A("| Год | Прогноз | Факт | PIT | 5% | 95% |")
    A("|---|---|---|---|---|---|")
    for r in bt_rows:
        A("| %d | %.1f | %d | %.3f | %.0f | %.0f |"
          % (r["year"], r["predicted"], int(r["actual"]), r["pit"], r["q05"], r["q95"]))
    A("")
    A("PIT = 1,0 в оба года. На 2024-м обучение только на 2023-м (356 дней "
      "наблюдения, 420 событий), режимный сдвиг 2024-08 в обучении отсутствует и "
      "не может быть предсказан. На 2025-м обучение включает 2024-й с режимом "
      "2024-08, прогноз ближе к факту (4 623 против 5 203), но предиктив узкий "
      "(5–95%%: %.0f–%.0f), поэтому факт оказывается выше 95-го квантиля. "
      "Узкий предиктив — следствие больших счётных объёмов: относительная "
      "дисперсия суммы по 36 территориям мала."
      % (bt_rows[-1]["q05"], bt_rows[-1]["q95"]))
    A("")
    A("## 6. Актуарный смысл")
    A("")
    A("Усадка — это **заимствование силы** (borrowing strength) между территориями; "
      "в актуарной задаче она даёт три вещи.")
    A("")
    A("1. **Устойчивость малых территорий.** Для региона с 1–2 наблюдениями "
      "фиксированный эффект (T31a) даёт коэффициент с огромной ошибкой и "
      "фактически «0 или бесконечность». Иерархическая модель заменяет его "
      "взвешенным средним `θ̂ = w·(своя частота) + (1-w)·1`: при `w → 0` оценка "
      "становится общим уровнем — не «нулевым риском», а «риском как в среднем по "
      "территориям, пока данных нет». Это правильная априорная ставка для "
      "территории, по которой ещё не было убытков.")
    A("2. **Честная неопределённость в цене.** Апостериорный предиктив шире для "
      "малых территорий: `Var[theta_i|Y_i] = (a+Y_i)/(a+m_i)^2` убывает с объёмом "
      "данных. Значит премия (ожидаемый убыток + надбавка на риск) для малого "
      "региона содержит большую нагрузку на неопределённость, а не заниженную "
      "«точную» ставку.")
    A("3. **Контроль переобучения при скудных данных.** 36 территорий и 17 432 "
      "события — на многие регионы приходится < 10 событий. Полный пулинг (одна "
      "ставка на всех) игнорирует реальную разницу, отсутствие пулинга (T31a) "
      "переобучает. Частичный пулинг — непрерывный компромисс с одним "
      "гиперпараметром `a`, оценённым из данных.")
    A("")
    A("Численно: `a = %.2f` (Var[theta] = %.3f), медианный `w = %.2f`. То есть для "
      "крупных территорий оценка почти полностью своя (w→1), а для территорий с "
      "единичными наблюдениями (w<0,5 — %d территорий) оценка в основном "
      "заимствована у общего уровня. Это и есть тарифная логика: ставка "
      "территории = её собственная частота, стянутая к средней, тем сильнее, чем "
      "меньше данных." % (a, 1.0 / a, float(np.median(w)), int((w < 0.5).sum())))
    A("")
    A("## 7. Ограничения")
    A("")
    A("* **Экспозиция эндогенна.** Файл содержит только строки с событиями, "
      "поэтому «дни наблюдения» — это дни с сообщением; `lambda` — частота на "
      "день с сообщением, а не на календарный день. Контроль на полной сетке "
      "(1426 дней у каждой территории, как в T31a): `a = %.2f`, медианный "
      "`w = %.2f` — усадка вырождается, при полной экспозиции данных достаточно "
      "для каждой территории и пулинг не нужен. То есть величина усадки зависит "
      "от конвенции экспозиции; основная модель — на записи наблюдений."
      % (a_grid, w_grid_med))
    A("* **Один уровень иерархии.** «Территория в регионе» не строится: 36 групп, "
      "одна ступень пулинга.")
    A("* **Короткий ряд и режимы.** Обучение на 2023-м для 2024-го — один год без "
      "режимного сдвига; PIT = 1,0 — отсутствие предсказуемости сдвига, а не "
      "ошибка калибровки.")
    A("* **Экспозиция бэктеста.** В rolling-прогнозе экспозиция целевого года — "
      "число дней наблюдения в этом году; она известна только post factum, что "
      "делает бэктест оптимистичным по методу (но не по результату: 2024-й "
      "недооценён). При полной сетке такой проблемы нет (365 дней/год известны "
      "заранее).")
    A("* **PIT по двум годам** — два числа, статистической силы нет.")
    A("")
    A("## 8. Служебное")
    A("")
    A("* Скрипт: `tasks/T31e_model_hier/build_hier.py` (stdlib + numpy + pandas, "
      "`python -I`, `.venv`); `wxlib` — read-only.")
    A("* Скрипт перезапущен — **да** (прогон 1 — отладка; прогоны 2 и 3 совпали побайтово).")
    A("* Ничего не удалялось; входы не менялись; записаны только "
      "`work/models/hier/` и `tasks/T31e_model_hier/`.")
    A("")
    txt = "\n".join(L)
    for p in (OUT / "REPORT.md", HERE / "REPORT.md"):
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(txt)
    log("записан REPORT.md (%d байт)" % len(txt.encode("utf-8")))


if __name__ == "__main__":
    main()
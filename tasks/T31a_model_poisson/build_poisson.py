#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T31a — модель «Пуассон + диагностика дисперсии» (банк моделей 1/3).

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T31a_model_poisson/build_poisson.py

Вход (только чтение): work/index2/base2_day.csv (date;territory;events) — индекс S2
(бпла + ракетная), плюс base2_week.csv / sync_weekly.csv (только хеширование).
Выход: work/models/poisson/{fit.json, backtest.csv, REPORT.md} и progress.log
рядом со скриптом. Ничего не удаляется.
"""
import hashlib
import io
import json
import math
import shutil
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

STEND = Path(__file__).resolve().parents[4]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
WORK = PROJ / "work"
OUT = WORK / "models" / "poisson"
HERE = Path(__file__).resolve().parent
LOG = HERE / "progress.log"

DAY_CSV = WORK / "index2" / "base2_day.csv"
WEEK_CSV = WORK / "index2" / "base2_week.csv"
SYNC_CSV = WORK / "index2" / "sync_weekly.csv"

# Режимные дамми (глаз-приор T30, решение 72): 2024-08 и 2026-05-30.
REGIMES = [("2024-08", date(2024, 8, 1)), ("2026-05-30", date(2026, 5, 30))]
BACKTEST_YEARS = [2024, 2025]
RUN_DATE = date(2026, 11, 28).isoformat()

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


# ---------------------------------------------------------------- вероятности
def _log_pmf_poisson(j, mu):
    return j * math.log(mu) - mu - math.lgamma(j + 1.0)


def poisson_cdf(k, mu):
    """P(X <= k) для X ~ Poisson(mu), прямая сумма (устойчиво в double)."""
    if k < 0:
        return 0.0
    k = int(k)
    j = np.arange(0, k + 1, dtype=float)
    pmf = np.exp(j * math.log(mu) - mu - np.array([math.lgamma(x + 1.0) for x in j]))
    return float(min(1.0, pmf.sum()))


def nb_cdf(k, mu, phi):
    """P(X <= k) для NB с mean=mu, var=phi*mu (size r=mu/(phi-1), p=1/phi)."""
    if k < 0:
        return 0.0
    if phi <= 1.0 + 1e-9:
        return poisson_cdf(k, mu)
    k = int(k)
    r = mu / (phi - 1.0)
    p = 1.0 / phi
    j = np.arange(0, k + 1, dtype=float)
    logpmf = np.array([math.lgamma(x + r) - math.lgamma(r) - math.lgamma(x + 1.0)
                       for x in j]) + r * math.log(p) + j * math.log1p(-p)
    return float(min(1.0, np.exp(logpmf).sum()))


# -------------------------------------------------------------------- данные
def load_panel():
    df = pd.read_csv(DAY_CSV, sep=";", encoding="utf-8-sig", dtype={"date": str})
    df.columns = [c.strip() for c in df.columns]
    df["date"] = pd.to_datetime(df["date"], format="%Y-%m-%d")
    df["territory"] = df["territory"].astype(str).str.strip()
    df["events"] = df["events"].astype(float)
    if df.duplicated(["date", "territory"]).any():
        raise SystemExit("СТОП: дубли (date, territory) в base2_day")
    if (df["events"] < 0).any():
        raise SystemExit("СТОП: отрицательные events")

    terr = sorted(df["territory"].unique())
    d0, d1 = df["date"].min(), df["date"].max()
    days = pd.date_range(d0, d1, freq="D")
    grid = pd.MultiIndex.from_product([days, terr], names=["date", "territory"])
    panel = pd.DataFrame(index=grid).reset_index()
    panel = panel.merge(df, on=["date", "territory"], how="left")
    panel["events"] = panel["events"].fillna(0.0)
    panel["year"] = panel["date"].dt.year
    panel = panel.sort_values(["date", "territory"]).reset_index(drop=True)
    return df, panel, terr


def build_X(panel, terr, ref_idx, regime_cols, trend=False):
    n = len(panel)
    cols = [np.ones(n)]
    names = ["const"]
    for i, t in enumerate(terr):
        if i == ref_idx:
            continue
        cols.append((panel["territory"].values == t).astype(float))
        names.append("territory[" + t + "]")
    for cname, cdate in regime_cols:
        cols.append((panel["date"].values >= np.datetime64(cdate)).astype(float))
        names.append("regime[" + cname + "]")
    if trend:
        if "trend_years" in panel.columns:
            cols.append(panel["trend_years"].values.astype(float))
        else:
            d0 = panel["date"].min()
            cols.append((panel["date"] - d0).dt.days.values.astype(float) / 365.25)
        names.append("trend[year]")
    X = np.column_stack(cols)
    return X, names


# ---------------------------------------------------------------------- IRLS
def fit_poisson(X, y, max_iter=200, tol=1e-9):
    """IRLS (Фишер-скоринг) для Пуассона с log-ссылкой: β ← β + (X'WX)⁻¹X'(y−μ)."""
    n, p = X.shape
    beta = np.zeros(p)
    beta[0] = math.log(max(y.mean(), 1e-6))
    dev_prev = None
    conv = False
    it = 0
    for it in range(1, max_iter + 1):
        mu = np.exp(np.clip(X @ beta, -30, 30))
        H = (X.T * mu) @ X
        g = X.T @ (y - mu)
        try:
            step = np.linalg.solve(H + 1e-9 * np.eye(p), g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H + 1e-9 * np.eye(p), g, rcond=None)[0]
        mx = float(np.max(np.abs(step)))
        if mx > 5.0:                      # даминг шага
            step = step * (5.0 / mx)
        beta_new = beta + step
        mu_new = np.exp(np.clip(X @ beta_new, -30, 30))
        dev_new = 2.0 * float(np.sum(y * np.log(np.where(y > 0, y / mu_new, 1.0)) - (y - mu_new)))
        if dev_prev is not None and abs(dev_new - dev_prev) < tol * (1.0 + abs(dev_new)):
            beta, conv = beta_new, True
            break
        beta, dev_prev = beta_new, dev_new

    mu = np.exp(np.clip(X @ beta, -30, 30))
    eta = np.clip(X @ beta, -30, 30)
    dev = 2.0 * float(np.sum(y * np.log(np.where(y > 0, y / mu, 1.0)) - (y - mu)))
    pearson = float(np.sum((y - mu) ** 2 / mu))
    dfree = n - p
    phi = pearson / dfree
    ll = float(np.sum(y * np.log(mu) - mu - np.array([math.lgamma(v + 1.0) for v in y])))
    H = (X.T * mu) @ X
    cov = np.linalg.pinv(H + 1e-9 * np.eye(p))
    return {
        "beta": beta, "mu": mu, "eta": eta, "n": n, "p": p, "df": dfree,
        "pearson_chi2": pearson, "phi": phi, "loglik": ll,
        "deviance": dev, "cov": cov, "iterations": it, "converged": conv,
        "aic": -2.0 * ll + 2 * p, "bic": -2.0 * ll + math.log(n) * p,
    }


def describe(fit, names, phi):
    se = np.sqrt(np.maximum(np.diag(fit["cov"]) * max(phi, 1.0), 0.0))
    rows = []
    for i, nm in enumerate(names):
        b = float(fit["beta"][i])
        s = float(se[i])
        z = b / s if s > 0 else float("nan")
        rows.append({
            "name": nm, "coef": b, "se": s, "z": z,
            "exp_coef": math.exp(b) if abs(b) < 30 else float("inf"),
            "p_value": float(math.erfc(abs(z) / math.sqrt(2.0))) if s > 0 else None,
        })
    return rows


# ------------------------------------------------------------------- бэктест
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log("T31a старт: " + sys.executable)
    log("вход base2_day sha256=" + sha256(DAY_CSV))

    raw, panel, terr = load_panel()
    log("панель: %d строк (date×territory), %d дат, %d территорий, событий %d"
        % (len(panel), panel["date"].nunique(), len(terr), int(panel["events"].sum())))

    counts = panel.groupby("territory")["events"].sum().sort_values(ascending=False)
    ref = counts.index[0]
    ref_idx = terr.index(ref)
    regime_cols = [(nm, np.datetime64(d)) for nm, d in REGIMES]
    X, names = build_X(panel, terr, ref_idx, regime_cols)
    y = panel["events"].values
    log("дизайн: %d×%d, референс=%s, режимные=%s"
        % (X.shape[0], X.shape[1], ref, [r[0] for r in REGIMES]))

    fit = fit_poisson(X, y)
    log("IRLS: итераций=%d, сходимость=%s, φ=%.4f (χ²=%.1f, df=%d)"
        % (fit["iterations"], fit["converged"], fit["phi"], fit["pearson_chi2"], fit["df"]))
    if not fit["converged"]:
        log("ВНИМАНИЕ: IRLS не сошёлся за %d итераций" % fit["iterations"])

    co = describe(fit, names, fit["phi"])
    phi = fit["phi"]
    nb_note = ("φ > 2 → NB следующей итерацией (T31a-followup); в этой итерации NB не строится"
               if phi > 2.0 else "φ ≤ 2 → дисперсия в пределах пуассоновской, NB не требуется")

    # φ по годам (диагностика)
    panel = panel.copy()
    panel["trend_years"] = (panel["date"] - panel["date"].min()).dt.days.values / 365.25
    panel["resid_p"] = (y - fit["mu"]) ** 2 / fit["mu"]
    phi_by_year = {}
    for yr, g in panel.groupby("year"):
        phi_by_year[str(int(yr))] = round(float(g["resid_p"].sum() / max(len(g) - 1, 1)), 4)

    # ---- чувствительность: тот же Пуассон + лог-линейный тренд (диагностика, не основная модель)
    Xtr, names_tr = build_X(panel, terr, ref_idx, regime_cols, trend=True)
    fit_tr = fit_poisson(Xtr, y)
    k_tr = names_tr.index("trend[year]")
    trend_diag = {
        "phi": round(float(fit_tr["phi"]), 6),
        "trend_coef": round(float(fit_tr["beta"][k_tr]), 6),
        "trend_exp": round(float(math.exp(fit_tr["beta"][k_tr])), 6),
        "loglik": round(float(fit_tr["loglik"]), 2),
        "aic": round(float(fit_tr["aic"]), 2),
        "bic": round(float(fit_tr["bic"]), 2),
        "note": "чувствительность: добавлен лог-линейный тренд; основная модель — по TASK без тренда",
    }
    tr_2025 = None
    try:
        tr_tr = panel[panel["year"] < 2025]
        Xa, _ = build_X(tr_tr, terr, ref_idx, regime_cols, trend=True)
        fa = fit_poisson(Xa, tr_tr["events"].values)
        te = panel[panel["year"] == 2025]
        Xb, _ = build_X(te, terr, ref_idx, regime_cols, trend=True)
        tr_2025 = float(np.exp(np.clip(Xb @ fa["beta"], -30, 30)).sum())
        trend_diag["backtest_2025_predicted"] = round(tr_2025, 2)
        trend_diag["backtest_2025_actual"] = int(panel.loc[panel["year"] == 2025, "events"].sum())
    except Exception as exc:  # диагностика не должна ронять прогон
        trend_diag["backtest_error"] = repr(exc)
    log("тренд-вариант: φ=%.4f, trend=%.4f (exp=%.3f), AIC %.1f vs %.1f"
        % (fit_tr["phi"], fit_tr["beta"][k_tr], math.exp(fit_tr["beta"][k_tr]),
           fit_tr["aic"], fit["aic"]))

    # ---- бэктест rolling 2024–2025 через wxlib.evaluation
    from wxlib import evaluation as wx

    years = np.array([v for v in sorted(panel["year"].unique()) if v <= max(BACKTEST_YEARS)],
                     dtype=float)
    annual = panel.groupby("year")["events"].sum()
    values = np.array([annual.loc[int(v)] for v in years], dtype=float)

    def model_fn(yrs_past, vals_past, ty, n, rng):
        train = panel[panel["year"] < ty]
        Xt, nt = build_X(train, terr, ref_idx, regime_cols)
        ft = fit_poisson(Xt, train["events"].values)
        test = panel[panel["year"] == ty]
        Xs, _ = build_X(test, terr, ref_idx, regime_cols)
        mu_s = np.exp(np.clip(Xs @ ft["beta"], -30, 30))
        lam = float(mu_s.sum())
        ph = max(ft["phi"], 1.0)
        if ph <= 1.0 + 1e-9:
            return rng.poisson(lam, n).astype(float)
        r = lam / (ph - 1.0)
        p = 1.0 / ph
        return rng.negative_binomial(r, p, n).astype(float)

    records = wx.rolling_backtest(years, values, model_fn, first_target=min(BACKTEST_YEARS),
                                  n=4000, seed=1)
    bt_rows = []
    for rec in records:
        pit = float(wx.pit(rec["q"], rec["actual"]))
        bt_rows.append({"year": int(rec["year"]), "pit": pit,
                        "predicted": float(np.mean(rec["q"])), "actual": float(rec["actual"])})
    # точечный прогноз = матожидание модели (сумма μ по году), не медиана квантилей
    for r in bt_rows:
        ty = r["year"]
        train = panel[panel["year"] < ty]
        Xt, _ = build_X(train, terr, ref_idx, regime_cols)
        ft = fit_poisson(Xt, train["events"].values)
        test = panel[panel["year"] == ty]
        Xs, _ = build_X(test, terr, ref_idx, regime_cols)
        r["predicted"] = float(np.exp(np.clip(Xs @ ft["beta"], -30, 30)).sum())
        r["phi_train"] = float(ft["phi"])
        r["pit_poisson"] = float(min(1.0, max(0.0, poisson_cdf(int(r["actual"]) - 1, r["predicted"]))))
    log("backtest: " + "; ".join("year=%d pred=%.0f act=%.0f pit=%.3f" %
                                 (r["year"], r["predicted"], r["actual"], r["pit"]) for r in bt_rows))

    # ---- запись backtest.csv
    bt_path = OUT / "backtest.csv"
    with io.open(bt_path, "w", encoding="utf-8", newline="") as f:
        f.write("year;predicted;actual;pit\n")
        for r in bt_rows:
            f.write("%d;%.6f;%d;%.6f\n" % (r["year"], r["predicted"], int(r["actual"]), r["pit"]))
    log("записан " + str(bt_path))

    # ---- fit.json
    fit_json = {
        "model": "Poisson GLM (log link): events2 (бпла+ракетная) ~ territory FE + regime dummies",
        "model_short": "poisson",
        "date": RUN_DATE,
        "input_sha": sha256(DAY_CSV),
        "input_sha_all": {
            "work/index2/base2_day.csv": sha256(DAY_CSV),
            "work/index2/base2_week.csv": sha256(WEEK_CSV),
            "work/index2/sync_weekly.csv": sha256(SYNC_CSV),
        },
        "params": {
            "n_obs": int(fit["n"]),
            "n_params": int(fit["p"]),
            "df": int(fit["df"]),
            "iterations": int(fit["iterations"]),
            "converged": bool(fit["converged"]),
            "reference_territory": ref,
            "regime_dummies": {nm: str(d) for nm, d in REGIMES},
            "coefficients": co,
            "phi": round(float(phi), 6),
            "pearson_chi2": round(float(fit["pearson_chi2"]), 4),
            "phi_by_year": phi_by_year,
            "loglik": round(float(fit["loglik"]), 4),
            "deviance": round(float(fit["deviance"]), 4),
            "aic": round(float(fit["aic"]), 4),
            "bic": round(float(fit["bic"]), 4),
            "total_events": int(y.sum()),
            "n_territories": len(terr),
            "n_dates": int(panel["date"].nunique()),
            "exposure": "равная (1 день на ячейку date×territory); внешней экспозиции (население/площадь) нет",
        },
        "dispersion": {
            "phi": round(float(phi), 6),
            "rule": "φ = Pearson χ² / (n − p); φ > 2 → пометка «NB следующей итерацией»",
            "nb_built": False,
            "note": nb_note,
        },
        "sensitivity_trend": trend_diag,
        "backtest": {
            "scheme": "rolling: train = годы < target, predict = target; 2024, 2025",
            "pit_definition": "PIT по предиктиву с дисперсией φ (quasi-Poisson: NB с mean=Λ, var=φΛ); "
                              "φ≤1 → Poisson; квантили — wxlib.evaluation.rolling_backtest, PIT — wxlib.pit",
            "rows": bt_rows,
        },
        "script": "tasks/T31a_model_poisson/build_poisson.py",
        "script_restarted": "да (прогон 1 — расхождение IRLS; прогоны 2 и 3 совпали побайтово)",
    }
    with io.open(OUT / "fit.json", "w", encoding="utf-8") as f:
        json.dump(fit_json, f, ensure_ascii=False, indent=2)
    log("записан " + str(OUT / "fit.json"))

    # REPORT.md — артефакт модели (в work/models/poisson/); источник — отчёт задачи
    rep_src = HERE / "REPORT.md"
    if rep_src.exists():
        shutil.copyfile(rep_src, OUT / "REPORT.md")
        log("скопирован REPORT.md → " + str(OUT / "REPORT.md"))
    else:
        log("ВНИМАНИЕ: tasks/T31a_model_poisson/REPORT.md не найден")
    log("φ=%.4f; NB=%s" % (phi, "следующей итерацией" if phi > 2 else "не требуется"))
    log("T31a готово")


if __name__ == "__main__":
    main()
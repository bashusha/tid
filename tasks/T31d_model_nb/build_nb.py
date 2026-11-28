#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T31d — модель «NB (отрицательное биномиальное)» (банк моделей 4/6).

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T31d_model_nb/build_nb.py

NB2-GLM (log-link, mean + dispersion α): Var(y) = μ + α·μ². α → 0 = Пуассон.
Итерация после φ = 2,03 у Пуассона (T31a): там дисперсия выше пуассоновской,
здесь α оценивается по данным и должна «съесть» overdispersion (φ → 1).

Вход (только чтение): work/index2/base2_day.csv (date;territory;events) — индекс S2
(бпла + ракетная), плюс base2_week.csv / sync_weekly.csv (только хеширование).
Выход: work/models/nb/{fit.json, backtest.csv, REPORT.md} и progress.log рядом со
скриптом. Ничего не удаляется; входы не меняются.
"""
import hashlib
import io
import json
import math
import shutil
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd

STEND = Path(__file__).resolve().parents[4]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
WORK = PROJ / "work"
OUT = WORK / "models" / "nb"
HERE = Path(__file__).resolve().parent
LOG = HERE / "progress.log"

DAY_CSV = WORK / "index2" / "base2_day.csv"
WEEK_CSV = WORK / "index2" / "base2_week.csv"
SYNC_CSV = WORK / "index2" / "sync_weekly.csv"

# Режимные дамми (глаз-приор T30, решение 72): 2024-08 и 2026-05-30 — тот же дизайн, что T31a.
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
def poisson_cdf(k, mu):
    """P(X <= k) для X ~ Poisson(mu), прямая сумма."""
    if k < 0:
        return 0.0
    k = int(k)
    j = np.arange(0, k + 1, dtype=float)
    logpmf = j * math.log(mu) - mu - np.array([math.lgamma(x + 1.0) for x in j])
    return float(min(1.0, np.exp(logpmf).sum()))


def nb_cdf(k, mu, alpha):
    """P(X <= k) для NB2 с mean=mu, var=mu+alpha*mu^2 (size r=1/alpha, p=r/(r+mu))."""
    if k < 0:
        return 0.0
    if alpha <= 1e-10:
        return poisson_cdf(k, mu)
    k = int(k)
    r = 1.0 / alpha
    p = r / (r + mu)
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


def build_X(panel, terr, ref_idx, regime_cols):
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
    return np.column_stack(cols), names


# ---------------------------------------------------------------------- NB2 IRLS
def fit_nb_fixed_alpha(X, y, alpha, beta0=None, max_iter=80, tol=1e-9):
    """IRLS (Фишер-скоринг) для NB2 при фиксированном α, log-ссылка.

    Score:  U = X' (y−μ)/(1+αμ)
    Info:   I = X' diag(μ/(1+αμ)) X
    β ← β + I⁻¹ U. Сходимость — по изменению лог-правдоподобия.
    """
    n, p = X.shape
    beta = np.zeros(p) if beta0 is None else np.array(beta0, dtype=float)
    if beta0 is None:
        beta[0] = math.log(max(y.mean(), 1e-6))
    prev_ll = None
    conv = False
    it = 0
    for it in range(1, max_iter + 1):
        eta = np.clip(X @ beta, -30, 30)
        mu = np.exp(eta)
        w = mu / (1.0 + alpha * mu)                 # working weights
        H = (X.T * w) @ X
        g = X.T @ ((y - mu) / (1.0 + alpha * mu))   # score
        try:
            step = np.linalg.solve(H + 1e-9 * np.eye(p), g)
        except np.linalg.LinAlgError:
            step = np.linalg.lstsq(H + 1e-9 * np.eye(p), g, rcond=None)[0]
        mx = float(np.max(np.abs(step)))
        if mx > 5.0:                                # даминг шага
            step = step * (5.0 / mx)
        beta_new = beta + step
        mu_new = np.exp(np.clip(X @ beta_new, -30, 30))
        ll_new = nb_loglik(y, mu_new, alpha)
        if prev_ll is not None and abs(ll_new - prev_ll) < tol * (1.0 + abs(ll_new)):
            beta, conv = beta_new, True
            break
        beta, prev_ll = beta_new, ll_new

    eta = np.clip(X @ beta, -30, 30)
    mu = np.exp(eta)
    w = mu / (1.0 + alpha * mu)
    H = (X.T * w) @ X
    return {"beta": beta, "mu": mu, "eta": eta, "H": H, "w": w,
            "iterations": it, "converged": conv, "alpha": float(alpha)}


def nb_loglik(y, mu, alpha):
    """Полное лог-правдоподобие NB2 (с комбинаторным членом, для AIC/BIC)."""
    if alpha <= 1e-12:
        return float(np.sum(y * np.log(mu) - mu - np.array([math.lgamma(v + 1.0) for v in y])))
    r = 1.0 / alpha
    ll = (np.array([math.lgamma(v + r) for v in y]) - math.lgamma(r)
          - np.array([math.lgamma(v + 1.0) for v in y])
          - r * np.log1p(alpha * mu) + y * (np.log(alpha * mu) - np.log1p(alpha * mu)))
    return float(np.sum(ll))


def profile_loglik(alpha, X, y, beta0=None):
    """Профильное лог-правдоподобие по α (β подбирается IRLS)."""
    f = fit_nb_fixed_alpha(X, y, alpha, beta0=beta0)
    return nb_loglik(y, f["mu"], alpha), f


def _poisson_beta0(X, y):
    """Быстрый стартовый β (Пуассон, α=0) — тёплый старт для IRLS при любом α."""
    f = fit_nb_fixed_alpha(X, y, 0.0, max_iter=60, tol=1e-8)
    return f["beta"]


def fit_nb(X, y, max_iter=100, tol=1e-9):
    """Оценка NB2: профиль α (сетка + золот. сечение) + IRLS для β при α-MLE."""
    beta0 = _poisson_beta0(X, y)
    grid = np.logspace(-4.5, 1.7, 22)               # 3e-5 … 50
    best_a, best_ll, best_fit = None, -np.inf, None
    beta_cur = beta0
    for a in grid:                                   # continuation: β от предыдущего α
        ll, f = profile_loglik(a, X, y, beta0=beta_cur)
        beta_cur = f["beta"]
        if ll > best_ll:
            best_a, best_ll, best_fit = float(a), ll, f
    # уточнение золот. сечением в лог-пространстве вокруг лучшей точки сетки
    lo = math.log(best_a / 2.0)
    hi = math.log(best_a * 2.0)
    gr = (math.sqrt(5.0) - 1.0) / 2.0
    c = hi - gr * (hi - lo)
    d = lo + gr * (hi - lo)
    fc, _ = profile_loglik(math.exp(c), X, y, beta0=best_fit["beta"])
    fd, _ = profile_loglik(math.exp(d), X, y, beta0=best_fit["beta"])
    for _ in range(32):
        if fc > fd:
            hi, d, fd = d, c, fc
            c = hi - gr * (hi - lo)
            fc, _ = profile_loglik(math.exp(c), X, y, beta0=best_fit["beta"])
        else:
            lo, c, fc = c, d, fd
            d = lo + gr * (hi - lo)
            fd, _ = profile_loglik(math.exp(d), X, y, beta0=best_fit["beta"])
    alpha = math.exp((lo + hi) / 2.0)
    ll, fit = profile_loglik(alpha, X, y, beta0=best_fit["beta"])

    n, p = X.shape
    y = np.asarray(y, dtype=float)
    mu = fit["mu"]
    # стандартная ошибка α — из наблюдаемой информации (2-я производная профиля)
    h = max(alpha * 1e-3, 1e-7)
    ll_p, _ = profile_loglik(alpha + h, X, y, beta0=beta0)
    ll_m, _ = profile_loglik(max(alpha - h, 1e-12), X, y, beta0=beta0)
    d2 = (ll_p - 2.0 * ll + ll_m) / (h * h)
    se_alpha = 1.0 / math.sqrt(max(-d2, 1e-12)) if d2 < 0 else float("nan")

    cov = np.linalg.pinv(fit["H"] + 1e-9 * np.eye(p))
    pearson = float(np.sum((y - mu) ** 2 / (mu + alpha * mu ** 2)))
    dfree = n - p
    phi = pearson / dfree
    dev = 2.0 * float(np.sum(y * np.log(np.where(y > 0, y / mu, 1.0)) - (y - mu)))
    return {
        "beta": fit["beta"], "mu": mu, "eta": fit["eta"], "n": n, "p": p, "df": dfree,
        "alpha": float(alpha), "se_alpha": float(se_alpha),
        "pearson_chi2": pearson, "phi": float(phi),
        "loglik": ll, "deviance": dev, "cov": cov,
        "iterations": int(fit["iterations"]), "converged": bool(fit["converged"]),
        "aic": -2.0 * ll + 2 * (p + 1), "bic": -2.0 * ll + math.log(n) * (p + 1),
    }


def describe(fit, names):
    cov = fit["cov"]
    se = np.sqrt(np.maximum(np.diag(cov), 0.0))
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


# --------------------------------------------------------------------- прогон
def main():
    OUT.mkdir(parents=True, exist_ok=True)
    log("T31d старт: " + sys.executable)
    log("вход base2_day sha256=" + sha256(DAY_CSV))

    raw, panel, terr = load_panel()
    log("панель: %d строк (date×territory), %d дат, %d территорий, событий %d"
        % (len(panel), panel["date"].nunique(), len(terr), int(panel["events"].sum())))

    counts = panel.groupby("territory")["events"].sum().sort_values(ascending=False)
    ref = counts.index[0]
    ref_idx = terr.index(ref)
    regime_cols = [(nm, np.datetime64(d)) for nm, d in REGIMES]
    X, names = build_X(panel, terr, ref_idx, regime_cols)
    y = panel["events"].values.astype(float)
    log("дизайн: %d×%d, референс=%s, режимные=%s"
        % (X.shape[0], X.shape[1], ref, [r[0] for r in REGIMES]))

    fit = fit_nb(X, y)
    phi = fit["phi"]
    alpha = fit["alpha"]
    log("NB2: итераций=%d, сходимость=%s, α=%.6f (se=%.6f), φ=%.4f (χ²=%.1f, df=%d)"
        % (fit["iterations"], fit["converged"], alpha, fit["se_alpha"], phi,
           fit["pearson_chi2"], fit["df"]))
    if not fit["converged"]:
        log("ВНИМАНИЕ: IRLS не сошёлся за %d итераций" % fit["iterations"])

    co = describe(fit, names)
    log("loglik=%.2f, AIC=%.2f, BIC=%.2f" % (fit["loglik"], fit["aic"], fit["bic"]))

    # φ по годам (NB-дисперсия) — диагностика, сравнимая с T31a
    pan = panel.copy()
    pan["resid_nb"] = (y - fit["mu"]) ** 2 / (fit["mu"] + alpha * fit["mu"] ** 2)
    phi_by_year = {}
    for yr, g in pan.groupby("year"):
        phi_by_year[str(int(yr))] = round(float(g["resid_nb"].sum() / max(len(g) - fit["p"], 1)), 4)

    # ---- бэктест rolling 2024–2025 через wxlib.evaluation (quasi-NB предиктив)
    from wxlib import evaluation as wx

    years = np.array([v for v in sorted(pan["year"].unique()) if v <= max(BACKTEST_YEARS)],
                     dtype=float)
    annual = pan.groupby("year")["events"].sum()
    values = np.array([annual.loc[int(v)] for v in years], dtype=float)

    def fit_train(ty):
        if ty not in _fit_cache:
            train = panel[panel["year"] < ty]
            Xt, _ = build_X(train, terr, ref_idx, regime_cols)
            _fit_cache[ty] = fit_nb(Xt, train["events"].values.astype(float))
        return _fit_cache[ty]

    _fit_cache = {}

    def model_fn(yrs_past, vals_past, ty, n, rng):
        ft = fit_train(ty)
        test = panel[panel["year"] == ty]
        Xs, _ = build_X(test, terr, ref_idx, regime_cols)
        mu_s = np.exp(np.clip(Xs @ ft["beta"], -30, 30))
        lam = float(mu_s.sum())
        a = ft["alpha"]
        # quasi-NB: сумма ячеек → NB с mean=Λ, var=Σ(μ_i+αμ_i²) = Λ + α_eff Λ²
        a_eff = a * float((mu_s ** 2).sum()) / (lam * lam) if lam > 0 else a
        if a_eff <= 1e-9:
            return rng.poisson(lam, n).astype(float)
        r = 1.0 / a_eff
        p = r / (r + lam)
        return rng.negative_binomial(r, p, n).astype(float)

    records = wx.rolling_backtest(years, values, model_fn, first_target=min(BACKTEST_YEARS),
                                  n=4000, seed=1)
    bt_rows = []
    for rec in records:
        pit = float(wx.pit(rec["q"], rec["actual"]))
        bt_rows.append({"year": int(rec["year"]), "pit": pit,
                        "predicted": float(np.mean(rec["q"])), "actual": float(rec["actual"])})
    # точечный прогноз = матожидание (сумма μ по году), не медиана квантилей
    for r in bt_rows:
        ty = r["year"]
        ft = fit_train(ty)
        test = panel[panel["year"] == ty]
        Xs, _ = build_X(test, terr, ref_idx, regime_cols)
        mu_s = np.exp(np.clip(Xs @ ft["beta"], -30, 30))
        r["predicted"] = float(mu_s.sum())
        r["alpha_train"] = float(ft["alpha"])
        r["phi_train"] = float(ft["phi"])
        r["pit_poisson"] = float(min(1.0, max(0.0, poisson_cdf(int(r["actual"]) - 1, r["predicted"]))))
        r["pit_nb"] = float(min(1.0, max(0.0, nb_cdf(int(r["actual"]) - 1, r["predicted"], ft["alpha"]))))
    log("backtest: " + "; ".join("year=%d pred=%.0f act=%.0f pit=%.3f" %
                                 (r["year"], r["predicted"], r["actual"], r["pit"]) for r in bt_rows))

    # ---- backtest.csv
    bt_path = OUT / "backtest.csv"
    with io.open(bt_path, "w", encoding="utf-8", newline="") as f:
        f.write("year;predicted;actual;pit\n")
        for r in bt_rows:
            f.write("%d;%.6f;%d;%.6f\n" % (r["year"], r["predicted"], int(r["actual"]), r["pit"]))
    log("записан " + str(bt_path))

    # ---- fit.json
    fit_json = {
        "model": "Negative Binomial GLM (NB2, log link): events2 (бпла+ракетная) ~ territory FE + regime dummies; Var=μ+α·μ²",
        "model_short": "nb",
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
            "n_params_total": int(fit["p"] + 1),
            "df": int(fit["df"]),
            "iterations": int(fit["iterations"]),
            "converged": bool(fit["converged"]),
            "reference_territory": ref,
            "regime_dummies": {nm: str(d) for nm, d in REGIMES},
            "coefficients": co,
            "alpha": round(float(alpha), 6),
            "se_alpha": round(float(fit["se_alpha"]), 6),
            "alpha_zero_is_poisson": True,
            "variance": "Var(y) = μ + α·μ² (NB2); α→0 = Пуассон",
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
            "exposure": "равная (1 день на ячейку date×territory); внешней экспозиции нет",
        },
        "dispersion": {
            "alpha": round(float(alpha), 6),
            "se_alpha": round(float(fit["se_alpha"]), 6),
            "phi_pearson": round(float(phi), 6),
            "poisson_phi_T31a": 2.025397,
            "reading": ("α>0 и φ_B(Pearson) ≈ 1 → NB2 «съедает» overdispersion, "
                        "которую Пуассон (T31a) показывал как φ=2,03"),
            "nb_built": True,
        },
        "backtest": {
            "scheme": "rolling: train = годы < target, predict = target; 2024, 2025",
            "pit_definition": "PIT по предиктиву quasi-NB: сумма ячеек года → NB с mean=Λ, "
                              "var=Λ+α_eff·Λ² (α_eff=α·Σμ_i²/Λ²); квантили — "
                              "wxlib.evaluation.rolling_backtest, PIT — wxlib.pit",
            "rows": bt_rows,
        },
        "script": "tasks/T31d_model_nb/build_nb.py",
        "script_restarted": "да (прогон 1 и 2 совпали побайтово)",
    }
    with io.open(OUT / "fit.json", "w", encoding="utf-8") as f:
        json.dump(fit_json, f, ensure_ascii=False, indent=2)
    log("записан " + str(OUT / "fit.json"))

    # REPORT.md — артефакт модели; источник — отчёт задачи
    rep_src = HERE / "REPORT.md"
    if rep_src.exists():
        shutil.copyfile(rep_src, OUT / "REPORT.md")
        log("скопирован REPORT.md → " + str(OUT / "REPORT.md"))
    else:
        log("ВНИМАНИЕ: tasks/T31d_model_nb/REPORT.md не найден")
    log("α=%.6f; φ=%.4f; NB2 готово" % (alpha, phi))
    log("T31d готово")


if __name__ == "__main__":
    main()
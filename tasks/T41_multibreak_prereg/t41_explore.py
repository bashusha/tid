# -*- coding: utf-8 -*-
"""T41.3. Разведочный тест на истории — НЕ подтверждающий.

Регрессия counts(t+h) ~ counts(t) + indicator(t-lag), лаги 1-8 фиксированы.
Основной вид (как в PREREGISTRATION.md): индикатор входит средним недельным
приростом log1p по лагам 1-8 (один коэффициент). Дополнительно — 8 отдельных
лаг-коэффициентов прироста и (для полноты ТЗ) 8 уровневых лагов ACLED с
предупреждением о коллинеарности.

Все строки exploration.csv помечены status=exploratory_not_confirmatory.
Порог X=0.9% из PREREGISTRATION.md здесь только для справки; результат не
является проверкой гипотезы (проверка — на данных после 2026-11-28).

Запуск:
  .venv/Scripts/python.exe -I .../T41_multibreak_prereg/t41_explore.py
"""
import csv
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np

TASKDIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASKDIR))
import t41_lib as L  # noqa: E402

H_LIST = (1, 4)
H_AGG = (1, 2, 4)
LAGS = tuple(range(1, 9))
GROUPS = [list(LAGS)]
NB_BOOT = 200
NB_BOOT_JOINT = 100
SEED = 20261128
LOG = TASKDIR / "progress.log"
STATUS = "exploratory_not_confirmatory"


def log(msg):
    ts = dt.datetime.now().strftime("%H:%M:%S")
    line = "%s %s" % (ts, msg)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def fit_raw(Xraw, Y, ridge_lags=None):
    mu = Xraw.mean(axis=0)
    sd = Xraw.std(axis=0)
    sd[sd < 1e-12] = 1.0
    Xs = np.column_stack([np.ones(len(Y)), (Xraw - mu) / sd])
    beta, alpha = L.fit_nb(Xs, Y, ridge=1e-3, ridge_lags=ridge_lags)
    return {"beta": beta, "alpha": alpha, "mu": mu, "sd": sd, "Xs": Xs}


def nb_ll(fit, Xraw, Y):
    Xs = np.column_stack([np.ones(len(Y)), (Xraw - fit["mu"]) / fit["sd"]])
    eta = np.clip(Xs @ fit["beta"], -20, 20)
    muhat = np.exp(eta)
    return float(np.sum(L.nb_scores_vec(muhat, fit["alpha"], Y, "logscore")))


def coef_se(fit, ridge_lags=None):
    Xs, beta, alpha = fit["Xs"], fit["beta"], fit["alpha"]
    eta = np.clip(Xs @ beta, -20, 20)
    mu = np.exp(eta)
    w = mu / (1.0 + alpha * mu)
    A = Xs.T @ (Xs * w[:, None])
    p = Xs.shape[1]
    if ridge_lags is None:
        pen = 1e-3 * np.eye(p)
        pen[0, 0] = 0.0
    else:
        pen = np.zeros((p, p))
        pen[1, 1] = 1e-3
        for j in range(2, p):
            pen[j, j] = ridge_lags
    cov = np.linalg.inv(A + pen)
    return np.sqrt(np.diag(cov))


def design(y, x, h, lags, transform="diff", groups=None):
    idx, Y, cols = L.design_target(y, x, h, lags, transform, groups)
    return idx, Y, np.column_stack(cols)


def run_spec(y, x, h, lags, transform="diff", groups=None):
    idx, Y, Xraw = design(y, x, h, lags, transform, groups)
    Xbase = Xraw[:, :1].copy()          # тот же набор строк, только log1p(y)
    fb = fit_raw(Xbase, Y)
    fi = fit_raw(Xraw, Y)
    llb = nb_ll(fb, Xbase, Y)
    lli = nb_ll(fi, Xraw, Y)
    lr = 2.0 * (lli - llb)
    df = Xraw.shape[1] - 1
    # бутстрап LR под базовой моделью (Y* ~ NB(mu_b, alpha_b)), те же строки
    rng = np.random.default_rng(SEED)
    rb = 1.0 / fb["alpha"]
    mus = np.exp(np.clip(fb["Xs"] @ fb["beta"], -20, 20))
    B = NB_BOOT if df == 1 else NB_BOOT_JOINT
    cnt = 0
    for _ in range(B):
        Ys = rng.negative_binomial(rb, rb / (rb + mus))
        bs = fit_raw(Xbase, Ys)
        is_ = fit_raw(Xraw, Ys)
        lrs = 2.0 * (nb_ll(is_, Xraw, Ys) - nb_ll(bs, Xbase, Ys))
        if lrs >= lr:
            cnt += 1
    pboot = (1.0 + cnt) / (1.0 + B)
    se = coef_se(fi)
    return {"idx": idx, "Y": Y, "fit": fi, "base": fb, "llb": llb, "lli": lli,
            "lr": lr, "df": df, "p_boot": pboot, "se": se, "n": len(Y), "B": B}


def main():
    log("T41.3 start (exploratory, NOT confirmatory; after registration)")
    labels, y, meta = L.load_sync()
    T = len(y) - 1
    acled = L.indicator_series(labels, L.indicator_map(L.ACLED, "week", "events"))
    energy = L.energy_weekly(labels)
    airports_map = {r["week"]: float(r["starts"]) for r in L.read_semi(L.AIRPORTS)}
    ukr_map = {r["week"]: float(r["messages"]) for r in L.read_semi(L.UKR)}
    airports = L.indicator_series(labels, airports_map)
    ukr = L.indicator_series(labels, ukr_map)
    inds = {"acled": acled, "energy": energy, "airports": airports, "ukr_objects": ukr}
    start = labels.index("2024W001")
    rows = []

    def add(**kw):
        base = {"status": STATUS, "indicator": "", "h": "", "spec": "", "lag": "",
                "coef": "", "se": "", "z": "", "lr": "", "df": "", "p_boot": "",
                "n_train": "", "n_origins": "", "delta_logscore_rel_pct": "",
                "delta_crps_rel_pct": "", "note": ""}
        base.update(kw)
        rows.append(base)

    # 1) in-sample: 8 отдельных лагов прироста + агрегат
    for name, x in inds.items():
        for h in H_LIST:
            try:
                r = run_spec(y, x, h, LAGS, "diff", [[L_] for L_ in LAGS])
            except Exception as e:  # noqa: BLE001
                add(indicator=name, h=h, spec="growth_lags8", note="ошибка: %s" % e)
                continue
            for j, Lg in enumerate(LAGS):
                b = float(r["fit"]["beta"][1 + j])
                se = float(r["se"][1 + j])
                add(indicator=name, h=h, spec="growth_lags8", lag=Lg, coef=round(b, 5),
                    se=round(se, 5), z=round(b / se, 3) if se > 0 else "",
                    lr=round(r["lr"], 3), df=r["df"], p_boot=round(r["p_boot"], 4),
                    n_train=r["n"], note="разведочный; лаги прироста, не уровня")
            add(indicator=name, h=h, spec="growth_lags8_joint", lr=round(r["lr"], 3),
                df=r["df"], p_boot=round(r["p_boot"], 4), n_train=r["n"],
                note="совместный LR, бутстрап %d" % r["B"])
    for name, x in inds.items():
        for h in H_AGG:
            r = run_spec(y, x, h, LAGS, "diff", GROUPS)
            b = float(r["fit"]["beta"][2]); se = float(r["se"][2])
            add(indicator=name, h=h, spec="growth_avg8", lag="1-8", coef=round(b, 5),
                se=round(se, 5), z=round(b / se, 3) if se > 0 else "",
                lr=round(r["lr"], 3), df=r["df"], p_boot=round(r["p_boot"], 4),
                n_train=r["n"], note="основной вид предрегистрации; разведочный")

    # 2) OOS по истории (expanding, шаг 4 нед) для агрегата и 8 лагов прироста
    def oos_delta(name, x, h, lags, transform, groups, spec):
        origins = [o for o in range(start, T - h + 1, 4)]
        dls, dcr, bls, bcr, n = [], [], [], [], 0
        for o in origins:
            mb = L.fit_model(y, x, h, (), o)
            mi = L.fit_model(y, x, h, lags, o, transform=transform, groups=groups)
            if mb is None or mi is None:
                continue
            pb = L.predict(mb, y, x, o, h)
            pi = L.predict(mi, y, x, o, h)
            if pb is None or pi is None:
                continue
            yy = int(y[o + h])
            dls.append(pi.logscore(yy) - pb.logscore(yy))
            dcr.append(pb.crps(yy) - pi.crps(yy))
            bls.append(pb.logscore(yy)); bcr.append(pb.crps(yy))
            n += 1
        if n == 0:
            add(indicator=name, h=h, spec=spec + "_oos", n_origins=0, note="нет пригодных origins")
            return
        add(indicator=name, h=h, spec=spec + "_oos", n_origins=n,
            delta_logscore_rel_pct=round(float(np.mean(dls)) / abs(float(np.mean(bls))) * 100, 2),
            delta_crps_rel_pct=round(float(np.mean(dcr)) / abs(float(np.mean(bcr))) * 100, 2),
            note="expanding origins шаг 4 нед с 2024W001; разведочный")

    for name, x in inds.items():
        for h in H_LIST:
            oos_delta(name, x, h, LAGS, "diff", GROUPS, "growth_avg8")
    oos_delta("acled", acled, 4, LAGS, "diff", [[L_] for L_ in LAGS], "growth_lags8")

    # 3) окно предрегистрации на истории: 26 origins 2026W018..2026W043, ACLED h=4
    o_max = T - 4
    origins26 = list(range(o_max - 25, o_max + 1))
    for spec, lags, groups, tr in (("growth_avg8", LAGS, GROUPS, "diff"),
                                   ("growth_lags8", LAGS, [[L_] for L_ in LAGS], "diff"),
                                   ("level_lags8", LAGS, [[L_] for L_ in LAGS], "level")):
        dls, dcr, bls, bcr, n = [], [], [], [], 0
        for o in origins26:
            mb = L.fit_model(y, acled, 4, (), o)
            mi = L.fit_model(y, acled, 4, lags, o, transform=tr, groups=groups)
            if mb is None or mi is None:
                continue
            pb = L.predict(mb, y, acled, o, 4)
            pi = L.predict(mi, y, acled, o, 4)
            if pb is None or pi is None:
                continue
            yy = int(y[o + 4])
            dls.append(pi.logscore(yy) - pb.logscore(yy))
            dcr.append(pb.crps(yy) - pi.crps(yy))
            bls.append(pb.logscore(yy)); bcr.append(pb.crps(yy))
            n += 1
        add(indicator="acled", h=4, spec=spec + "_preregwindow", n_origins=n,
            delta_logscore_rel_pct=round(float(np.mean(dls)) / abs(np.mean(bls)) * 100, 2),
            delta_crps_rel_pct=round(float(np.mean(dcr)) / abs(np.mean(bcr)) * 100, 2),
            note="26 origins 2026W018..2026W043 (историческая копия окна регистрации); разведочный; "
                 "X=0.9%% для справки, НЕ проверка")

    # 4) буквальная уровневая модель ACLED (ТЗ): коэффициенты и LR, с предупреждением
    r = run_spec(y, acled, 4, LAGS, "level", [[L_] for L_ in LAGS])
    for j, Lg in enumerate(LAGS):
        b = float(r["fit"]["beta"][1 + j]); se = float(r["se"][1 + j])
        add(indicator="acled", h=4, spec="level_lags8", lag=Lg, coef=round(b, 5),
            se=round(se, 5), z=round(b / se, 3) if se > 0 else "",
            lr=round(r["lr"], 3), df=r["df"], p_boot=round(r["p_boot"], 4),
            n_train=r["n"], note="НЕСТАБИЛЬНО: лаги уровня коллинеарны (R2=1.0); не интерпретировать")

    path = TASKDIR / "exploration.csv"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        for row in rows:
            w.writerow(row)
    log("written exploration.csv: %d rows" % len(rows))
    log("T41.3 done")


if __name__ == "__main__":
    main()

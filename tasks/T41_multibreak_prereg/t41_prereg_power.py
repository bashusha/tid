# -*- coding: utf-8 -*-
"""T41.2. Предрегистрация: X из нулевых симуляций ДО взгляда на историю.

Дизайн (фиксируется здесь):
  индикатор x = log1p(ACLED relevant weekly); предиктор — среднее недельных
  приростов dx по лагам 1-8 (равные веса, один коэффициент). Уровневые лаги
  1-8 не используются: они коллинеарны между собой (R2=1.00 в последнем окне)
  и с log1p(y_t) (r=0.94); это делает модель неидентифицируемой и даёт
  неприемлемый нулевой штраф (см. probe_design.py).

Нулевая калибровка X: модели обучаются на фактической истории, цели
симулируются из базовой модели (условно на фактическом y_{w-1}); реальные
исходы не оцениваются. X = максимум 95-х процентилей двух нулевых схем
(path и conditional), округлённый вверх. Мощность — conditional (история
пересимулируется, модели переобучаются); она информативна, не критерий.

Запуск:
  .venv/Scripts/python.exe -I .../T41_multibreak_prereg/t41_prereg_power.py
"""
import datetime as dt
import json
import math
import sys
from pathlib import Path

import numpy as np

TASKDIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TASKDIR))
import t41_lib as L  # noqa: E402

R_NULL = 300
R_COND = 60
DELTAS = (0.0, 0.10, 0.20)
SEED = 20261128
REG_DATE = "2026-11-28"
N_ORIGINS = 26
LAGS = tuple(range(1, 9))
GROUPS = [list(LAGS)]
TRANSFORM = "diff"
LOG = TASKDIR / "progress.log"


def log(msg):
    ts = dt.datetime.now().strftime("%H:%M:%S")
    line = "%s %s" % (ts, msg)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


HYP = [
    {"id": "H1", "role": "primary", "indicator": "acled", "h": 4, "metric": "logscore"},
    {"id": "S1", "role": "secondary", "indicator": "acled", "h": 1, "metric": "logscore"},
    {"id": "S2", "role": "secondary", "indicator": "acled", "h": 2, "metric": "logscore"},
    {"id": "S3", "role": "secondary", "indicator": "acled", "h": 4, "metric": "crps"},
    {"id": "S4", "role": "secondary", "indicator": "energy", "h": 4, "metric": "logscore"},
]


def mu_at(model, y, x, origin):
    tr = model.get("transform", "level")
    groups = model.get("groups") or []
    xv = L.xform(x, tr)
    row = [math.log1p(y[origin])]
    for g in groups:
        vals = [xv[origin - L_] for L_ in g]
        if not all(np.isfinite(v) for v in vals):
            return None
        row.append(float(np.mean(vals)))
    v = np.array(row)
    z = (v - model["mu"]) / model["sd"]
    return math.exp(min(max(model["beta"][0] + z @ model["beta"][1:], -20), 20))


def score_matrix(mu_vec, alpha, Ymat, metric):
    mu_vec = np.asarray(mu_vec, dtype=float)
    alpha = float(max(alpha, 1e-6))
    sd = np.sqrt(mu_vec + alpha * mu_vec ** 2)
    kmax = int(max(np.max(mu_vec + 12 * sd + 60), np.max(Ymat) + 40))
    while True:
        pmf = L._nb_pmf_matrix(mu_vec, alpha, kmax)
        if float((1.0 - pmf.sum(axis=1)).min()) < 1e-10 or kmax > 200000:
            break
        kmax *= 2
    if metric == "logscore":
        logs = np.log(np.maximum(pmf, 1e-300))
        return np.column_stack([logs[j, np.minimum(Ymat[:, j], kmax)] for j in range(Ymat.shape[1])])
    cdf = np.cumsum(pmf, axis=1)
    cdfsq = np.sum(cdf * (1.0 - cdf), axis=1)
    k = np.arange(kmax + 1, dtype=float)
    ex = pmf @ k
    s1 = np.concatenate([np.zeros((len(mu_vec), 1)), np.cumsum(pmf[:, 1:] * k[1:], axis=1)], axis=1)
    out = np.empty(Ymat.shape)
    for j in range(Ymat.shape[1]):
        yy = np.minimum(Ymat[:, j], kmax)
        pos = np.maximum(yy - 1, 0)
        Fy = np.where(yy > 0, cdf[j, pos], 0.0)
        Sy = np.where(yy > 0, s1[j, pos], 0.0)
        out[:, j] = yy * Fy - Sy + (ex[j] - Sy) - yy * (1.0 - Fy) - cdfsq[j]
    return out


def delta_rel(base, ind, metric):
    mb, mi = base.mean(axis=1), ind.mean(axis=1)
    if metric == "logscore":
        return (mi - mb) / np.abs(mb) * 100.0
    return (mb - mi) / np.abs(mb) * 100.0


def main():
    log("T41.2 start (prereg power, no peeking at real outcomes)")
    labels, y, meta = L.load_sync()
    T = len(y) - 1
    acled = L.indicator_series(labels, L.indicator_map(L.ACLED, "week", "events"))
    energy = L.energy_weekly(labels)
    xs = {"acled": acled, "energy": energy}
    o_max = T - 4
    origins = list(range(o_max - (N_ORIGINS - 1), o_max + 1))
    log("origins %s..%s (n=%d)" % (labels[origins[0]], labels[origins[-1]], len(origins)))

    # базовая h=1 модель для нулевого пути (условно на фактическом y_{w-1})
    m1 = L.fit_model(y, acled, 1, (), T)
    b1 = float(m1["beta"][1] / m1["sd"][0])
    b0 = float(m1["beta"][0] - b1 * m1["mu"][0])
    a_path = float(m1["alpha"])
    prev = np.arange(origins[0], T + 1)
    mu_path = np.exp(np.clip(b0 + b1 * np.log1p(y[prev - 1]), -20, 20))
    log("path model b0=%.4f b1=%.4f alpha=%.4f; mu_path %.1f..%.1f" % (b0, b1, a_path, mu_path.min(), mu_path.max()))

    # фиты по гипотезам (на фактической истории; цели не используются)
    fits = {}
    for hyp in HYP:
        x = xs[hyp["indicator"]]
        rec = []
        for o in origins:
            mb = L.fit_model(y, x, hyp["h"], (), o)
            mi = L.fit_model(y, x, hyp["h"], LAGS, o, transform=TRANSFORM, groups=GROUPS)
            rec.append({"origin": labels[o], "origin_idx": o,
                        "mu_b": mu_at(mb, y, x, o), "mu_i": mu_at(mi, y, x, o),
                        "alpha_b": float(mb["alpha"]), "alpha_i": float(mi["alpha"]),
                        "n_b": mb["n_train"], "n_i": mi["n_train"]})
        fits[hyp["id"]] = rec
        log("fit %s %s h=%d n=%d..%d alpha_b=%.4f alpha_i=%.4f"
            % (hyp["id"], hyp["indicator"], hyp["h"], rec[0]["n_b"], rec[-1]["n_b"],
               rec[-1]["alpha_b"], rec[-1]["alpha_i"]))

    # ---- нулевая калибровка: path
    rng = np.random.default_rng(SEED)
    r = 1.0 / a_path
    Ynull = rng.negative_binomial(r, r / (r + mu_path), size=(R_NULL, len(mu_path)))
    null = {}
    for hyp in HYP:
        rec = fits[hyp["id"]]
        idx = np.array([q["origin_idx"] for q in rec])
        Ymat = Ynull[:, idx - origins[0] + hyp["h"]]
        base = np.column_stack([score_matrix([q["mu_b"]], q["alpha_b"], Ymat[:, j:j + 1], hyp["metric"])[:, 0] for j, q in enumerate(rec)])
        ind = np.column_stack([score_matrix([q["mu_i"]], q["alpha_i"], Ymat[:, j:j + 1], hyp["metric"])[:, 0] for j, q in enumerate(rec)])
        rel = delta_rel(base, ind, hyp["metric"])
        absd = (ind.mean(1) - base.mean(1)) if hyp["metric"] == "logscore" else (base.mean(1) - ind.mean(1))
        null[hyp["id"]] = {"rel": rel, "abs": absd}
        q = np.percentile(rel, [5, 50, 95])
        log("null %s rel mean=%+.2f%% sd=%.2f q05=%+.2f q95=%+.2f"
            % (hyp["id"], rel.mean(), rel.std(ddof=1), q[0], q[2]))

    # ---- conditional: нуль и альтернативы (история пересимулируется)
    f = np.empty(len(y))
    f[0] = math.log1p(y[0])
    for i in range(1, len(y)):
        f[i] = 0.8 * f[i - 1] + 0.2 * math.log1p(y[i])
    xv = L.xform(acled, TRANSFORM)
    p_o = np.full(len(y), np.nan)
    for o in range(8, len(y)):
        p_o[o] = float(np.mean([xv[o - L_] for L_ in LAGS]))
    p_mu, p_sd = float(np.nanmean(p_o)), float(np.nanstd(p_o))
    pz = (p_o - p_mu) / p_sd
    eff_idx = np.arange(len(y)) - 4          # эффект на w через предиктор origin w-4
    cond = {}
    cond_arrays = {}
    alpha_dgp = 0.08
    rd = 1.0 / alpha_dgp
    rng2 = np.random.default_rng(SEED + 1)
    for delta in DELTAS:
        dl = []
        for rep in range(R_COND):
            mu = np.exp(f + delta * np.nan_to_num(pz[eff_idx], nan=0.0))
            ystar = rng2.negative_binomial(rd, rd / (rd + np.clip(mu, 1, 5000)))
            bs, ins, ab, ai = [], [], [], []
            for o in origins:
                mb = L.fit_model(ystar, acled, 4, (), o)
                mi = L.fit_model(ystar, acled, 4, LAGS, o, transform=TRANSFORM, groups=GROUPS)
                bs.append(mu_at(mb, ystar, acled, o)); ab.append(mb["alpha"])
                ins.append(mu_at(mi, ystar, acled, o)); ai.append(mi["alpha"])
            yt = ystar[np.array(origins) + 4]
            base = np.column_stack([score_matrix([bs[j]], ab[j], np.array([[yt[j]]]), "logscore")[0, 0] for j in range(len(origins))])
            ind = np.column_stack([score_matrix([ins[j]], ai[j], np.array([[yt[j]]]), "logscore")[0, 0] for j in range(len(origins))])
            dl.append(delta_rel(base, ind, "logscore")[0])
        dl = np.array(dl)
        cond_arrays["%.2f" % delta] = dl
        cond["%.2f" % delta] = {"mean_rel_pct": float(dl.mean()), "sd": float(dl.std(ddof=1)),
                                "q05": float(np.percentile(dl, 5)), "q95": float(np.percentile(dl, 95))}
        log("conditional logscore delta=%.2f: mean=%+.2f%% sd=%.2f q95=%+.2f"
            % (delta, dl.mean(), dl.std(ddof=1), np.percentile(dl, 95)))

    # ---- X и мощности
    hs = []
    X1 = None
    for hyp in HYP:
        q_path = float(np.percentile(null[hyp["id"]]["rel"], 95))
        q_cond = cond["0.00"]["q95"] if hyp["metric"] == "logscore" else q_path
        x_rel = max(0.1, math.ceil(max(q_path, q_cond) * 10.0) / 10.0)
        abs_q95 = float(np.percentile(null[hyp["id"]]["abs"], 95))
        item = {"id": hyp["id"], "role": hyp["role"], "indicator": hyp["indicator"],
                "h": hyp["h"], "metric": hyp["metric"], "n_origins": len(origins),
                "null_rel_pct": {"mean": float(null[hyp["id"]]["rel"].mean()),
                                 "sd": float(null[hyp["id"]]["rel"].std(ddof=1)),
                                 "q95": q_path, "cond_q95": q_cond},
                "x_rel_pct": float(x_rel), "x_abs": abs_q95,
                "null_share_ge_X": float((null[hyp["id"]]["rel"] >= x_rel).mean())}
        hs.append(item)
        if hyp["id"] == "H1":
            X1 = x_rel
        log("%s X=%.1f%% (path q95 %+.2f, cond q95 %+.2f) null share>=X %.3f"
            % (hyp["id"], x_rel, q_path, q_cond, (null[hyp["id"]]["rel"] >= x_rel).mean()))
    for delta in DELTAS[1:]:
        dl = cond_arrays["%.2f" % delta]
        item = [h for h in hs if h["id"] == "H1"][0]
        item.setdefault("power", {})["%.2f" % delta] = {
            "share_ge_X": float((dl >= X1).mean()),
            "share_ge_0": float((dl >= 0).mean()),
            "mean_rel_pct": float(dl.mean()),
        }
        log("power H1 delta=%.2f: share(delta_rel>=X)=%.3f share>=0 %.3f"
            % (delta, (dl >= X1).mean(), (dl >= 0).mean()))

    out = {
        "registration_date": REG_DATE,
        "design": {
            "target": "sync_weekly events (complete ISO weeks; partial last week dropped)",
            "data_cutoff_week": labels[T],
            "indicator_primary": "ACLED Russia relevant weekly (Battles/Expl/Remote/VAC), log1p",
            "transform": "log1p уровня; в модель входит недельный прирост log1p (первая разность)",
            "lags": list(LAGS),
            "lag_aggregation": "равные веса по лагам 1-8, один коэффициент (устойчивость к коллинеарности)",
            "collinearity_probe": {"r_level_lag1": 0.937, "r_level_lag8": 0.891,
                                   "r2_last_window_8lags": 1.0,
                                   "note": "уровневые лаги 1-8 вырождены; поэтому прирост"},
            "model": "NB2 GLM log-link: intercept + log1p(y_t) + b*mean_{L=1..8} dlog1p(x_{t-L}); alpha by moments; ridge 1e-3",
            "baseline": "intercept + log1p(y_t), same estimator",
            "evaluation_origins": {"count": N_ORIGINS, "first": "2026W049", "last": "2027W022",
                                   "outcomes_through": "2027W026"},
            "criterion_primary": {"metric": "mean log-score at h=4", "delta_rel_pct_min": X1,
                                  "rule": "delta_rel >= X; p-value не входит в основной критерий"},
            "secondary": "S1 h=1; S2 h=2; S3 CRPS h=4; S4 energy h=4; Holm alpha=0.05 по p из нулевой симуляции",
            "null_simulation": {"reps": R_NULL, "seed": SEED,
                                "pseudo_origins": [labels[origins[0]], labels[origins[-1]]],
                                "path": "y*_w ~ NB2(mu_w, alpha_path), mu_w=exp(b0+b1*log1p(y_{w-1})), y_{w-1} фактический",
                                "note": "реальные исходы не используются"},
            "conditional_power": {"reps": R_COND, "seed": SEED + 1, "alpha_dgp": alpha_dgp,
                                  "path": "log mu_w = EWMA_0.8(log1p(y)) + delta*std(mean_{L=1..8} dlog1p(x_{w-4-L})); история пересимулируется, модели переобучаются",
                                  "results": cond},
        },
        "input": {p.name: {"md5": L.md5(p), "sha256": L.sha256(p)} for p in
                  (L.SYNC, L.BASE_DAY, L.ACLED, L.ENERGY)},
        "hypotheses": hs,
    }
    path = TASKDIR / "power_sim.json"
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    log("written %s (%.1f KB)" % (path.name, path.stat().st_size / 1024.0))
    log("T41.2 done")


if __name__ == "__main__":
    main()

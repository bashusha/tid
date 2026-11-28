# -*- coding: utf-8 -*-
"""T41.1. Мульти-излом 0-3 на недельном суммарном ряду.

Модели:
  P — кусочно-постоянный Пуассон (mean shift), DP, BIC;
  G — Bai-Perron-стиль на log(y+1): кусочно-линейная гауссова регрессия
      (intercept+slope в каждом сегменте), DP, BIC.
Распределение мест: точные маргиналы (равномерный приор по наборам из K
изломов, forward-backward) + параметрический бутстрап (переоценка K по BIC).

Запуск из корня стенда:
  .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T41_multibreak_prereg/t41_multibreak.py

Входы read-only. Пишет только в каталог задания.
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

KMAX = 3
MIN_SEG = 6          # недель, как min_seg суммарного недельного ряда в T32
BOOT_P = 1000
BOOT_G = 500
SEED_P = 20261128
SEED_G = 20261129

LOG = TASKDIR / "progress.log"


def log(msg):
    ts = dt.datetime.now().strftime("%H:%M:%S")
    line = "%s %s" % (ts, msg)
    print(line)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def bic_table(best, n, kmax, kind):
    rows = []
    for k in range(kmax + 1):
        ll = best[k, n]
        if not np.isfinite(ll):
            continue
        p = (2 * k + 1) if kind == "P" else (3 * k + 2)
        bic = -2.0 * ll + p * math.log(n)
        rows.append({"k": k, "logml_profile": float(ll), "p": p,
                     "bic": float(bic), "aic": float(-2.0 * ll + 2 * p)})
    m = min(r["bic"] for r in rows)
    for r in rows:
        r["dbic"] = r["bic"] - m
    w = np.array([math.exp(-0.5 * r["dbic"]) for r in rows])
    w /= w.sum()
    for r, wi in zip(rows, w):
        r["weight_bic"] = float(wi)
    return rows


def full_logml(kind, y, best_ll, k):
    n = len(y)
    if kind == "P":
        c = float(np.sum([math.lgamma(v + 1.0) for v in y]))
        return float(best_ll - c)
    sse = math.exp(-2.0 * best_ll / n) * n
    return float(-0.5 * n * math.log(2 * math.pi * sse / n) - 0.5 * n)


def marginal_summary(P, labels, refs):
    idx = np.arange(len(P))
    out = {"top": [], "mass": {}}
    order = np.argsort(-P)[:10]
    for b in order:
        if P[b] <= 0:
            continue
        out["top"].append({"week": labels[int(b)], "pos": int(b), "p": float(P[b])})
    for name, ref in refs.items():
        d = np.abs(idx - ref)
        out["mass"][name] = {
            "ref_week": labels[ref], "ref_pos": int(ref),
            "p_exact": float(P[ref]),
            "exp_breaks_pm1": float(P[d <= 1].sum()),
            "exp_breaks_pm2": float(P[d <= 2].sum()),
            "exp_breaks_pm4": float(P[d <= 4].sum()),
            "exp_breaks_pm8": float(P[d <= 8].sum()),
        }
    return out


def boot_summary(recs, labels, refs):
    ks = np.array([r["k"] for r in recs])
    n = len(labels)
    freq = np.zeros(n + 1)
    for r in recs:
        for b in r["breaks"]:
            freq[b] += 1
    freq = freq / len(recs)
    out = {"reps": len(recs), "k_freq": {str(k): int((ks == k).sum()) for k in range(KMAX + 1)},
           "k_share": {str(k): float((ks == k).mean()) for k in range(KMAX + 1)},
           "break_freq_top": []}
    for b in np.argsort(-freq)[:10]:
        if freq[b] > 0:
            out["break_freq_top"].append({"week": labels[int(b)], "pos": int(b),
                                          "share": float(freq[b])})
    out["near"] = {}
    idx = np.arange(n)
    for name, ref in refs.items():
        d = np.abs(idx - ref)
        out["near"][name] = {
            "ref_week": labels[ref],
            "share_any_pm1": float(np.mean([any(abs(b - ref) <= 1 for b in r["breaks"]) for r in recs])),
            "share_any_pm2": float(np.mean([any(abs(b - ref) <= 2 for b in r["breaks"]) for r in recs])),
            "share_any_pm4": float(np.mean([any(abs(b - ref) <= 4 for b in r["breaks"]) for r in recs])),
            "share_exact": float(np.mean([ref in r["breaks"] for r in recs])),
            "nearest_dist_quantiles": _quant([min([abs(b - ref) for b in r["breaks"]]) if r["breaks"] else 999 for r in recs]),
        }
    # упорядоченные изломы по рангу при фиксированном K*
    out["ordered"] = {}
    for k in range(1, KMAX + 1):
        sub = [sorted(r["breaks"]) for r in recs if r["k"] == k and len(r["breaks"]) == k]
        if len(sub) < 50:
            continue
        arr = np.array(sub)
        out["ordered"][str(k)] = {
            "n": len(sub),
            "ranks": [{"rank": j + 1,
                       "q05": labels[int(np.percentile(arr[:, j], 5))],
                       "median": labels[int(np.percentile(arr[:, j], 50))],
                       "q95": labels[int(np.percentile(arr[:, j], 95))],
                       "iqr": [labels[int(np.percentile(arr[:, j], 25))],
                               labels[int(np.percentile(arr[:, j], 75))]]}
                      for j in range(k)],
        }
    return out


def _quant(v):
    v = np.asarray(v, dtype=float)
    if len(v) == 0:
        return None
    return {"q05": float(np.percentile(v, 5)), "median": float(np.percentile(v, 50)),
            "q95": float(np.percentile(v, 95)), "mean": float(v.mean())}


def run(kind, y, labels, min_seg):
    n = len(y)
    z = np.log1p(y)
    C = L.poisson_cost_matrix(y, min_seg) if kind == "P" else L.gauss_cost_matrix(z, min_seg)
    best, arg = L.dp_best(C, n, KMAX, min_seg)
    tab = bic_table(best, n, KMAX, kind)
    kbest = min(tab, key=lambda r: r["bic"])["k"]
    breaks = L.backtrack(arg, kbest, n)
    paras = L.poisson_segments(y, breaks) if kind == "P" else L.gauss_segments(z, breaks)
    res = {
        "kind": kind, "n": n, "min_seg": min_seg, "kmax": KMAX,
        "table": tab, "selected_k": kbest,
        "selected_breaks_pos": [int(b) for b in breaks],
        "selected_breaks_week": [labels[int(b)] for b in breaks],
        "selected_breaks_monday": [L.week_monday(labels[int(b)]).isoformat() for b in breaks],
        "segments": [{"start_week": labels[s["start"]], "end_week": labels[s["end"] - 1],
                      **{k2: v for k2, v in s.items() if k2 not in ("start", "end")}}
                     for s in paras],
        "logml_selected": full_logml(kind, y, best[kbest, n], kbest),
        "bic_min_at_boundary": bool(kbest == KMAX),
        "bic_note": ("BIC убывает до границы 0-3; минимум на K=3, продолжение за 3 "
                     "по ТЗ не рассматривалось" if kbest == KMAX else "минимум внутри 0-3"),
    }
    if kind == "P":
        res["segment_means"] = [s["mean"] for s in paras]
    else:
        res["segments_week_axis"] = [{"start_week": labels[s["start"]],
                                      "level_log": s["level_at_start"], "slope_log_per_week": s["slope"],
                                      "sigma_log": s["sigma"]} for s in paras]
    # все K: изломы и logml
    res["by_k"] = []
    for r in tab:
        k = r["k"]
        br = L.backtrack(arg, k, n)
        res["by_k"].append({
            "k": k, "breaks_pos": [int(b) for b in br],
            "breaks_week": [labels[int(b)] for b in br],
            "logml": full_logml(kind, y, best[k, n], k),
            "bic": r["bic"], "aic": r["aic"], "weight_bic": r["weight_bic"],
        })
    # маргиналы (модельное усреднение по BIC-весам)
    Pmix = np.zeros(n + 1)
    Pk = {}
    for r in tab:
        k = r["k"]
        P, _, _, Z = L.break_marginals(C, n, k, min_seg)
        Pk[k] = P
        Pmix += r["weight_bic"] * P
    res["marginal_by_k"] = {str(k): {"breaks_week": [labels[i] for i in np.where(v > 0)[0]],
                                      "p": [float(x) for x in v[v > 0]]} for k, v in Pk.items()}
    res["marginal_mixed"] = {"weeks": [labels[i] for i in np.where(Pmix > 0)[0]],
                             "p": [float(x) for x in Pmix[Pmix > 0]]}
    res["marginal_selected_k"] = dict(zip([labels[i] for i in np.where(Pk[kbest] > 0)[0]],
                                          [float(x) for x in Pk[kbest][Pk[kbest] > 0]]))
    res["_Pmix"] = Pmix
    res["_Pk"] = Pk
    res["_best"] = best
    res["_arg"] = arg
    return res


def main():
    log("T41.1 start")
    labels, y, meta = L.load_sync(drop_partial_last=True)
    log("sync: n=%d window=%s..%s sum=%.0f; dropped=%s (max_daily=%s)"
        % (meta["n"], meta["window"][0], meta["window"][1], meta["sum"],
           ",".join(meta["dropped_partial"]) or "-", meta["max_daily_date"]))
    refs = {}
    for lab in ("2024W032", "2026W023"):
        refs["2024-08" if lab == "2024W032" else "2026-W23"] = labels.index(lab)
    log("refs: 2024-08 -> %s pos=%d; 2026-W23 -> %s pos=%d"
        % (labels[refs["2024-08"]], refs["2024-08"],
           labels[refs["2026-W23"]], refs["2026-W23"]))

    out = {"input": {}, "design": {}, "priors": {"2024-08": labels[refs["2024-08"]],
                                                 "2026-W23": labels[refs["2026-W23"]]}}
    for name, path in (("sync_weekly", L.SYNC), ("base2_day", L.BASE_DAY),
                       ("wxlib_breaks", L.STEND / "wxlib" / "breaks.py")):
        out["input"][name] = {"path": str(path), "md5": L.md5(path), "sha256": L.sha256(path)}
    out["input"]["sync_weekly"].update(meta)
    out["input"]["note"] = ("wxlib/breaks.py — референс структур (line/hinge/two_lines), "
                            "не импортирован: multibreak требует DP по всем tau; логика "
                            "структур сверена вручную, отдельного вызова нет.")
    out["design"] = {"kmax": KMAX, "min_seg": MIN_SEG,
                     "models": {"P": "Poisson piecewise-constant (mean shift), profile logL, BIC p=2K+1",
                                "G": "Gaussian segmented regression on log(y+1), intercept+slope per segment, BIC p=3K+2"},
                     "bootstrap": {"P": {"reps": BOOT_P, "seed": SEED_P},
                                   "G": {"reps": BOOT_G, "seed": SEED_G}},
                     "refs": {"2024-08": {"week": labels[refs["2024-08"]],
                                          "why": "глаз-приор T32 (2024-08-01); break = старт новой недели W32"},
                              "2026-W23": {"week": labels[refs["2026-W23"]],
                                           "why": "break алертов T32 (2026-W23)"}}}

    results = {}
    for kind in ("G", "P"):
        log("fit model %s ..." % kind)
        res = run(kind, y, labels, MIN_SEG)
        log("  selected K=%d breaks=%s BIC=%s" % (res["selected_k"],
            ",".join(res["selected_breaks_week"]) or "-",
            ["%.2f" % r["bic"] for r in res["table"]]))
        # бутстрап
        z = np.log1p(y)
        rng = np.random.default_rng(SEED_P if kind == "P" else SEED_G)
        segs = L.poisson_segments(y, res["selected_breaks_pos"]) if kind == "P" else L.gauss_segments(z, res["selected_breaks_pos"])
        recs = []
        reps = BOOT_P if kind == "P" else BOOT_G
        # недельные параметры для симуляции
        if kind == "P":
            lam = np.empty(len(y))
            for s in segs:
                lam[s["start"]:s["end"]] = s["mean"]
            for _ in range(reps):
                ystar = rng.poisson(lam)
                Cb = L.poisson_cost_matrix(ystar, MIN_SEG)
                bb, ab = L.dp_best(Cb, len(y), KMAX, MIN_SEG)
                tb = bic_table(bb, len(y), KMAX, "P")
                kb = min(tb, key=lambda r: r["bic"])["k"]
                recs.append({"k": kb, "breaks": L.backtrack(ab, kb, len(y))})
        else:
            fitted = L.gauss_fitted(z, res["selected_breaks_pos"])
            sigma = np.empty(len(y))
            for s in segs:
                sigma[s["start"]:s["end"]] = s["sigma"]
            for _ in range(reps):
                zstar = fitted + rng.normal(0.0, sigma)
                Cb = L.gauss_cost_matrix(zstar, MIN_SEG)
                bb, ab = L.dp_best(Cb, len(y), KMAX, MIN_SEG)
                tb = bic_table(bb, len(y), KMAX, "G")
                kb = min(tb, key=lambda r: r["bic"])["k"]
                recs.append({"k": kb, "breaks": L.backtrack(ab, kb, len(y))})
        res["bootstrap"] = boot_summary(recs, labels, refs)
        res["marginal_selected_k_summary"] = marginal_summary(res["_Pk"][res["selected_k"]], labels, refs)
        res["marginal_mixed_summary"] = marginal_summary(res["_Pmix"], labels, refs)
        log("  bootstrap K share=%s; near 2024-08 pm4=%.3f; near 2026W23 pm4=%.3f"
            % (res["bootstrap"]["k_share"],
               res["bootstrap"]["near"]["2024-08"]["share_any_pm4"],
               res["bootstrap"]["near"]["2026-W23"]["share_any_pm4"]))
        for key in ("_Pmix", "_Pk", "_best", "_arg"):
            res.pop(key, None)
        results[kind] = res

    out["models"] = results
    # сводная таблица сравнения с приорами
    comp = {}
    for name, ref in refs.items():
        comp[name] = {"ref_week": labels[ref], "ref_monday": L.week_monday(labels[ref]).isoformat()}
        for kind in ("G", "P"):
            r = results[kind]
            brk = r["selected_breaks_pos"]
            nearest = min(brk, key=lambda b: abs(b - ref)) if brk else None
            comp[name][kind] = {
                "selected_k": r["selected_k"],
                "nearest_break": labels[nearest] if nearest is not None else None,
                "distance_weeks": int(abs(nearest - ref)) if nearest is not None else None,
                "p_exact_marginal": r["marginal_selected_k_summary"]["mass"][name]["p_exact"],
                "exp_breaks_pm2_marginal": r["marginal_selected_k_summary"]["mass"][name]["exp_breaks_pm2"],
                "exp_breaks_pm4_marginal": r["marginal_selected_k_summary"]["mass"][name]["exp_breaks_pm4"],
                "share_any_pm2_boot": r["bootstrap"]["near"][name]["share_any_pm2"],
                "share_any_pm4_boot": r["bootstrap"]["near"][name]["share_any_pm4"],
                "share_exact_boot": r["bootstrap"]["near"][name]["share_exact"],
            }
    out["priors_comparison"] = comp

    path = TASKDIR / "multibreak.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    log("written %s (%.1f KB)" % (path.name, path.stat().st_size / 1024.0))
    log("T41.1 done")


if __name__ == "__main__":
    main()

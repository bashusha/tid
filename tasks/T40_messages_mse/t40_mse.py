# -*- coding: utf-8 -*-
"""T40 MSE / capture-recapture on units "region x ISO week".

Inputs: channel_week_events.csv (message-level detected units),
clusters_base2.csv (base2 clusters with channel sets), channel_lifecycle.csv.
Outputs: mse.json (summary + top pairs), mse_pairs.csv (all qualifying pairs).
"""
import csv, io, json, math, os
from collections import Counter, defaultdict
import numpy as np

OUT = os.path.dirname(os.path.abspath(__file__))
rng = np.random.default_rng(20261128)
B = 1000
MIN_OVERLAP = 10
EXCL = {"РФ (федеральный)"}


def ok_terr(t):
    return t not in EXCL and "страховой" not in t


def load_life():
    life = {}
    with io.open(os.path.join(OUT, "channel_lifecycle.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            life[r["channel"]] = r
    return life


def build_matrix(rows):
    """rows: list of (channel, unit) -> matrix channels x units (uint8), plus labels."""
    chans = sorted({c for c, u in rows})
    units = sorted({u for c, u in rows})
    ci = {c: i for i, c in enumerate(chans)}
    ui = {u: j for j, u in enumerate(units)}
    M = np.zeros((len(chans), len(units)), dtype=np.uint8)
    for c, u in rows:
        M[ci[c], ui[u]] = 1
    return chans, units, M


def coverage_stats(units, M):
    k = M.sum(axis=0)
    n = len(units)
    dist = Counter(int(x) for x in k)
    single = int((k == 1).sum())
    return {
        "units": n, "mean_channels_per_unit": float(k.mean()) if n else None,
        "median_channels": float(np.median(k)) if n else None,
        "dist_channels_per_unit": {str(x): dist[x] for x in sorted(dist)},
        "share_single_source": single / n if n else None,
        "share_k_ge3": float((k >= 3).sum()) / n if n else None,
    }


def pair_estimate(a, b, n_units_window):
    n1 = int(a.sum()); n2 = int(b.sum()); m = int((a & b).sum())
    if m == 0:
        return None
    union = n1 + n2 - m
    lp = n1 * n2 / m
    chao = (n1 + 1) * (n2 + 1) / (m + 1) - 1
    p11 = m / n_units_window
    p10 = (n1 - m) / n_units_window
    p01 = (n2 - m) / n_units_window
    p00 = 1 - p11 - p10 - p01
    x = rng.multinomial(n_units_window, [p11, p10, p01, p00], size=B)
    n1b = x[:, 0] + x[:, 1]
    n2b = x[:, 0] + x[:, 2]
    mb = x[:, 0]
    okm = mb > 0
    lpb = np.full(B, np.nan)
    lpb[okm] = n1b[okm] * n2b[okm] / mb[okm]
    chb = (n1b + 1) * (n2b + 1) / (mb + 1) - 1
    ub = 1 - (n1b + n2b - x[:, 0]) / lpb
    def pct(v, q):
        v = v[~np.isnan(v)]
        return float(np.percentile(v, q)) if len(v) else None
    return {
        "n1": n1, "n2": n2, "m": m, "union": union,
        "lp": lp, "chao": chao,
        "undercount_lp": 1 - union / lp,
        "undercount_chao": 1 - union / chao,
        "lp_ci95": [pct(lpb, 2.5), pct(lpb, 97.5)],
        "undercount_lp_ci95": [pct(ub, 2.5), pct(ub, 97.5)],
        "lp_below_union": bool(lp < union),
    }


def run_set(name, rows, life):
    chans, units, M = build_matrix(rows)
    ui = {u: j for j, u in enumerate(units)}
    weeks = np.array([u[1] for u in units])
    cov = coverage_stats(units, M)
    pairs = []
    for i in range(len(chans)):
        for j in range(i + 1, len(chans)):
            c1, c2 = chans[i], chans[j]
            l1, l2 = life.get(c1, {}), life.get(c2, {})
            if not l1 or not l2:
                continue
            lo = max(l1["first_week"], l2["first_week"])
            hi = min(l1["last_week"], l2["last_week"])
            if lo >= hi:
                continue
            mask = (weeks >= lo) & (weeks <= hi)
            nw = int(mask.sum())
            if nw == 0:
                continue
            est = pair_estimate(M[i][mask], M[j][mask], nw)
            if not est or est["m"] < MIN_OVERLAP:
                continue
            est.update({"ch1": c1, "ch2": c2,
                        "st1": l1["status"], "st2": l2["status"],
                        "window": [lo, hi], "units_in_window": nw})
            pairs.append(est)
    pairs.sort(key=lambda x: -x["m"])
    und = [p["undercount_lp"] for p in pairs]
    undc = [p["undercount_chao"] for p in pairs]
    def q(v, p):
        return float(np.percentile(v, p)) if v else None
    by_type = defaultdict(list)
    for p in pairs:
        key = "-".join(sorted([p["st1"], p["st2"]]))
        by_type[key].append(p["undercount_lp"])
    summ = {
        "pairs_qualifying": len(pairs),
        "undercount_lp_median": q(und, 50), "undercount_lp_q25": q(und, 25),
        "undercount_lp_q75": q(und, 75),
        "undercount_chao_median": q(undc, 50),
        "pairs_lp_below_union": sum(1 for p in pairs if p["lp_below_union"]),
        "by_pair_type": {k: {"n": len(v), "undercount_lp_median": q(v, 50)} for k, v in by_type.items()},
    }
    return {"coverage": cov, "pairs_summary": summ, "pairs": pairs}


def main():
    life = load_life()
    # message-level detected units, excluding federal/insurance territories
    rows_msg = []
    with io.open(os.path.join(OUT, "channel_week_events.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if not ok_terr(r["territory"]):
                continue
            rows_msg.append((r["channel"], (r["territory"], r["week"])))
    # base2 cluster-level units per channel
    rows_b2 = set()
    with io.open(os.path.join(OUT, "clusters_base2.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if not ok_terr(r["territory"]):
                continue
            for c in r["channels"].split(","):
                rows_b2.add((c, (r["territory"], r["week"])))

    res_msg = run_set("msgs", rows_msg, life)
    res_b2 = run_set("base2", sorted(rows_b2), life)

    out = {
        "definition": {
            "unit": "region x ISO week with >=1 detected message (danger or итог) by the channel",
            "msg_level": "all detected messages, all 55 channels, territory defined, federal/insurance excluded",
            "base2_level": "clusters_base2 of tdlib.events2 (official, non-spec, non-прочее), attributed to every channel in cluster",
            "overlap_threshold": MIN_OVERLAP,
            "bootstrap": {"resamples": B, "seed": 20261128,
                          "scheme": "units resampled with replacement (multinomial over 2x2 cells)"},
            "window": "each pair evaluated only inside the intersection of both channels' active week ranges",
        },
        "msg_level": {"coverage": res_msg["coverage"], "pairs_summary": res_msg["pairs_summary"]},
        "base2_level": {"coverage": res_b2["coverage"], "pairs_summary": res_b2["pairs_summary"]},
        "top_pairs": {
            "msg_level": res_msg["pairs"][:15],
            "base2_level": res_b2["pairs"][:15],
        },
        "caveats": [
            "Каналы зависимы: перепечатки, общие пресс-релизы, единая повестка (особенно МЧС/губернаторы). "
            "Lincoln-Petersen при положительной зависимости недооценивает N, т.е. оценка недоучёта — нижняя граница.",
            "Реестр каналов неслучаен: собраны официальные/радарные/СМИ каналы по доступности, не вероятностная выборка источников.",
            "Единица — регион x неделя, не событие: один канал может закрыть неделю одним постом, другой — десятью.",
            "Окна активности каналов различаются (рождения/заморозки 2026); LP предполагает закрытую популяцию, поэтому пары считаются только в пересечении окон.",
            "Bootstrap по единицам игнорирует временную автокорреляцию и зависимость между единицами.",
            "Оценка Chao устойчивее к неоднородности захвата, но также предполагает независимость источников.",
        ],
    }
    with io.open(os.path.join(OUT, "mse.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    with io.open(os.path.join(OUT, "mse_pairs.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["level", "ch1", "st1", "ch2", "st2", "window_lo", "window_hi", "units_in_window",
                    "n1", "n2", "m", "union", "lp", "chao", "undercount_lp", "undercount_chao",
                    "lp_ci_lo", "lp_ci_hi", "und_ci_lo", "und_ci_hi", "lp_below_union"])
        for level, res in (("msgs", res_msg), ("base2", res_b2)):
            for p in res["pairs"]:
                w.writerow([level, p["ch1"], p["st1"], p["ch2"], p["st2"],
                            p["window"][0], p["window"][1], p["units_in_window"],
                            p["n1"], p["n2"], p["m"], p["union"],
                            round(p["lp"], 2), round(p["chao"], 2),
                            round(p["undercount_lp"], 4), round(p["undercount_chao"], 4),
                            p["lp_ci95"][0], p["lp_ci95"][1],
                            p["undercount_lp_ci95"][0], p["undercount_lp_ci95"][1],
                            int(p["lp_below_union"])])
    print(json.dumps({"msg_level": out["msg_level"], "base2_level": out["base2_level"]},
                     ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Диагностика 2026: прогноз на неполный 2026 (train = 2023–2025).

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/diag_2026.py

Зачем: бэктест 2024–2025 не может ответить «а вдруг модели сейчас работают?».
2026 — не бэктест (год неполный, до 27.11; внутри — скачок 2026-05-30).
Два варианта:
  A «честный прогноз»: train = годы < 2026, скачок 2026-05-30 невидим
    (дамми тождественно 0 в обучении → коэффициент не оценивается).
  B «пост-фактум» (только poisson/nb/trends): коэффициент d2 скачка взят из
    полной подгонки на всём ряду — утечка, диагностика «а если бы скачок был
    известен». Не прогноз.

Выход: work/compare/diag_2026.csv. Вход не меняется.
"""
import csv
import io
import math
import sys
from datetime import datetime
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
TASKS = PROJ / "tasks"
OUT = PROJ / "work" / "compare"
sys.path.insert(0, str(STEND))
sys.path.insert(0, str(PROJ / "tools"))
from wxlib import evaluation as wx  # noqa: E402
from wxlib.seasonal import crps_ensemble  # noqa: E402
import compare_models as cm  # noqa: E402

N_SIM = 4000
SEED = 2026
TY = 2026


def actual_full():
    """2026 факт на полном events2 (base2_day)."""
    with io.open(PROJ / "work" / "index2" / "base2_day.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return float(sum(int(r["events"]) for r in rows if r["date"].startswith("2026")))


def actual_index():
    """2026 факт на индексном ряду (sync_weekly)."""
    with io.open(PROJ / "work" / "index2" / "sync_weekly.csv", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, delimiter=";"))
    return float(sum(int(r["events"]) for r in rows if r["week"].startswith("2026")))


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    act_full = actual_full()
    act_idx = actual_index()
    print("факт 2026 (полный events2): %.0f; (индекс): %.0f" % (act_full, act_idx))

    rows = []

    # ---- A: честный прогноз (train < 2026) --------------------------------
    for runner, act in ((cm.run_poisson, act_full), (cm.run_nb, act_full),
                        (cm.run_hier, act_full), (cm.run_markov, act_idx),
                        (cm.run_hawkes, act_full), (cm.run_trends, act_idx)):
        name, label, fn, _ = runner()
        if name == "hawkes":
            m = sys.modules["cmp_hawkes"]
            m.YEAR_START[TY] = datetime(2026, 1, 1)
            m.YEAR_END[TY] = datetime(2026, 11, 28)
        rng = np.random.default_rng(SEED)
        smp, point, extra = fn(TY, N_SIM, rng)
        qs = np.quantile(smp, np.linspace(0.005, 0.995, 199))
        rows.append({"model": name, "variant": "A_forecast", "predicted": point,
                     "actual": act, "pit": float(wx.pit(qs, act)),
                     "crps": float(crps_ensemble(smp, act)),
                     "q05": float(np.quantile(smp, 0.05)),
                     "q95": float(np.quantile(smp, 0.95))})
        print("A %-8s pred %8.0f actual %6.0f PIT %.3f CRPS %8.1f"
              % (name, point, act, rows[-1]["pit"], rows[-1]["crps"]), flush=True)

    # ---- B: пост-фактум (коэффициент скачка из полной подгонки) ----------
    # poisson / nb: строим дизайн 2026 и применяем beta_full (d2 из полной подгонки)
    m = cm.load_module("diag_poisson", "T31a_model_poisson/build_poisson.py")
    raw, panel, terr = m.load_panel()
    counts = panel.groupby("territory")["events"].sum().sort_values(ascending=False)
    ref_idx = terr.index(counts.index[0])
    regime_cols = [(nm, np.datetime64(d)) for nm, d in m.REGIMES]
    p26 = panel[panel["year"] == TY]
    X26, _ = m.build_X(p26, terr, ref_idx, regime_cols)
    Xall, _ = m.build_X(panel, terr, ref_idx, regime_cols)
    ft_full = m.fit_poisson(Xall, panel["events"].values)
    beta_full = ft_full["beta"]
    # train-подгонка (d2 не оценивается: столбец нулевой)
    tr = panel[panel["year"] < TY]
    Xtr, _ = m.build_X(tr, terr, ref_idx, regime_cols)
    ft_tr = m.fit_poisson(Xtr, tr["events"].values)
    # смешиваем: всё из train, кроме d2 — из полной
    k_d2 = None
    names_tr = None
    # найдём индекс d2 по дизайну: последний regime-столбец
    Xtr_names = m.build_X(tr, terr, ref_idx, regime_cols)[1]
    k_d2 = Xtr_names.index("regime[2026-05-30]")
    beta_mix = ft_tr["beta"].copy()
    beta_mix[k_d2] = beta_full[k_d2]
    pred_b = float(np.exp(np.clip(X26 @ beta_mix, -30, 30)).sum())
    rows.append({"model": "poisson", "variant": "B_posthoc", "predicted": pred_b,
                 "actual": act_full, "pit": None, "crps": None, "q05": None, "q95": None})
    print("B poisson  pred %8.0f (d2 полный=%.3f, train=%.3f)"
          % (pred_b, beta_full[k_d2], ft_tr["beta"][k_d2]), flush=True)

    # nb: alpha из train, mean — как у poisson (quasi)
    mnb = cm.load_module("diag_nb", "T31d_model_nb/build_nb.py")
    ft_nb_tr = mnb.fit_nb(Xtr, tr["events"].values.astype(float))
    a_eff = ft_nb_tr["alpha"]
    r = 1.0 / a_eff
    p_ = r / (r + pred_b)
    smp_b = np.random.default_rng(SEED).negative_binomial(r, p_, N_SIM).astype(float)
    rows.append({"model": "nb", "variant": "B_posthoc", "predicted": pred_b,
                 "actual": act_full, "pit": float(wx.pit(np.quantile(smp_b, np.linspace(0.005, 0.995, 199)), act_full)),
                 "crps": float(crps_ensemble(smp_b, act_full)),
                 "q05": float(np.quantile(smp_b, 0.05)), "q95": float(np.quantile(smp_b, 0.95))})
    print("B nb       pred %8.0f PIT %.3f CRPS %.1f" % (pred_b, rows[-1]["pit"], rows[-1]["crps"]), flush=True)

    # trends: полная подгонки linear на всём ряду → сумма по неделям 2026
    mt = cm.load_module("diag_trends", "T31f_model_trends/build_trends.py")
    d = mt.load_weekly(mt.IN_CSV)
    Xf, names = mt._prep("linear", d)
    beta_f, *_ = np.linalg.lstsq(Xf, d["events"].to_numpy(float), rcond=None)
    m26 = d["year"] == TY
    pred_bt = float((Xf[m26.to_numpy()] @ beta_f).sum())
    rows.append({"model": "trends", "variant": "B_posthoc", "predicted": pred_bt,
                 "actual": act_idx, "pit": None, "crps": None, "q05": None, "q95": None})
    print("B trends   pred %8.0f (индекс)" % pred_bt, flush=True)

    with io.open(OUT / "diag_2026.csv", "w", encoding="utf-8", newline="") as f:
        f.write("model;variant;predicted;actual;pit;crps;q05;q95\n")
        for r in rows:
            f.write("%s;%s;%.1f;%.0f;%s;%s;%s;%s\n" % (
                r["model"], r["variant"], r["predicted"], r["actual"],
                "" if r["pit"] is None else "%.4f" % r["pit"],
                "" if r["crps"] is None else "%.1f" % r["crps"],
                "" if r["q05"] is None else "%.1f" % r["q05"],
                "" if r["q95"] is None else "%.1f" % r["q95"]))
    print("записано", OUT / "diag_2026.csv")


if __name__ == "__main__":
    main()
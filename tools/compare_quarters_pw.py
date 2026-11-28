#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Перепроверка решения 89: квартальная калибровка Hawkes на КУСОЧНОЙ модели (T38).
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/compare_quarters_pw.py
Вход read-only: tdlib/events2.py (через T31c build_hawkes), T38 fit_piecewise.py (как модуль).
Выход: tasks/T38_hawkes_baseline/quarter_recheck.csv."""
import importlib.util
import io
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
TASKS = PROJ / "tasks"
sys.path.insert(0, str(STEND))
from wxlib import evaluation as wx  # noqa: E402
from wxlib.seasonal import crps_ensemble  # noqa: E402

N_SIMS = 2000
SEED = 31
OUT = TASKS / "T38_hawkes_baseline" / "quarter_recheck.csv"


def load(rel, name):
    spec = importlib.util.spec_from_file_location(name, TASKS / rel)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod


def qbounds(y, q):
    sm = 3 * (q - 1) + 1
    s = datetime(y, sm, 1)
    ny, nq = (y + 1, 1) if q == 4 else (y, q + 1)
    return s, datetime(ny, 3 * (nq - 1) + 1, 1)


def main():
    bh = load("T31c_model_hawkes/build_hawkes.py", "pw_bh")
    t38 = load("T38_hawkes_baseline/fit_piecewise.py", "pw_t38")
    base2, _, _ = bh.load_base2()
    t_all = np.sort(bh.to_days(base2))
    ORIGIN = bh.ORIGIN
    cuts_all = [datetime(2024, 8, 1), datetime(2026, 5, 30)]
    rows = []
    for ty in (2024, 2025):
        for q in (1, 2, 3, 4):
            S, E = qbounds(ty, q)
            s_days = (S - ORIGIN).total_seconds() / 86400.0
            e_days = (E - ORIGIN).total_seconds() / 86400.0
            t_tr = t_all[t_all < s_days]
            cuts = [c for c in cuts_all if t38.day_of(c) < s_days]
            bounds = t38.make_bounds(s_days, cuts)
            seg = t38.segment_of(t_tr, bounds)
            K = len(bounds) - 1
            rates, starts = [], []
            for k in range(K):
                lo, hi = bounds[k], bounds[k + 1]
                n = int(np.sum((t_tr >= lo) & (t_tr < hi)))
                rates.append(max(n / max(hi - lo, 1.0), 0.05))
            starts.append(np.array(rates + [0.728, 0.745]))
            starts.append(np.array([max(t_tr.size / s_days, 0.05)] * K + [0.728, 0.745]))
            starts.append(np.array(rates + [1.0, 1.0]))
            fit = t38.fit_piecewise(t_tr, bounds, seg, starts)
            smp = bh.simulate_counts({"mu": fit["mu"][-1], "alpha": fit["alpha"],
                                      "beta": fit["beta"]}, t_all, S, E, N_SIMS, SEED)
            act = int(np.sum((t_all >= s_days) & (t_all < e_days)))
            qs = np.quantile(smp, np.linspace(0.005, 0.995, 199))
            pit = float(wx.pit(qs, act))
            cr = float(crps_ensemble(smp, act))
            rows.append({"year": ty, "quarter": q, "K": K, "n_train": int(t_tr.size),
                         "mu_last": fit["mu"][-1], "alpha": fit["alpha"],
                         "beta": fit["beta"], "branch": fit["branch_ratio"],
                         "pred": float(smp.mean()), "actual": act, "pit": pit,
                         "crps": cr, "q05": float(np.quantile(smp, 0.05)),
                         "q95": float(np.quantile(smp, 0.95))})
            print("%dQ%d K=%d branch=%.3f pred %.0f fact %d PIT %.3f CRPS %.1f"
                  % (ty, q, K, fit["branch_ratio"], smp.mean(), act, pit, cr), flush=True)
    with io.open(OUT, "w", encoding="utf-8", newline="") as f:
        cols = list(rows[0].keys())
        f.write(";".join(cols) + "\n")
        for r in rows:
            f.write(";".join(("%.6f" % r[c]) if isinstance(r[c], float) else str(r[c])
                             for c in cols) + "\n")
    cov = float(np.mean([1 if r["q05"] <= r["actual"] <= r["q95"] else 0 for r in rows]))
    print("ИТОГО: CRPS mean %.1f, PIT mean %.3f, покрытие 90%% %.2f (у эталона: 188.0/0.75)"
          % (np.mean([r["crps"] for r in rows]), np.mean([r["pit"] for r in rows]), cov))
    print("записано", OUT)


if __name__ == "__main__":
    main()

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Индивидуальный подбор структур по контурам (K6): line/hinge/two_lines + trend.
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/contour_models.py
Выход: work/sources/contour_models.csv"""
import csv, io, sys
from pathlib import Path
import numpy as np
STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
sys.path.insert(0, str(STEND))
from wxlib import breaks as B

def rd(p):
    with io.open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))

def best_struct(y, margin):
    c = B.fit(np.arange(len(y), dtype=float), y, margin=margin)
    by = {}
    for x in c:
        by.setdefault(x["kind"], []).append(x)
    rows = []
    for k, cs in by.items():
        b = max(cs, key=lambda x: x["logml"])
        tau = None if b["tau"] is None else int(round(b["tau"]))
        rows.append((k, b["logml"], tau))
    rows.sort(key=lambda r: -r[1])
    return rows

def pw_trend(y, maxlag=8):
    n = len(y); t = np.arange(n, dtype=float); best = None
    for tau in range(maxlag, n - maxlag):
        X = np.column_stack([np.ones(n), t, np.maximum(0.0, t - tau)])
        beta, *_ = np.linalg.lstsq(X, y, rcond=None)
        rss = float(((y - X @ beta) ** 2).sum())
        aic = n * np.log(rss / n) + 2 * 3
        if best is None or aic < best[1]:
            best = (tau, aic)
    return best

out = []
# индекс
w, y = rd(PROJ / "work/index2/sync_weekly.csv"), None
rows = rd(PROJ / "work/index2/sync_weekly.csv")
y = np.array([float(r["events"]) for r in rows]); wk = [r["week"] for r in rows]
st = best_struct(y, 6); pt = pw_trend(y)
out.append(("индекс", len(y), st, pt, wk))
# аэропорты
rows = rd(PROJ / "tasks/T37_airports_real/airports_episode_rate_real.csv")
y = np.array([float(r["starts"]) for r in rows]); wk = [r["week"] for r in rows]
st = best_struct(y, 6); pt = pw_trend(y)
out.append(("аэропорты", len(y), st, pt, wk))
# объекты
rows = rd(PROJ / "work/sources/ukr_objects_weekly.csv")
y = np.array([float(r["messages"]) for r in rows]); wk = [r["week"] for r in rows]
st = best_struct(y, 6); pt = pw_trend(y)
out.append(("объекты", len(y), st, pt, wk))
# энергетика (месяцы)
rows = rd(PROJ / "work/sources/energy_monthly.csv")
y = np.array([float(r["events"]) for r in rows]); mo = [r["month"] for r in rows]
st = best_struct(y, 3); pt = pw_trend(y)
out.append(("энергетика", len(y), st, pt, mo))

with io.open(PROJ / "work/sources/contour_models.csv", "w", encoding="utf-8", newline="") as f:
    f.write("contour;n;best;tau;logml_line;logml_hinge;logml_two;trend_tau;trend_aic\n")
    for name, n, st, pt, labels in out:
        d = {k: (l, t) for k, l, t in st}
        line = d.get("line", (None, None))[0]
        hinge = d.get("hinge", (None, None))[0]
        two = d.get("two_lines", (None, None))[0]
        tau = d.get(st[0][0], (None, None))[1]
        tlab = labels[tau] if tau is not None else ""
        f.write("%s;%d;%s;%s;%.1f;%.1f;%.1f;%s;%.1f\n" %
                (name, n, st[0][0], tlab, line or 0, hinge or 0, two or 0,
                 labels[pt[0]] if pt else "", pt[1] if pt else 0))
        print("%-10s n=%3d best=%s tau=%s | line %.1f hinge %.1f two %.1f | trend tau=%s aic=%.1f"
              % (name, n, st[0][0], tlab, line or 0, hinge or 0, two or 0,
                 labels[pt[0]] if pt else "", pt[1] if pt else 0))

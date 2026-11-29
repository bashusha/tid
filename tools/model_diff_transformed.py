#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Различимость структур в преобразованных единицах (raw/log1p/sqrt).
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/model_diff_transformed.py
Выход: work/sources/model_diff_transformed.csv"""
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


series = {}
rows = rd(PROJ / "work/index2/sync_weekly.csv")
series["индекс"] = (np.array([float(r["events"]) for r in rows]), 6)
rows = rd(PROJ / "tasks/T37_airports_real/airports_episode_rate_real.csv")
series["аэропорты"] = (np.array([float(r["starts"]) for r in rows]), 6)
rows = rd(PROJ / "work/sources/ukr_objects_weekly.csv")
series["объекты"] = (np.array([float(r["messages"]) for r in rows]), 6)
rows = rd(PROJ / "work/sources/energy_monthly.csv")
series["энергетика"] = (np.array([float(r["events"]) for r in rows]), 3)
rows = rd(PROJ / "work/compare/msg_weekly.csv")
series["сообщения"] = (np.array([float(r["messages"]) for r in rows]), 6)
rows = rd(PROJ / "work/compare/events_weekly.csv")
series["события"] = (np.array([float(r["events"]) for r in rows]), 6)

out = []
for name, (y, margin) in series.items():
    for tname, z in (("raw", y), ("log1p", np.log1p(y)), ("sqrt", np.sqrt(y))):
        c = B.fit(np.arange(len(z), dtype=float), z, margin=margin)
        by = {}
        for x in c:
            by.setdefault(x["kind"], []).append(x)
        lm = {k: max(v, key=lambda x: x["logml"])["logml"] for k, v in by.items()}
        best = max(c, key=lambda x: x["logml"])
        tau = None if best["tau"] is None else int(round(best["tau"]))
        delta = lm.get("two_lines", 0) - lm.get("line", 0)
        verdict = "line достаточно" if (best["kind"] == "line" or delta < 2) else "two_lines"
        out.append({"series": name, "transform": tname, "best": best["kind"],
                    "tau_idx": tau, "logml_line": round(lm.get("line", 0), 1),
                    "logml_hinge": round(lm.get("hinge", 0), 1),
                    "logml_two": round(lm.get("two_lines", 0), 1),
                    "delta": round(delta, 1), "verdict": verdict})
        print("%-10s %-6s best=%-9s delta=%7.1f  %s" % (name, tname, best["kind"], delta, verdict))
with io.open(PROJ / "work/sources/model_diff_transformed.csv", "w", encoding="utf-8", newline="") as f:
    f.write("series;transform;best;tau_idx;logml_line;logml_hinge;logml_two;delta;verdict\n")
    for r in out:
        f.write(";".join(str(x) for x in r.values()) + "\n")
print("записано", len(out), "строк")

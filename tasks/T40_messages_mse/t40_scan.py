# -*- coding: utf-8 -*-
"""T40 scan: per-channel counts, date ranges, detector-positive counts by year.
Read-only over data/tg. Writes scan.json in task dir."""
import csv, io, json, sys, os
from collections import Counter, defaultdict
from datetime import datetime

STEND = r"D:\misc\bench9_zcode"
PROJ = os.path.join(STEND, "projects", "2026-11_ru-terrorism")
TG = os.path.join(PROJ, "data", "tg")
OUT = os.path.dirname(os.path.abspath(__file__))

sys.path.insert(0, STEND)
from tdlib.detector import kind, ttype, speculative
from tdlib.events2 import kind2

chans = {}
year_total = Counter()
year_danger = Counter()
year_fact = Counter()
year_alert_clean = Counter()
bad_dt = Counter()
for ch in sorted(os.listdir(TG)):
    p = os.path.join(TG, ch, "messages.csv")
    if not os.path.exists(p):
        continue
    n = 0; dmin = None; dmax = None; undated = 0
    with io.open(p, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            n += 1
            dt = (r.get("datetime") or "").strip()
            y = dt[:4]
            if len(dt) >= 10 and y.isdigit():
                if dmin is None or dt < dmin: dmin = dt
                if dmax is None or dt > dmax: dmax = dt
            else:
                undated += 1
                continue
            txt = (r.get("text") or "")
            year_total[y] += 1
            k = kind(txt)
            if k == "danger":
                year_danger[y] += 1
                if not speculative(txt) and ttype(txt) != "прочее":
                    year_alert_clean[y] += 1
            elif kind2(txt):
                year_fact[y] += 1
    chans[ch] = {"n": n, "min": dmin, "max": dmax, "undated": undated}
    print(ch, n, dmin, dmax, undated, flush=True)

out = {"channels": chans,
       "year_total": dict(year_total), "year_danger": dict(year_danger),
       "year_fact": dict(year_fact), "year_alert_clean": dict(year_alert_clean)}
with io.open(os.path.join(OUT, "scan.json"), "w", encoding="utf-8") as fh:
    json.dump(out, fh, ensure_ascii=False, indent=1)
print("TOTAL", sum(year_total.values()))
print("YEARS", dict(year_total))
print("DANGER", dict(year_danger))
print("FACT", dict(year_fact))
print("ALERT_CLEAN", dict(year_alert_clean))

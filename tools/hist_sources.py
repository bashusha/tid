#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Исторические источники: ACLED xlsx (weekly), GDELT (monthly), GTD (annual).
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/hist_sources.py
Вход read-only: work/russia/{acled_russia_xlsx_2017-2026.csv, gdelt_russia_1989-2025.csv,
gtd_russia_1970-2020.csv}. Выход: work/sources/{acled_xlsx_weekly.csv,
gdelt_monthly.csv, gtd_annual.csv, hist_results.json}. Детектор wxlib/breaks.py."""
import csv
import io
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
SRC = PROJ / "work" / "sources"
sys.path.insert(0, str(STEND))
from wxlib import breaks as B  # noqa: E402

REL = {"Battles", "Explosions/Remote violence", "Violence against civilians"}


def load(p):
    with io.open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def weeks(d0, d1):
    out, d = [], d0
    while d <= d1:
        out.append(d.isoformat())
        d = date.fromordinal(d.toordinal() + 7)
    return out


def months(d0, d1):
    out, y, m = [], d0.year, d0.month
    while (y, m) <= (d1.year, d1.month):
        out.append("%d-%02d" % (y, m))
        m = m + 1
        if m == 13:
            y, m = y + 1, 1
    return out


def det(y, labels, margin=6):
    c = B.fit(np.arange(len(y), dtype=float), y, margin=margin)
    by = {}
    for x in c:
        by.setdefault(x["kind"], []).append(x)
    rows = []
    for k, cs in by.items():
        best = max(cs, key=lambda x: x["logml"])
        rows.append({"structure": k, "logml": round(best["logml"], 2),
                     "weight": round(sum(x["weight"] for x in cs), 3),
                     "tau": labels[int(round(best["tau"]))] if best["tau"] is not None else None})
    return sorted(rows, key=lambda r: -r["logml"])


def main():
    out = {}
    # ACLED xlsx
    a = load(PROJ / "work" / "russia" / "acled_russia_xlsx_2017-2026.csv")
    cnt = Counter()
    for r in a:
        if r["event_type"] in REL:
            cnt[r["week_start"]] += int(r["events"])
    d0, d1 = min(r["week_start"] for r in a), max(r["week_start"] for r in a)
    wk = weeks(date.fromisoformat(d0), date.fromisoformat(d1))
    y = np.array([cnt.get(w, 0) for w in wk], dtype=float)
    with io.open(SRC / "acled_xlsx_weekly.csv", "w", encoding="utf-8", newline="") as f:
        f.write("week;events\n")
        for w, v in zip(wk, y):
            f.write("%s;%d\n" % (w, int(v)))
    out["acled_xlsx"] = {"window": [wk[0], wk[-1]], "n": len(y), "sum": int(y.sum()),
                         "structures": det(y, wk)}
    print("ACLED xlsx: %d нед (%s…%s), %d соб." % (len(y), wk[0], wk[-1], y.sum()))
    for r in out["acled_xlsx"]["structures"]:
        print("  %-9s logml %9.2f w %.2f tau %s" % (r["structure"], r["logml"], r["weight"], r["tau"]))

    # GDELT (event-level: date_start, adm_1) — что за география, проверить
    g = load(PROJ / "work" / "russia" / "gdelt_russia_1989-2025.csv")
    adm = Counter(r["adm_1"] for r in g)
    gcnt = Counter(r["date_start"][:7] for r in g if r.get("date_start"))
    m0, m1 = min(gcnt), max(gcnt)
    mo = months(date(int(m0[:4]), int(m0[5:]), 1), date(int(m1[:4]), int(m1[5:]), 1))
    yg = np.array([gcnt.get(k, 0) for k in mo], dtype=float)
    with io.open(SRC / "gdelt_monthly.csv", "w", encoding="utf-8", newline="") as f:
        f.write("month;events\n")
        for k, v in zip(mo, yg):
            f.write("%s;%d\n" % (k, int(v)))
    top = adm.most_common(3)
    out["gdelt"] = {"window": [mo[0], mo[-1]], "n": len(yg), "sum": int(yg.sum()),
                    "top_adm1": top, "structures": det(yg, mo, margin=6)}
    print("GDELT: %d мес (%s…%s), %d соб.; adm_1 top: %s"
          % (len(yg), mo[0], mo[-1], yg.sum(), [t[0] for t in top]))
    for r in out["gdelt"]["structures"]:
        print("  %-9s logml %9.2f w %.2f tau %s" % (r["structure"], r["logml"], r["weight"], r["tau"]))

    # GTD (annual background)
    t = load(PROJ / "work" / "russia" / "gtd_russia_1970-2020.csv")
    yc = Counter(int(r["iyear"]) for r in t)
    yrs = sorted(yc)
    yt = np.array([yc[y] for y in yrs], dtype=float)
    with io.open(SRC / "gtd_annual.csv", "w", encoding="utf-8", newline="") as f:
        f.write("year;events\n")
        for k, v in zip(yrs, yt):
            f.write("%d;%d\n" % (k, int(v)))
    out["gtd"] = {"window": [yrs[0], yrs[-1]], "sum": int(yt.sum()),
                  "peak": [yrs[int(np.argmax(yt))], int(yt.max())]}
    print("GTD: %d-%d, %d соб., пик %d (%d)" % (yrs[0], yrs[-1], yt.sum(),
                                                out["gtd"]["peak"][0], out["gtd"]["peak"][1]))
    with io.open(SRC / "hist_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

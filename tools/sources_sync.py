#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Подключение внешних источников (K6): ACLED Russia + energy — break'и.
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/sources_sync.py
Вход read-only: work/russia/{acled_russia_weekly_2021-2026.csv, energy_russia_2022-2026.csv}.
Выход: work/sources/{acled_relevant_weekly.csv, energy_monthly.csv, sync_results.json}.
Детектор — wxlib/breaks.py (как T32)."""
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


def load_csv(p):
    with io.open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def weekly_grid(d0, d1):
    out, d = [], d0
    while d <= d1:
        out.append(d.isoformat())
        d = date.fromordinal(d.toordinal() + 7)
    return out


def monthly_grid(d0, d1):
    out = []
    y, m = d0.year, d0.month
    while (y, m) <= (d1.year, d1.month):
        out.append("%d-%02d" % (y, m))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def summarize(cands, labels):
    by = {}
    for c in cands:
        by.setdefault(c["kind"], []).append(c)
    rows = []
    for k, cs in by.items():
        best = max(cs, key=lambda c: c["logml"])
        tau = best["tau"]
        rows.append({"structure": k, "logml": round(best["logml"], 2),
                     "weight": round(sum(c["weight"] for c in cs), 4),
                     "tau": labels[int(round(tau))] if tau is not None else None})
    return sorted(rows, key=lambda r: -r["logml"])


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    # ACLED
    a = load_csv(PROJ / "work" / "russia" / "acled_russia_weekly_2021-2026.csv")
    cnt = Counter()
    for r in a:
        if r["event_type"] in REL:
            cnt[r["week"]] += int(r["events"])
    d0 = min(r["week"] for r in a)
    d1 = max(r["week"] for r in a)
    wk = weekly_grid(date.fromisoformat(d0), date.fromisoformat(d1))
    y = np.array([cnt.get(w, 0) for w in wk], dtype=float)
    with io.open(SRC / "acled_relevant_weekly.csv", "w", encoding="utf-8", newline="") as f:
        f.write("week;events\n")
        for w, v in zip(wk, y):
            f.write("%s;%d\n" % (w, int(v)))
    cands = B.fit(np.arange(len(y), dtype=float), y)
    res_a = summarize(cands, wk)
    print("ACLED %d нед (%s…%s), событий %d, mean %.2f" % (len(y), wk[0], wk[-1], y.sum(), y.mean()))
    for r in res_a:
        print("  %-9s logml %8.2f w %.2f tau %s" % (r["structure"], r["logml"], r["weight"], r["tau"]))

    # Energy
    e = load_csv(PROJ / "work" / "russia" / "energy_russia_2022-2026.csv")
    mc = Counter(r["date"][:7] for r in e if r.get("date"))
    m0 = min(mc)
    m1 = max(mc)
    y0, mm0 = int(m0[:4]), int(m0[5:])
    y1, mm1 = int(m1[:4]), int(m1[5:])
    mo = monthly_grid(date(y0, mm0, 1), date(y1, mm1, 1))
    ym = np.array([mc.get(k, 0) for k in mo], dtype=float)
    with io.open(SRC / "energy_monthly.csv", "w", encoding="utf-8", newline="") as f:
        f.write("month;events\n")
        for k, v in zip(mo, ym):
            f.write("%s;%d\n" % (k, int(v)))
    cands_e = B.fit(np.arange(len(ym), dtype=float), ym, margin=3)
    res_e = summarize(cands_e, mo)
    print("ENERGY %d мес (%s…%s), событий %d" % (len(ym), mo[0], mo[-1], ym.sum()))
    for r in res_e:
        print("  %-9s logml %8.2f w %.2f tau %s" % (r["structure"], r["logml"], r["weight"], r["tau"]))

    out = {"acled": {"window": [wk[0], wk[-1]], "n": len(y), "sum": int(y.sum()),
                     "structures": res_a},
           "energy": {"window": [mo[0], mo[-1]], "n": len(ym), "sum": int(ym.sum()),
                      "structures": res_e}}
    with io.open(SRC / "sync_results.json", "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()

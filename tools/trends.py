#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Тренды базы индекса: год, квартал, территория, тип.

Запуск:  python -I tools/trends.py work/series/base_index.csv work/series
"""
import csv
import io
import sys
from collections import Counter
from datetime import date


def quarter_of(week):
    y = int(week[:4])
    w = int(week.split("W")[1])
    if w == 0:
        return "%d-Q0" % y
    d = date.fromisocalendar(y, min(w, 52), 1)
    return "%d-Q%d" % (d.year, (d.month - 1) // 3 + 1)


def main():
    src, out = sys.argv[1], sys.argv[2]
    rows = list(csv.DictReader(io.open(src, encoding="utf-8-sig"), delimiter=";"))
    yr, q, terr, ty = Counter(), Counter(), Counter(), Counter()
    for r in rows:
        n = int(r["events"])
        yr[r["week"][:4]] += n
        q[quarter_of(r["week"])] += n
        terr[r["territory"]] += n
        ty[r["type"]] += n
    with io.open(out + "/trends_by_quarter.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["period", "events"])
        for k in sorted(q):
            w.writerow([k, q[k]])
    with io.open(out + "/trends_by_territory.csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "events"])
        for k, v in terr.most_common():
            w.writerow([k, v])
    o = io.open(out + "/trends.md", "w", encoding="utf-8")
    o.write("# Тренды базы индекса\n\n")
    o.write("Источник: `base_index.csv` (официальные каналы, без спекуляций, без «прочего»).\n\n")
    o.write("## По годам\n\n")
    for k in sorted(yr):
        o.write("| %s | %d |\n" % (k, yr[k]))
    o.write("\n## По кварталам\n\n")
    for k in sorted(q):
        o.write("| %s | %d |\n" % (k, q[k]))
    o.write("\n## По территориям (топ-15)\n\n")
    for k, v in terr.most_common(15):
        o.write("| %s | %d |\n" % (k, v))
    o.write("\n## По типам\n\n")
    for k, v in ty.most_common():
        o.write("| %s | %d |\n" % (k, v))
    o.write("\nВсего: %d событий, %d территорий, %d типов.\n"
            % (sum(yr.values()), len(terr), len(ty)))
    o.close()
    print("годы", dict(sorted(yr.items())))
    print("кварталы", dict(sorted(q.items())))
    print("территорий", len(terr), "событий", sum(terr.values()))


if __name__ == "__main__":
    main()
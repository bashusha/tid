#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сводка ряда: ключевые показатели по годам и периодам.

Запуск:  python -I summarize.py <raw.csv> <out.txt>
"""
import csv
import io
import sys

KEY = [
    ("ДОХОДИ", "Доходы"),
    ("ВИДАТКИ", "Расходы"),
    ("Оборона", "Оборона"),
    ("Громадський порядок", "Порядок/безопасность/суд"),
    ("Обслуговування боргу", "Обслуживание долга"),
    ("Соціальний захист", "Соцзащита"),
    ("Охорона здоров", "Здравоохранение"),
    ("Освіта", "Образование"),
    ("Економічна діяльність", "Эконом. деятельность"),
    ("Міжбюджетні трансферти", "Межбюджетные трансферты"),
]
PERIODS = ["Q1", "H1", "9M", "12M"]


def norm(s):
    return " ".join(s.split())


def main():
    raw, out = sys.argv[1], sys.argv[2]
    data = {}
    with io.open(raw, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not row["year"]:
                continue
            key = (int(row["year"]), row["period"], norm(row["label"]))
            data[key] = row["value"]
    years = sorted({k[0] for k in data})
    fh = io.open(out, "w", encoding="utf-8")
    for period in PERIODS:
        fh.write("=== %s (млрд грн, отчётный год)\n" % period)
        fh.write("показатель\t" + "\t".join(str(y) for y in years) + "\n")
        for label, title in KEY:
            vals = []
            for y in years:
                v = ""
                for (yy, pp, lab), val in data.items():
                    if yy == y and pp == period and lab.startswith(label):
                        v = val
                        break
                try:
                    vals.append("%.1f" % float(v))
                except ValueError:
                    vals.append("-")
            fh.write("%s\t%s\n" % (title, "\t".join(vals)))
        fh.write("\n")
    fh.close()
    print("written %s" % out)


if __name__ == "__main__":
    main()
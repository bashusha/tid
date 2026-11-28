#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка ряда исполнения Державного бюджету из месячных отчётов Минфина.

Запуск:  python -I build_series.py <data_root> <out.csv>

Файл отчёта определяется по содержимому (в имени архива бывает cp1251),
лист периода — по сокращённому названию («Ікв», «І пів», «9 міс», «груд»),
отчётный год — максимум из годов в заголовке листа.
"""
import csv
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import xlsx_read as X

PERIODS = [("пів", "H1"), ("кв", "Q1"), ("9", "9M"), ("груд", "12M")]


def pick_sheet(sheetmap, code):
    for name, target in sheetmap.items():
        low = name.lower()
        if code == "H1" and "пів" in low:
            return target
        if code == "Q1" and "кв" in low and "пів" not in low:
            return target
        if code == "9M" and ("9" in low or "верес" in low or "ііі" in low):
            return target
        if code == "12M" and "груд" in low:
            return target
    return None


def year_from(rows):
    years = []
    for r in rows[:6]:
        for c in r[:4]:
            years += [int(y) for y in re.findall(r"(?<!\d)(20\d{2})(?!\d)", c)]
    return max(years) if years else None


def is_state_budget(z, sheetmap):
    for name in list(sheetmap)[:2]:
        rows = X.rows(z, sheetmap[name], X.shared_strings(z), 3)
        for r in rows:
            head = " ".join(r[:2])
            if "Зведен" in head:
                return False
            if "Державн" in head:
                return True
    return None


def main():
    root, out = sys.argv[1], sys.argv[2]
    archroot = os.path.join(root, "exec_monthly")
    records = []
    used = []
    for arc in sorted(os.listdir(archroot)):
        arcpath = os.path.join(archroot, arc)
        if not os.path.isdir(arcpath):
            continue
        for dirpath, _d, files in os.walk(arcpath):
            for fn in sorted(files):
                if not fn.lower().endswith(".xlsx"):
                    continue
                path = os.path.join(dirpath, fn)
                z = X.zipfile.ZipFile(path)
                sst = X.shared_strings(z)
                sheetmap = dict(X.sheets(z))
                if is_state_budget(z, sheetmap) is not True:
                    continue
                used.append((arc, fn))
                for _key, pcode in PERIODS:
                    target = pick_sheet(sheetmap, pcode)
                    if not target:
                        continue
                    rows = X.rows(z, target, sst, 0)
                    year = year_from(rows)
                    for r in rows:
                        label = (r[0] if r else "").strip()
                        if not label:
                            continue
                        cur = r[2] if len(r) > 2 else ""
                        prev = r[1] if len(r) > 1 else ""
                        records.append([year, pcode, arc, label, cur, prev])
    with io.open(out, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["year", "period", "archive", "label", "value", "prev_year"])
        w.writerows(records)
    print("записей: %d -> %s" % (len(records), out))
    print("отчётов ДБ: %d" % len({u[0] for u in used}))
    print("годы:", sorted({r[0] for r in records if r[0]}))


if __name__ == "__main__":
    main()
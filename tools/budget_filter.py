#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Потоковый фильтр реестра «Электронного бюджета» (ведомственная структура).

Читает страницы по одной, не собирает всё в память. Пишет CSV порциями.

Запуск:
    python -I tools/budget_filter.py <каталог_со_страницами> <выходной.csv>
"""
import csv
import io
import json
import os
import re
import sys

FED = None                # набор оказался региональным (субъекты), федерального кода 00000001 тут нет
SECTIONS = ("03", "04")   # нацоборона, нацбезопасность и правоохранительная деятельность
YEARS = None              # все годы: старые нужны, отдельно качать не будем

COLS = ["budgetcode", "budgetname", "budgetcycle", "infname", "reportdate",
        "kvsr_code", "kvsr_name", "rzpr_code", "rzpr_name",
        "kcsr_code", "kcsr_name", "kvr_code", "kvr_name",
        "sumnextyear", "sumfirstyearplper", "sumsecondyearplper", "page"]


def s(v):
    return "" if v is None else str(v).replace("\n", " ").strip()


def main():
    src, dst = sys.argv[1], sys.argv[2]
    files = sorted(f for f in os.listdir(src) if re.match(r"p\d+\.json$", f))
    total = kept = 0
    by_year = {}
    by_section = {}
    with io.open(dst, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(COLS)
        for k, name in enumerate(files, 1):
            try:
                d = json.load(io.open(os.path.join(src, name), encoding="utf-8"))
            except Exception as e:  # noqa: BLE001
                print("BAD", name, type(e).__name__)
                continue
            for r in d.get("data", []):
                total += 1
                info = r.get("informationset") or {}
                bud = r.get("budget") or {}
                rz = r.get("rzpr") or {}
                if FED is not None and s(bud.get("budgetcode")) != FED:
                    continue
                if s(rz.get("code"))[:2] not in SECTIONS:
                    continue
                if YEARS is not None and s(info.get("budgetcycle")) not in YEARS:
                    continue
                kvsr = r.get("kvsr") or {}
                kcsr = r.get("kcsr") or {}
                kvr = r.get("kvr") or {}
                w.writerow([s(bud.get("budgetcode")), s(bud.get("budgetname")),
                            s(info.get("budgetcycle")), s(info.get("infname")),
                            s(info.get("reportdate")),
                            s(kvsr.get("code")), s(kvsr.get("name")),
                            s(rz.get("code")), s(rz.get("name")),
                            s(kcsr.get("code")), s(kcsr.get("name")),
                            s(kvr.get("code")), s(kvr.get("name")),
                            s(r.get("sumnextyear")), s(r.get("sumfirstyearplper")),
                            s(r.get("sumsecondyearplper")), k])
                kept += 1
                by_year[s(info.get("budgetcycle"))] = by_year.get(s(info.get("budgetcycle")), 0) + 1
                sec = s(rz.get("code"))[:2]
                by_section[sec] = by_section.get(sec, 0) + 1
            if k % 100 == 0:
                print("pages %d/%d total=%d kept=%d" % (k, len(files), total, kept))
                fh.flush()
    print("ИТОГО: прочитано %d, отобрано %d" % (total, kept))
    print("по годам:", by_year)
    print("по разделам:", by_section)


if __name__ == "__main__":
    main()
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Разбор поквартального/помесячного приложения Минфина (XLSX) в длинный CSV.

Запуск:  python -I tools/budget_rf_xlsx.py <файл.xlsx> <выход.csv>
Вывод: длинный ряд period,section_code,section_name, rub_mlrd.
Период кодируется как <квартал-месяц> или <месяц>: '2026-Q3', '2026-09'.
Раздел 03/04 берётся по коду в колонке B; в сводке Минфина их нет —
скрипт их честно не выдумывает, а печатает список доступных разделов.
"""
import csv
import datetime
import io
import re
import sys
import zipfile


def colnum(c):
    n = 0
    for ch in c:
        n = n * 26 + ord(ch) - 64
    return n


def norm_period(v):
    """Период из подписи колонки: '2026-Q3' либо '2026-09'."""
    v = (v or "").strip()
    if re.fullmatch(r"\d{5}", v):          # серийная дата Excel (1900-based)
        d = datetime.date(1899, 12, 30) + datetime.timedelta(days=int(v))
        if 1990 <= d.year <= 2100:
            return "%d-%02d" % (d.year, d.month)
        return ""
    m = re.match(r"^(\d{1,2})\s*[/\-.]?\s*\S{0,3}?\s*(\d{4})", v)
    if m:
        return "%s-Q%s" % (m.group(2), m.group(1))
    m = re.match(r"^(\d{4})\s*[/\-.]?\s*(\d{1,2})", v)
    if m:
        return "%s-%02d" % (m.group(1), int(m.group(2)))
    return ""


def load(path):
    z = zipfile.ZipFile(path)
    ss = re.findall(r"<t[^>]*>(.*?)</t>",
                    z.read("xl/sharedStrings.xml").decode("utf-8"), re.S)
    sh = z.read("xl/worksheets/sheet1.xml").decode("utf-8")
    cells = {}
    for m in re.finditer(r'<c r="([A-Z]+)(\d+)"([^>]*)>(?:<v>(.*?)</v>)?', sh):
        col, row, attrs, val = m.group(1), int(m.group(2)), m.group(3), m.group(4)
        if val is None:
            continue
        if 't="s"' in attrs:
            val = ss[int(val)]
        cells[(row, colnum(col))] = val
    return cells


def main():
    src, dst = sys.argv[1], sys.argv[2]
    cells = load(src)
    rows = sorted({r for r, _ in cells})
    # заголовок периода — строка 3
    period_row = 3
    if not any(r == 3 and c >= 3 for r, c in cells):
        period_row = 2
    periods = {}
    for (r, c), v in cells.items():
        if r == period_row and c >= 3:
            periods[c] = v
    with io.open(dst, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["period", "section_code", "section_name", "rub_mlrd", "row"])
        for r in rows:
            if r < 4:
                continue
            code = cells.get((r, 2), "")
            name = cells.get((r, 1), "")
            if not name:
                continue
            for c in sorted(periods):
                v = cells.get((r, c))
                if v is None or v == "":
                    continue
                p = norm_period(periods[c])
                if not p:
                    continue
                w.writerow([p, code, name, v, r])
    print("готово ->", dst)
    print("разделы:", sorted({cells.get((r, 2), "") for r in rows if r >= 4}))


if __name__ == "__main__":
    main()
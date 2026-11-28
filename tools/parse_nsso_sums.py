#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Парсер таблицы страховых сумм ОСОПО (памятка НССО).

Запуск:  python -I parse_nsso_sums.py <mem.html> <выходной csv>
"""
import csv
import io
import re
import sys
import html


def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(re.sub(r'\s+', ' ', s)).strip()


def main():
    src, dst = sys.argv[1], sys.argv[2]
    t = io.open(src, encoding='utf-8', errors='replace').read()
    i = t.find('Сравнение размера лимитов')
    if i < 0:
        raise SystemExit('таблица не найдена')
    tbl = t[i:t.find('</table>', i)]
    rows, section = [], ''
    for tr in re.findall(r'<tr[^>]*>(.*?)</tr>', tbl, re.S):
        cells = [clean(c) for c in re.findall(r'<td[^>]*>(.*?)</td>', tr, re.S)]
        if not cells:
            continue
        if len(cells) == 1:
            section = cells[0]
            continue
        if len(cells) >= 3 and cells[0] and cells[1] and cells[2] and section:
                rows.append((section, cells[0], cells[1], cells[2]))
    with io.open(dst, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['section', 'criterion', 'until_2023_03_29', 'from_2023_03_30'])
        w.writerows(rows)
    print('rows=%d' % len(rows))


if __name__ == '__main__':
    main()
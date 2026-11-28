#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Парсер реестра страховых событий ОСОПО (НССО), выгруженные HTML-страницы.

Запуск:  python -I parse_nsso.py <каталог с pNNN.html> <выходной csv>
"""
import csv
import io
import os
import re
import sys
import html


def clean(s):
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(re.sub(r'\s+', ' ', s)).strip()


def parse_page(path):
    t = io.open(path, encoding='utf-8', errors='replace').read()
    out = []
    blocks = re.split(r'<div class="event-block">', t)[1:]
    for b in blocks:
        m = re.search(r'Дата события:\s*([0-9]{2}\.[0-9]{2}\.[0-9]{4})', b)
        date = m.group(1) if m else ''
        fields = {}
        for d, f in re.findall(
                r'<td class="descr[^"]*">([^<]*)</td>\s*<td class="fld[^"]*">(.*?)</td>',
                b, re.S):
            fields[clean(d).rstrip(':')] = clean(f)
        out.append((
            date,
            fields.get('Наименование страховщика', ''),
            fields.get('Номер договора', ''),
            fields.get('Наименование владельца', ''),
            fields.get('ИНН владельца', ''),
            fields.get('Типовое наименование ОПО', ''),
            fields.get('Наименование ОПО', ''),
            fields.get('Кто осуществляет выплату', ''),
        ))
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    rows, bad = [], []
    for name in sorted(os.listdir(src)):
        if not re.match(r'p\d+\.html$', name):
            continue
        page = int(re.findall(r'\d+', name)[0])
        got = parse_page(os.path.join(src, name))
        if not got:
            bad.append(name)
        for r in got:
            rows.append(r + (page,))
    with io.open(dst, 'w', encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['event_date', 'insurer', 'contract_no', 'owner', 'owner_inn',
                    'op_type', 'op_name', 'payer', 'page'])
        w.writerows(rows)
    print('rows=%d pages_with_no_events=%d' % (len(rows), len(bad)))
    if bad:
        print('empty pages:', ' '.join(bad[:20]))


if __name__ == '__main__':
    main()
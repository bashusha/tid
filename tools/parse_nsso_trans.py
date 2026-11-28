#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Парсер реестра страховых событий ОСГОП (НССО, транспорт), выгруженные HTML.

Запуск:  python -I parse_nsso_trans.py <каталог с pNNN.html> <выходной csv>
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
    for b in re.split(r'<div class="event-block">', t)[1:]:
        m = re.search(r'Дата события:\s*([0-9]{2}\.[0-9]{2}\.[0-9]{4})', b)
        date = m.group(1) if m else ''
        f = {}
        for d, v in re.findall(
                r'<td class="descr[^"]*">([^<]*)</td>\s*<td class="fld[^"]*">(.*?)</td>',
                b, re.S):
            f[clean(d).rstrip(':')] = clean(v)
        out.append((
            date,
            f.get('Наименование страховщика', ''),
            f.get('Номер договора', ''),
            f.get('Наименование перевозчика', ''),
            f.get('ИНН перевозчика', ''),
            f.get('Идентификатор транспортного средства', ''),
            f.get('Вид перевозки', ''),
            f.get('Кто осуществляет выплату', ''),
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
        w.writerow(['event_date', 'insurer', 'contract_no', 'carrier', 'carrier_inn',
                    'vehicle_id', 'transport_type', 'payer', 'page'])
        w.writerows(rows)
    print('rows=%d pages_with_no_events=%d' % (len(rows), len(bad)))
    if bad:
        print('empty pages:', ' '.join(bad[:20]))


if __name__ == '__main__':
    main()
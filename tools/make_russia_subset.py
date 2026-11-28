#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Рабочая копия: только Россия. Input не изменяется, ничего не удаляется.

Запуск:  python -I make_russia_subset.py
"""
import csv
import io
import os
import re
import zipfile
import xml.etree.ElementTree as ET
import datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
IN = os.path.join(ROOT, 'input')
OUT = os.path.join(ROOT, 'work', 'russia')
NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def col_idx(ref):
    s = ''.join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def acled_weekly():
    files = ['acled_weekly_2021-11-22_2024-11-21.csv',
             'acled_weekly_2024-11-22_2025-11-21.csv',
             'acled_events_weekly_2025-11-22_2026-11-20.csv']
    seen, rows = set(), []
    for f in files:
        p = os.path.join(IN, 'acled', f)
        for x in csv.DictReader(io.open(p, encoding='utf-8-sig', errors='replace')):
            if x['country'] != 'Russia':
                continue
            k = (x['week'], x['admin1'], x['event_type'], x['sub_event_type'])
            if k in seen:
                continue
            seen.add(k)
            rows.append([x['week'], x['admin1'], x['event_type'], x['sub_event_type'],
                         x['events'], x['fatalities'], x['population_exposure'], f])
    with io.open(os.path.join(OUT, 'acled_russia_weekly_2021-2026.csv'), 'w',
                 encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['week', 'admin1', 'event_type', 'sub_event_type', 'events',
                    'fatalities', 'population_exposure', 'source_file'])
        w.writerows(rows)
    print('acled weekly russia rows=%d' % len(rows))


def acled_xlsx():
    p = os.path.join(IN, 'acled',
                     'Europe-Central-Asia_aggregated_data_up_to_week_of-2026-11-14.xlsx')
    z = zipfile.ZipFile(p)
    ss = []
    with z.open('xl/sharedStrings.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag == NS + 'si':
                ss.append(''.join(t.text or '' for t in el.iter(NS + 't')))
                el.clear()
    n = 0
    rows = []
    with z.open('xl/worksheets/sheet1.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag != NS + 'row':
                continue
            v = {}
            for c in el.findall(NS + 'c'):
                x = c.find(NS + 'v')
                if x is None:
                    continue
                i = col_idx(c.get('r', 'A1'))
                v[i] = ss[int(x.text)] if c.get('t') == 's' else x.text
            if n > 0 and v.get(2) == 'Russia':
                d = datetime.date(1899, 12, 30) + datetime.timedelta(days=float(v.get(0, 0)))
                rows.append([d.isoformat(), v.get(3, ''), v.get(4, ''), v.get(5, ''),
                             v.get(6, ''), v.get(7, ''), v.get(8, '')])
            n += 1
            el.clear()
    with io.open(os.path.join(OUT, 'acled_russia_xlsx_2017-2026.csv'), 'w',
                 encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['week_start', 'admin1', 'event_type', 'sub_event_type', 'events',
                    'fatalities', 'population_exposure'])
        w.writerows(rows)
    print('acled xlsx russia rows=%d' % len(rows))


def energy():
    rows = []
    for x in csv.DictReader(io.open(os.path.join(IN, 'energy', 'energy-disruptions.csv'),
                                    encoding='utf-8', errors='replace')):
        if x['country'] == 'Russia':
            rows.append([x['date'], x['location'], x['facility'], x['assetType'],
                         x['damage'], x['repairLowDays'], x['repairHighDays'], x['summary'][:200]])
    with io.open(os.path.join(OUT, 'energy_russia_2022-2026.csv'), 'w',
                 encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['date', 'location', 'facility', 'asset_type', 'damage',
                    'repair_low_days', 'repair_high_days', 'summary'])
        w.writerows(rows)
    print('energy russia rows=%d' % len(rows))


def gdelt():
    rows = []
    p = os.path.join(ROOT, 'work', 'unpacked', 'GEDEvent_v26_1.csv')
    for x in csv.DictReader(io.open(p, encoding='utf-8', errors='replace')):
        if x['country'] == 'Russia (Soviet Union)':
            rows.append([x['date_start'][:10], x['adm_1'], x['type_of_violence'],
                         x['deaths_civilians'], x['best'], x['source_headline'][:150]])
    with io.open(os.path.join(OUT, 'gdelt_russia_1989-2025.csv'), 'w',
                 encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['date_start', 'adm_1', 'type_of_violence', 'deaths_civilians',
                    'best', 'source_headline'])
        w.writerows(rows)
    print('gdelt russia rows=%d' % len(rows))


def gtd():
    rows = []
    p = os.path.join(ROOT, 'work', 'csv', 'gtd_0522.csv')
    for x in csv.DictReader(io.open(p, encoding='utf-8', errors='replace'), delimiter=';'):
        if x['country_txt'] == 'Russia':
            rows.append([x['eventid'], x['iyear'], x['imonth'], x['iday'], x['provstate'],
                         x['city'], x['attacktype1_txt'], x['targtype1_txt'], x['nkill'],
                         x['nwound'], x['summary'][:200]])
    with io.open(os.path.join(OUT, 'gtd_russia_1970-2020.csv'), 'w',
                 encoding='utf-8-sig', newline='') as fh:
        w = csv.writer(fh, delimiter=';')
        w.writerow(['eventid', 'iyear', 'imonth', 'iday', 'provstate', 'city',
                    'attacktype', 'targtype', 'nkill', 'nwound', 'summary'])
        w.writerows(rows)
    print('gtd russia rows=%d' % len(rows))


if __name__ == '__main__':
    os.makedirs(OUT, exist_ok=True)
    acled_weekly()
    acled_xlsx()
    energy()
    gdelt()
    gtd()
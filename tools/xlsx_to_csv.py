#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Конвертер xlsx -> csv (потоковый, без openpyxl).

Запуск:  python -I xlsx_to_csv.py <файл.xlsx> <выходной.csv>
"""
import csv
import io
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def col_idx(ref):
    s = ''.join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def load_shared(z):
    out = []
    with z.open('xl/sharedStrings.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag == NS + 'si':
                out.append(''.join(t.text or '' for t in el.iter(NS + 't')))
                el.clear()
    return out


def main():
    src, dst = sys.argv[1], sys.argv[2]
    z = zipfile.ZipFile(src)
    ss = load_shared(z)
    w = csv.writer(io.open(dst, 'w', encoding='utf-8', newline=''), delimiter=';')
    n = 0
    with z.open('xl/worksheets/sheet1.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag != NS + 'row':
                continue
            vals = {}
            for c in el.findall(NS + 'c'):
                v = c.find(NS + 'v')
                if v is None:
                    continue
                i = col_idx(c.get('r', 'A1'))
                if c.get('t') == 's':
                    k = int(v.text)
                    vals[i] = ss[k] if k < len(ss) else ''
                elif c.get('t') == 'inlineStr':
                    vals[i] = ''.join(t.text or '' for t in c.iter(NS + 't'))
                else:
                    vals[i] = v.text or ''
            if vals:
                w.writerow([vals.get(i, '') for i in range(max(vals) + 1)])
                n += 1
            el.clear()
    print('rows=%d' % n)


if __name__ == '__main__':
    main()
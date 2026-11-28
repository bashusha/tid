#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Просмотр xlsx без openpyxl: имена листов, число строк, заголовок, первые строки.

Запуск:  python -I inspect_xlsx.py <файл.xlsx> [число строк] [--count-only]
"""
import io
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = '{http://schemas.openxmlformats.org/spreadsheetml/2006/main}'


def shared_strings(z, limit=None):
    out = []
    with z.open('xl/sharedStrings.xml') as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag == NS + 'si':
                out.append(''.join(t.text or '' for t in el.iter(NS + 't')))
                el.clear()
                if limit and len(out) >= limit:
                    break
    return out


def col_idx(ref):
    s = ''.join(ch for ch in ref if ch.isalpha())
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def rows(z, sheet, ss, n=5):
    out = []
    with z.open(sheet) as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag == NS + 'row':
                vals = {}
                for c in el.findall(NS + 'c'):
                    v = c.find(NS + 'v')
                    if v is None:
                        continue
                    idx = col_idx(c.get('r', 'A1'))
                    if c.get('t') == 's':
                        i = int(v.text)
                        vals[idx] = ss[i] if i < len(ss) else '?%d' % i
                    else:
                        vals[idx] = v.text
                if vals:
                    w = max(vals) + 1
                    out.append([vals.get(i, '') for i in range(w)])
                    if len(out) >= n:
                        break
                el.clear()
    return out


def count_rows(z, sheet):
    n = 0
    with z.open(sheet) as f:
        while True:
            b = f.read(1 << 22)
            if not b:
                break
            n += b.count(b'<row ')
    return n


def first_row_indices(z, sheet):
    idx = set()
    with z.open(sheet) as f:
        for _, el in ET.iterparse(f, events=('end',)):
            if el.tag == NS + 'row':
                for c in el.findall(NS + 'c'):
                    v = c.find(NS + 'v')
                    if v is not None and c.get('t') == 's':
                        idx.add(int(v.text))
                el.clear()
                break
    return idx


def main():
    p = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5
    count_only = '--count-only' in sys.argv
    z = zipfile.ZipFile(p)
    wb = z.read('xl/workbook.xml').decode('utf-8', 'replace')
    names = [m for m in __import__('re').findall(r'<sheet name="([^"]*)"', wb)]
    print('sheets:', names)
    sheet = 'xl/worksheets/sheet1.xml'
    print('rows:', count_rows(z, sheet))
    if count_only:
        return
    need = max(first_row_indices(z, sheet)) + 1 if first_row_indices(z, sheet) else 500
    ss = shared_strings(z, max(need, 500))
    for r in rows(z, sheet, ss, n):
        print('ROW:', ' | '.join(x[:40] for x in r))


if __name__ == '__main__':
    main()
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Минимальный читатель xlsx на stdlib (без openpyxl/pandas).

Запуск:  python -I xlsx_read.py <file.xlsx> [--sheet N] [--rows K] [--out FILE]
Печатает листы и первые K строк каждого листа в виде TSV.
"""
import io
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
      "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships"}
CELL_RE = re.compile(r"^([A-Z]+)(\d+)$")


def col_index(ref):
    m = CELL_RE.match(ref)
    if not m:
        return 0
    letters, n = 0, 0
    for ch in m.group(1):
        n = n * 26 + (ord(ch) - 64)
    return n - 1


def shared_strings(z):
    try:
        data = z.read("xl/sharedStrings.xml")
    except KeyError:
        return []
    root = ET.fromstring(data)
    out = []
    for si in root.findall("m:si", NS):
        out.append("".join(t.text or "" for t in si.iter(
            "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t")))
    return out


def sheets(z):
    wb = ET.fromstring(z.read("xl/workbook.xml"))
    rels = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
    rmap = {r.get("Id"): r.get("Target") for r in rels}
    out = []
    for sh in wb.find("m:sheets", NS):
        rid = sh.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
        target = rmap.get(rid, "")
        target = target.lstrip("/")
        if not target.startswith("xl/"):
            target = "xl/" + target
        out.append((sh.get("name"), target))
    return out


def rows(z, target, sst, limit):
    root = ET.fromstring(z.read(target))
    data = root.find("m:sheetData", NS)
    if data is None:
        return []
    out = []
    for row in data.findall("m:row", NS):
        cells = {}
        for c in row.findall("m:c", NS):
            ref = c.get("r") or ""
            t = c.get("t")
            v = c.find("m:v", NS)
            isel = c.find("m:is", NS)
            if t == "s" and v is not None:
                val = sst[int(v.text)]
            elif t == "inlineStr" and isel is not None:
                val = "".join(x.text or "" for x in isel.iter(
                    "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}t"))
            elif v is not None:
                val = v.text or ""
            else:
                val = ""
            cells[col_index(ref)] = val
        if cells:
            width = max(cells) + 1
            out.append([cells.get(i, "") for i in range(width)])
        if limit and len(out) >= limit:
            break
    return out


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    only = None
    limit = 12
    out_path = None
    for i, a in enumerate(sys.argv):
        if a == "--sheet":
            only = int(sys.argv[i + 1])
        elif a == "--rows":
            limit = int(sys.argv[i + 1])
        elif a == "--out":
            out_path = sys.argv[i + 1]
    path = args[0]
    targets = []
    if os.path.isdir(path):
        for dirpath, _d, files in os.walk(path):
            for fn in sorted(files):
                if fn.lower().endswith(".xlsx"):
                    targets.append(os.path.join(dirpath, fn))
    else:
        targets = [path]
    z = None
    fh = io.open(out_path, "w", encoding="utf-8") if out_path else sys.stdout
    for t in targets:
        z = zipfile.ZipFile(t)
        sst = shared_strings(z)
        fh.write("=== FILE: %s\n" % os.path.basename(t))
        for idx, (name, target) in enumerate(sheets(z)):
            if only is not None and idx != only:
                continue
            fh.write("### SHEET %d: %s\n" % (idx, name))
            for r in rows(z, target, sst, limit):
                fh.write("\t".join(x.replace("\n", " ") for x in r) + "\n")
            fh.write("\n")
    if out_path:
        fh.close()
        print("written %s (%d files)" % (out_path, len(targets)))


if __name__ == "__main__":
    main()
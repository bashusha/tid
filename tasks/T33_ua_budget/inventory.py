#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Инвентаризация распакованного. Ничего не меняет.

Запуск:  python -I inventory.py <data_root> <out.tsv>
Пишет TSV: категория | архив | файл | расширение | размер.
"""
import io
import os
import sys

CATS = ("laws", "drafts", "exec_monthly")


def main():
    root, out = sys.argv[1], sys.argv[2]
    rows = []
    for cat in CATS:
        catdir = os.path.join(root, cat)
        if not os.path.isdir(catdir):
            continue
        for arc in sorted(os.listdir(catdir)):
            arcpath = os.path.join(catdir, arc)
            if not os.path.isdir(arcpath):
                continue
            for dirpath, _dirs, files in os.walk(arcpath):
                for fn in files:
                    p = os.path.join(dirpath, fn)
                    ext = os.path.splitext(fn)[1].lower() or "(нет)"
                    rows.append((cat, arc, os.path.relpath(p, arcpath), ext,
                                 os.path.getsize(p)))
    with io.open(out, "w", encoding="utf-8") as fh:
        fh.write("cat\tarchive\tfile\text\tsize\n")
        for r in rows:
            fh.write("\t".join(str(x) for x in r) + "\n")
    exts = {}
    for r in rows:
        exts[r[3]] = exts.get(r[3], 0) + 1
    print("файлов: %d" % len(rows))
    for e in sorted(exts, key=lambda k: -exts[k]):
        print("  %-8s %d" % (e, exts[e]))


if __name__ == "__main__":
    main()
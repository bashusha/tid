#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Извлечение текста из docx (stdlib). Ничего не меняет.

Запуск:  python -I docx_text.py <file.docx|dir> <out.txt> [max_chars]
"""
import io
import os
import re
import sys
import zipfile
import xml.etree.ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def text_of(path):
    z = zipfile.ZipFile(path)
    root = ET.fromstring(z.read("word/document.xml"))
    out = []
    for p in root.iter(W + "p"):
        buf = "".join(t.text or "" for t in p.iter(W + "t"))
        if buf.strip():
            out.append(buf)
    return "\n".join(out)


def main():
    src, out = sys.argv[1], sys.argv[2]
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 4000
    targets = []
    if os.path.isdir(src):
        for dp, _d, fs in os.walk(src):
            for fn in sorted(fs):
                if fn.lower().endswith(".docx"):
                    targets.append(os.path.join(dp, fn))
    else:
        targets = [src]
    fh = io.open(out, "w", encoding="utf-8")
    for t in targets:
        fh.write("=== %s\n" % os.path.basename(t))
        fh.write(text_of(t)[:limit] + "\n\n")
    fh.close()
    print("written %s (%d)" % (out, len(targets)))


if __name__ == "__main__":
    main()
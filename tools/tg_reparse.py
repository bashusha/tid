#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Переразбор сохранённых страниц t.me/s с полным datetime.

Запуск:  python -I tools/tg_reparse.py data/tg
"""
import csv
import io
import os
import re
import sys
import html


def clean(s):
    s = re.sub(r'<br\s*/?>', '\n', s)
    s = re.sub(r'<[^>]+>', '', s)
    return html.unescape(s).strip()


def parse(html_text):
    out = []
    for m in re.finditer(r'<div class="tgme_widget_message[^"]*"[^>]*data-post="([^"]+)"', html_text):
        post = m.group(1)
        start = m.start()
        nxt = html_text.find('tgme_widget_message_wrap', start + 10)
        block = html_text[start:nxt if nxt > 0 else start + 8000]
        idm = re.search(r'/(\d+)$', post)
        if not idm:
            continue
        dm = re.search(r'<time datetime="([^"]+)"', block)
        dt = dm.group(1)[:19].replace("T", " ") if dm else ""
        tm = re.search(r'tgme_widget_message_text[^>]*>(.*?)</div>', block, re.S)
        out.append((idm.group(1), dt, clean(tm.group(1)) if tm else ""))
    return out


def main():
    root = sys.argv[1]
    for ch in sorted(os.listdir(root)):
        d = os.path.join(root, ch)
        if not os.path.isdir(d):
            continue
        rows, seen = [], set()
        for f in sorted(os.listdir(d)):
            if not re.match(r'p\d+\.html$', f):
                continue
            ht = io.open(os.path.join(d, f), encoding="utf-8", errors="replace").read()
            for mid, dt, text in parse(ht):
                if mid in seen:
                    continue
                seen.add(mid)
                rows.append((mid, dt, text))
        with io.open(os.path.join(d, "messages.csv"), "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["msg_id", "datetime", "text"])
            w.writerows(rows)
        print("%s: %d" % (ch, len(rows)))


if __name__ == "__main__":
    main()
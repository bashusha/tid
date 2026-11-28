#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Поиск каналов в каталоге tgsearch.org (только GET).

Запуск:
    python -I tools/tgsearch_search.py <out.json> --file queries.txt
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def get(url):
    p = subprocess.run(["curl", "-sL", "--max-time", "30", "-A", UA, url],
                       capture_output=True)
    return p.stdout.decode("utf-8", "replace")


def parse(html):
    rows = []
    for m in re.finditer(r'<div class="channel-card">(.*?)</div></div></div>', html,
                         re.S):
        blk = m.group(1)
        t = re.search(r'channel-card__title"><a href="([^"]+)">(.*?)</a>', blk)
        o = re.search(r'channel-card__options">(.*?)</ul>', blk, re.S)
        d = re.search(r'channel-card__description">(.*?)</div>', blk, re.S)
        user = ""
        subs = ""
        if o:
            items = re.findall(r"<li>(.*?)</li>", o.group(1), re.S)
            for it in items:
                it = re.sub(r"<[^>]+>", "", it).strip()
                if it.startswith("@"):
                    user = it[1:]
                elif it:
                    subs = it
        rows.append({
            "title": re.sub(r"\s+", " ", t.group(2)).strip() if t else "",
            "url": "https://tgsearch.org" + t.group(1) if t else "",
            "username": user,
            "subs": subs,
            "desc": re.sub(r"\s+", " ", d.group(1)).strip() if d else "",
        })
    return rows


def main():
    out = sys.argv[1]
    rest = sys.argv[2:]
    if rest and rest[0] == "--file":
        queries = [l.strip() for l in io.open(rest[1], encoding="utf-8")
                   if l.strip()]
    else:
        queries = rest
    allrows = []
    for q in queries:
        html = get("https://tgsearch.org/search?query="
                   + urllib.parse.quote(q))
        rows = parse(html)
        for r in rows:
            r["query"] = q
        allrows.extend(rows)
        print("%s -> %d" % (q, len(rows)), file=sys.stderr)
        time.sleep(1.0)
    json.dump(allrows, io.open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
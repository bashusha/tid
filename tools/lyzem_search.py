#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Поиск кандидатов в Telegram-каналах через lyzem.com (только GET).

Запуск:
    python -I tools/lyzem_search.py <out.json> "запрос1" "запрос2" ...
Вывод: JSON [{query, url, title, descr}]
"""
import io
import json
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def fetch(url):
    req = urllib.request.Request(url, headers={
        "User-Agent": UA,
        "Accept-Language": "ru-RU,ru;q=0.9",
    })
    with urllib.request.urlopen(req, timeout=30, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def parse(html):
    out = []
    for m in re.finditer(
            r'<p class="search-result-title">\s*<a href="(https://t\.me/[^"]+)">\s*(.*?)\s*</a>',
            html, re.S):
        url, title = m.group(1), re.sub(r"\s+", " ", m.group(2)).strip()
        tail = html[m.end():m.end() + 1200]
        d = re.search(r'<p class="search-result-descr">.*?<a[^>]*>\s*(.*?)\s*</a>',
                      tail, re.S)
        descr = re.sub(r"\s+", " ", d.group(1)).strip() if d else ""
        out.append({"url": url, "title": title, "descr": descr})
    return out


def main():
    out_path = sys.argv[1]
    queries = sys.argv[2:]
    allrows = []
    for q in queries:
        url = ("https://lyzem.com/search?f=groups&per-page=100&q="
               + urllib.parse.quote(q))
        try:
            html = fetch(url)
        except Exception as e:  # noqa: BLE001
            print("ERR %s %s" % (q, e), file=sys.stderr)
            continue
        rows = parse(html)
        for r in rows:
            r["query"] = q
        allrows.extend(rows)
        print("%s -> %d" % (q, len(rows)), file=sys.stderr)
        time.sleep(1.5)
    with io.open(out_path, "w", encoding="utf-8") as f:
        json.dump(allrows, f, ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
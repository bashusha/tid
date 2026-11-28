#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Поиск через DuckDuckGo HTML (через r.jina.ai), только GET.

Запуск:
    python -I tools/ddg_search.py <outdir> <query1> <query2> ...
Сохраняет <outdir>/<n>.md и <outdir>/<n>.json
"""
import io
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse


def extract(md):
    rows = []
    # blocks: ## [title](url) ... until next ## or []
    parts = re.split(r"\n(?=## \[)", md)
    for p in parts:
        m = re.match(r"## \[(.*?)\]\((.*?)\)", p)
        if not m:
            continue
        title, url = m.group(1), m.group(2)
        dec = urllib.parse.unquote(url)
        users = re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", dec)
        if not users:
            continue
        snippet = re.sub(r"\[!\[.*?\]\(.*?\)\]\(.*?\)", "", p)
        snippet = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", snippet)
        snippet = re.sub(r"\s+", " ", snippet).strip()
        for u in dict.fromkeys(users):
            rows.append({"username": u, "title": title,
                         "snippet": snippet[:300], "url": dec})
    return rows


def fetch(url):
    p = subprocess.run(["curl", "-sL", "--max-time", "60", url],
                       capture_output=True)
    return p.stdout.decode("utf-8", "replace")


def main():
    outdir = sys.argv[1]
    rest = sys.argv[2:]
    if rest and rest[0] == "--file":
        queries = [l.strip() for l in
                   io.open(rest[1], encoding="utf-8") if l.strip()]
    else:
        queries = rest
    os.makedirs(outdir, exist_ok=True)
    idx = []
    n = 0
    for q in queries:
        n += 1
        src = "https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(q)
        try:
            md = fetch("https://r.jina.ai/" + src)
        except Exception as e:  # noqa: BLE001
            print("ERR %s %s" % (q, e), file=sys.stderr)
            continue
        io.open(os.path.join(outdir, "%02d.md" % n), "w",
                encoding="utf-8").write(md)
        rows = extract(md)
        for r in rows:
            r["query"] = q
        json.dump(rows, io.open(os.path.join(outdir, "%02d.json" % n), "w",
                                encoding="utf-8"), ensure_ascii=False, indent=1)
        idx.append({"n": n, "query": q, "rows": len(rows),
                    "chars": len(md)})
        print("%02d %s -> %d rows, %d chars" % (n, q, len(rows), len(md)),
              file=sys.stderr)
        time.sleep(4.0)
    json.dump(idx, io.open(os.path.join(outdir, "index.json"), "w",
                           encoding="utf-8"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
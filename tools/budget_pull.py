#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Выгрузка наборов «Электронного бюджета» (budget.gov.ru/epbs/registry).

Только GET. Без сторонних библиотек. Пишет каждую страницу сразу — падение не
уничтожает уже скачанное. При повторном запуске докачивает с последней страницы.

Терминал:
    python tools/budget_pull.py pull 7710568760-PRBUDLAWSUBMOVSR work/exogenous/vedomstvennaya
    python tools/budget_pull.py flatten work/exogenous/vedomstvennaya

Ноутбук: скопировать файл в ячейку, затем pull(...) / flatten(...).
"""
import csv
import io
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.request

BASE = "https://budget.gov.ru/epbs/registry"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def get(url, timeout=60, tries=4):
    last = None
    for k in range(tries):
        try:
            req = urllib.request.Request(
                url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout, context=CTX) as r:
                raw = r.read().decode("utf-8", "replace")
            try:
                return json.loads(raw)
            except ValueError:
                return {"_raw": raw}
        except Exception as e:  # noqa: BLE001
            last = e
            time.sleep(2 + 3 * k)
    raise last


def rows_of(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in ("data", "Data", "items", "results", "rows", "_items"):
            v = obj.get(k)
            if isinstance(v, list):
                return v
            if isinstance(v, dict):
                for k2 in ("data", "items", "results", "rows"):
                    if isinstance(v.get(k2), list):
                        return v[k2]
    return []


def pull(code, outbase, page_size=1000, delay=0.3):
    rawdir = outbase + "_pages"
    os.makedirs(rawdir, exist_ok=True)
    os.makedirs(os.path.dirname(outbase) or ".", exist_ok=True)
    have = {int(f[1:5]) for f in os.listdir(rawdir)
            if re_match(f)}
    page = max(have) + 1 if have else 1
    print("уже сохранено страниц: %d, продолжаю с %d" % (len(have), page))
    empty_streak = 0
    while page <= 100000:
        p = os.path.join(rawdir, "p%04d.json" % page)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            page += 1
            continue
        url = "%s/%s/data?pageSize=%d&pageNum=%d" % (BASE, code, page_size, page)
        obj = get(url)
        rows = rows_of(obj)
        with io.open(p, "w", encoding="utf-8") as fh:
            json.dump(obj, fh, ensure_ascii=False)
        if not rows:
            print("страница %d пуста — конец" % page)
            break
        print("page %d: %d rows" % (page, len(rows)))
        page += 1
        time.sleep(delay)
    print("готово. flatten -> %s.csv" % outbase)


def re_match(f):
    import re
    return re.match(r"p\d{4}\.json$", f)


def flatten(outbase):
    rawdir = outbase + "_pages"
    files = sorted(f for f in os.listdir(rawdir) if re_match(f))
    rows = []
    for f in files:
        obj = json.load(io.open(os.path.join(rawdir, f), encoding="utf-8"))
        rows.extend(rows_of(obj))
    keys = []
    for r in rows:
        if isinstance(r, dict):
            for k in r:
                if k not in keys:
                    keys.append(k)
    with io.open(outbase + ".csv", "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=keys, delimiter=";")
        w.writeheader()
        for r in rows:
            w.writerow({k: r.get(k, "") for k in keys})
    print("строк %d -> %s.csv" % (len(rows), outbase))


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "pull":
        size = int(sys.argv[4]) if len(sys.argv) > 4 else 1000
        pull(sys.argv[2], sys.argv[3], page_size=size)
    elif cmd == "flatten":
        flatten(sys.argv[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
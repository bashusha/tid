#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Выгрузка «Электронного бюджета» под VPN (федеральный 03/04 по кварталам).

Только GET, stdlib. Пишет каждую страницу сразу (resume). Запуск из терминала
под VPN (budget.gov.ru / elbudget.ru вне allowlist AGENTS.md — запускает
заказчик; скрипт — инструмент, не сетевое правило):

    python -I tools/budget_rf_vpn_pull.py catalog
    python -I tools/budget_rf_vpn_pull.py pull <code> work/budget_rf/federal_03_04
    python -I tools/budget_rf_vpn_pull.py flatten work/budget_rf/federal_03_04

catalog — список наборов реестра (ищем «федеральн» + «03/04»/«ведомствен»);
pull — постранично (1000), resume; flatten — CSV с BOM, «;».
"""
import csv
import io
import json
import os
import re
import ssl
import sys
import time
import urllib.request

BASES = ("https://budget.gov.ru/epbs/registry",
         "https://elbudget.ru/epbs/registry")
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def get(url, timeout=60, tries=3):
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


def catalog():
    for base in BASES:
        try:
            obj = get(base + "?pageSize=1000&pageNum=1")
            rows = rows_of(obj)
            print("база:", base, "| наборов:", len(rows))
            for r in rows:
                if not isinstance(r, dict):
                    continue
                name = " ".join(str(r.get(k, "")) for k in
                                ("name", "Name", "title", "Title", "fullName"))
                code = r.get("code", r.get("Code", ""))
                if any(w in name.lower() for w in
                       ("федеральн", "ведомствен", "03/04", "бюджет")):
                    print(" ", code, "|", name[:120])
            return
        except Exception as e:  # noqa: BLE001
            print("база не отвечает:", base, e)
    print("ни одна база не открылась — проверьте VPN")


def pull(code, outbase, page_size=1000, delay=0.3):
    rawdir = outbase + "_pages"
    os.makedirs(rawdir, exist_ok=True)
    have = {int(f[1:5]) for f in os.listdir(rawdir)
            if re.match(r"p\d{4}\.json$", f)}
    page = max(have) + 1 if have else 1
    print("страниц сохранено: %d, продолжаю с %d" % (len(have), page))
    base = BASES[0]
    while page <= 100000:
        p = os.path.join(rawdir, "p%04d.json" % page)
        if os.path.exists(p) and os.path.getsize(p) > 0:
            page += 1
            continue
        obj = get("%s/%s/data?pageSize=%d&pageNum=%d"
                  % (base, code, page_size, page))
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


def flatten(outbase):
    rawdir = outbase + "_pages"
    files = sorted(f for f in os.listdir(rawdir)
                   if re.match(r"p\d{4}\.json$", f))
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
    if len(sys.argv) < 2:
        print(__doc__)
        return
    cmd = sys.argv[1]
    if cmd == "catalog":
        catalog()
    elif cmd == "pull" and len(sys.argv) >= 4:
        pull(sys.argv[2], sys.argv[3])
    elif cmd == "flatten" and len(sys.argv) >= 3:
        flatten(sys.argv[2])
    else:
        print(__doc__)


if __name__ == "__main__":
    main()
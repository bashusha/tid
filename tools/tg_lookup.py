#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Поиск по выгруженным каналам: подтверждение события по дате/слову.

Запуск:
    python -I tools/tg_lookup.py "БПЛА" 2026-11-25
    python -I tools/tg_lookup.py --chan insurancenew "выплат"
"""
import csv
import glob
import io
import os
import sys

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "tg")


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    args = sys.argv[1:]
    chan = None
    if "--chan" in args:
        chan = args[args.index("--chan") + 1]
        args = [a for i, a in enumerate(args) if i not in (args.index("--chan"), args.index("--chan") + 1)]
    kw = args[0].upper() if args else ""
    day = args[1] if len(args) > 1 else ""
    pats = sorted(glob.glob(os.path.join(ROOT, "*", "messages.csv")))
    n = 0
    for p in pats:
        ch = os.path.basename(os.path.dirname(p))
        if chan and ch != chan:
            continue
        for r in csv.DictReader(io.open(p, encoding="utf-8-sig"), delimiter=";"):
            dt = r.get("datetime", "")
            text = r.get("text", "") or ""
            if day and not dt.startswith(day):
                continue
            if kw and kw not in text.upper():
                continue
            print("%s | %s | %s" % (ch, dt, text.replace("\n", " ")[:180]))
            n += 1
            if n >= 200:
                print("... (лимит 200)")
                return
    print("найдено: %d" % n)


if __name__ == "__main__":
    main()
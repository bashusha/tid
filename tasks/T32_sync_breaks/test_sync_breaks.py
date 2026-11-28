#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T32 (синхронизация break'ов v2).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T32_sync_breaks/test_sync_breaks.py
(из корня стенда, системный python). Проверяет: замороженные входы; 5 CSV
work/sync2 (колонки, tau/logml); pre-registration в sync_verdict.md; 4 исхода;
воспроизводимость (перегон sync_breaks.py → breaks_alerts_weekly.csv
бит-в-бит). Кода расчёта ответа нет.
"""
import hashlib
import io
import subprocess
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
SYNC = PROJECT / "work" / "sync2"
BUILD = PROJECT / "tasks" / "T32_sync_breaks" / "sync_breaks.py"
VENV = STEND / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/index2/sync_weekly.csv": "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f",
    "projects/2026-11_ru-terrorism/work/index2/base2_week.csv": "18a1f4fe356215a12f90c72ca74cf70a6695fa097b665b9112645f507e0da56a",
    "projects/2026-11_ru-terrorism/work/index2/base2_day.csv": "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88",
    "projects/2026-11_ru-terrorism/work/series2/layer_day.csv": "9c4de62fab8f2281411a9990551e8e7be8028ba4754d92f14437dcdf20136800",
    "projects/2026-11_ru-airspace/work/synthetic/airport_closures.csv": "b2d1e01b5c0e09327a9932e7dffd8e8dd04f75d945388d8d3711d27e5850afec",
}

CSV_COLS = {
    "breaks_alerts_weekly.csv": ["series", "tau", "kind", "logml"],
    "breaks_total_weekly.csv": ["series", "tau", "kind", "logml"],
    "breaks_total_quarterly.csv": ["series", "tau", "kind", "logml"],
    "breaks_radar_weekly.csv": ["series", "tau", "kind", "logml"],
    "airports_episode_rate.csv": ["week", "starts"],
}

problems = []


def check(cond, msg):
    if not cond:
        problems.append(msg)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


for rel, want in INPUT_HASHES.items():
    p = STEND / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

import csv  # noqa: E402

for name, cols in CSV_COLS.items():
    p = SYNC / name
    check(p.exists(), "артефакт отсутствует: " + name)
    if p.exists():
        with io.open(p, encoding="utf-8-sig") as f:
            rd = csv.DictReader(f, delimiter=";")
            got = rd.fieldnames or []
            rows = list(rd)
        check(got == cols, name + ": колонки %s != %s" % (got, cols))
        check(len(rows) > 0, name + ": пуст")

verdict = SYNC / "sync_verdict.md"
check(verdict.exists() and verdict.stat().st_size > 1500,
      "sync_verdict.md отсутствует или мал")
if verdict.exists():
    v = io.open(verdict, encoding="utf-8").read()
    for w in ("pre-registration", "2024-08", "2026-05-30", "не определено"):
        check(w in v, "sync_verdict: нет %r" % w)

bt = SYNC / "breaks_alerts_weekly.csv"
if bt.exists():
    h_before = sha(bt)
    r = subprocess.run([str(VENV), "-I", str(BUILD)], capture_output=True,
                       text=True, cwd=str(STEND))
    check(r.returncode == 0, "sync_breaks exit %d: %s"
          % (r.returncode, r.stderr[-300:]))
    check(h_before == sha(bt),
          "воспроизводимость: breaks_alerts_weekly.csv изменился")
else:
    check(False, "воспроизводимость: breaks_alerts_weekly.csv отсутствует")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
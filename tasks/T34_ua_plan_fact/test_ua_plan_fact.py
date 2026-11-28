#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T34 (UA: план против факта по кварталам).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T34_ua_plan_fact/test_ua_plan_fact.py
(из корня стенда, системный python). Проверяет: структуру
work/ua_budget/plan_fact_quarters.csv (год;квартал;показатель;план;факт;разница),
пины (2022–2026 + проект 2027), REPORT.md ≥ 2 КБ, воспроизводимость
(перегон build_ua_plan_fact.py на .venv → CSV бит-в-бит). Кода расчёта нет.
"""
import csv
import hashlib
import io
import subprocess
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
OUT = PROJECT / "work" / "ua_budget"
BUILD = PROJECT / "tasks" / "T34_ua_plan_fact" / "build_ua_plan_fact.py"
VENV = STEND / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(STEND))

PINS = {
    ("2022", "доходы"): 1251.8, ("2022", "расходы"): 1746.9,
    ("2022", "оборона"): 700.6,
    ("2025", "доходы"): 2712.9, ("2025", "расходы"): 3639.3,
    ("2025", "оборона"): 2027.7,
    ("2026", "доходы"): 4124.5, ("2026", "расходы"): 4795.3,
    ("2026", "оборона"): 2818.1,
    ("2027", "доходы"): 5648.0, ("2027", "расходы"): 7272.0,
    ("2027", "дефицит"): 1666.1,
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


p = OUT / "plan_fact_quarters.csv"
check(p.exists(), "plan_fact_quarters.csv отсутствует")
if p.exists():
    with io.open(p, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        rows = list(rd)
    check(cols[:6] == ["year", "quarter", "indicator", "plan", "fact", "diff"],
          "колонки %s" % cols[:6])
    got = {(r["year"], r["indicator"]): float(r["fact"])
           for r in rows if r.get("fact")}
    for (y, ind), want in PINS.items():
        check((y, ind) in got and abs(got[(y, ind)] - want) < 0.15,
              "пин %s %s: %s != %s" % (y, ind, got.get((y, ind)), want))
    rep = PROJECT / "tasks" / "T34_ua_plan_fact" / "REPORT.md"
    check(rep.exists() and rep.stat().st_size >= 2000,
          "REPORT.md отсутствует или < 2 КБ")

if (OUT / "plan_fact_quarters.csv").exists() and BUILD.exists():
    h_before = sha(OUT / "plan_fact_quarters.csv")
    r = subprocess.run([str(VENV), "-I", str(BUILD)], capture_output=True,
                       text=True, cwd=str(STEND))
    check(r.returncode == 0, "build exit %d: %s" % (r.returncode, r.stderr[-300:]))
    check(h_before == sha(OUT / "plan_fact_quarters.csv"),
          "воспроизводимость: plan_fact_quarters.csv изменился")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
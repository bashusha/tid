#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка банка моделей T31a/T31b/T31c (общая).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T31a_model_poisson/test_models_bank.py
(из корня стенда, системный python). Проверяет: замороженные входы (index2 ×5,
events2.py); для каждой модели (poisson/markov/hawkes): fit.json (модель,
параметры, хеш входа, дата), backtest.csv (rolling 2024–2025, PIT ∈ [0,1]),
REPORT.md ≥ 2 КБ. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import json
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
MODELS = PROJECT / "work" / "models"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/index2/base2_day.csv": "107b01b58ff84e093f43822c143872082ec0e14b22bcb0e90d0dfa0ad465eb88",
    "projects/2026-11_ru-terrorism/work/index2/sync_weekly.csv": "2b197cbaa3844c61b9b29cd528e1b6ce0dba1bec8f59ca1b4f2fc5232620fe9f",
    "projects/2026-11_ru-terrorism/work/index2/fragments.csv": "b501088b3086d98727309e4034da04ddbe9f827f1aaccc88b81a4337603c3f7f",
    "projects/2026-11_ru-terrorism/work/index2/base2_week.csv": "18a1f4fe356215a12f90c72ca74cf70a6695fa097b665b9112645f507e0da56a",
    "projects/2026-11_ru-terrorism/work/index2/index_types.csv": "0486e7b4543beaf983518d3f237521b34055a85a2b1a7c94199670fab2c4d347",
    "tdlib/events2.py": "26c3561186bf2799a3bb890713311adb17571ee308996313f9b430f09cefbc72",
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

for name in ("poisson", "markov", "hawkes", "nb", "hier", "trends"):
    d = MODELS / name
    check(d.exists(), "каталог модели отсутствует: " + name)
    if not d.exists():
        continue
    fit = d / "fit.json"
    check(fit.exists(), name + ": fit.json отсутствует")
    if fit.exists():
        j = json.loads(io.open(fit, encoding="utf-8").read())
        check("model" in j and "params" in j, name + ": fit.json без model/params")
        check("input_sha" in j, name + ": fit.json без input_sha")
    bt = d / "backtest.csv"
    check(bt.exists(), name + ": backtest.csv отсутствует")
    if bt.exists():
        with io.open(bt, encoding="utf-8-sig") as f:
            rd = csv.DictReader(f, delimiter=";")
            cols = rd.fieldnames or []
            rows = list(rd)
        check("pit" in cols and "year" in cols, name + ": backtest без year/pit")
        pits = [float(r["pit"]) for r in rows if r.get("pit")]
        check(pits and all(0.0 <= p <= 1.0 for p in pits),
              name + ": PIT вне [0,1]")
        years = {r["year"] for r in rows}
        check({"2024", "2025"} <= years, name + ": backtest без 2024/2025")
    rep = d / "REPORT.md"
    check(rep.exists() and rep.stat().st_size >= 2000,
          name + ": REPORT.md отсутствует или < 2 КБ")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
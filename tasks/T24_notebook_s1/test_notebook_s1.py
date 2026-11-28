#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T24 (ноутбук, блок S1 «Данные»).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T24_notebook_s1/test_notebook_s1.py
(из корня стенда). Проверяет: замороженные входы (ряды series2); структуру
ноутбука (метки ячеек в порядке, 6 структурных маркеров × 6 ячеек); ячейки-
файлы (первая строка — метка); артефакты work/notebook_s1 (8 файлов, view_s1.html
с режимом); пины aggregates.json (события/территории/недели/режимы/слои/типы/
топ); воспроизводимость (перегон s1_save1 → aggregates.json бит-в-бит; перегон
s1_check1 → exit 0 «все пройдены»). Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import json
import subprocess
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
NB = PROJECT / "notebook" / "S1"
CELLS = NB / "cells"
OUT = PROJECT / "work" / "notebook_s1"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/series2/base_day.csv": "12bbcc5e23927a21eef715ed35f607be06d2a0bbb792a6344e0fda1d40ed93bd",
    "projects/2026-11_ru-terrorism/work/series2/base_week_v2.csv": "ba53643c4fddf7148c1b40ce02c8be3327eb608036b47e747cd9a82f333ef568",
    "projects/2026-11_ru-terrorism/work/series2/layer_day.csv": "9c4de62fab8f2281411a9990551e8e7be8028ba4754d92f14437dcdf20136800",
}

CELLS_ORDER = ["import1", "load1", "prep1", "check1", "save1", "plot1"]
STRUCT_MARKERS = ("**Что делаем**", "**Актуарный смысл**",
                  "**Как смотреть результат**", "**Результат прогона**",
                  "**Что увидели**", "**Дальше**")
ARTIFACTS = ["daily_total.csv", "monthly_total.csv", "monthly_by_layer.csv",
             "top_territories.csv", "types.csv", "regime_split.csv",
             "aggregates.json", "view_s1.html"]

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

md = NB / "S1_data.md"
check(md.exists() and md.stat().st_size > 8000,
      "S1_data.md отсутствует или слишком мал")
txt = io.open(md, encoding="utf-8").read() if md.exists() else ""
pos = -1
for sem in CELLS_ORDER:
    label = "### s1.%s v1." % sem
    i = txt.find(label)
    check(i > pos, "метка ячейки отсутствует или порядок нарушен: " + label)
    if i > pos:
        pos = i
for marker in STRUCT_MARKERS:
    check(txt.count(marker) == 6, "структурный маркер %r: %d != 6"
          % (marker, txt.count(marker)))
check("# s1.import1 v1" in txt and "# s1.plot1 v1" in txt,
      "метки ячеек в коде S1_data.md отсутствуют")

for sem in CELLS_ORDER:
    f = CELLS / ("s1_%s.py" % sem)
    check(f.exists(), "ячейка-файл отсутствует: " + f.name)
    if f.exists():
        first = io.open(f, encoding="utf-8").readline().strip()
        check(first == "# s1.%s v1" % sem,
              "первая строка %s: %r" % (f.name, first))

for name in ARTIFACTS:
    p = OUT / name
    check(p.exists(), "артефакт отсутствует: " + name)
view = OUT / "view_s1.html"
if view.exists():
    vtxt = io.open(view, encoding="utf-8").read()
    check(view.stat().st_size > 30000, "view_s1.html слишком мал")
    check("режим" in vtxt and "2026-05-30" in vtxt, "view_s1.html без режима")

agg = json.loads(io.open(OUT / "aggregates.json", encoding="utf-8").read())
check(agg["base_day_events"] == 9159, "aggregates: base_day_events != 9159")
check(agg["base_day_rows"] == 3262, "aggregates: base_day_rows != 3262")
check(agg["base_day_territories"] == 28, "aggregates: territories != 28")
check(agg["iso_weeks"] == 157, "aggregates: iso_weeks != 157")
check(agg["regime"]["ratio26"] == 2.94, "aggregates: ratio26 != 2.94")
check(agg["regime"]["ratio12"] == 3.32, "aggregates: ratio12 != 3.32")
check(agg["regime"]["before26_mean"] == 7.886, "aggregates: before26_mean")
check(agg["regime"]["after26_mean"] == 23.165, "aggregates: after26_mean")
check(agg["layers"] == {"official_base": 9159, "radar": 25593,
                        "independent": 203}, "aggregates: layers")
check(agg["top_territories"][0] == ["Белгородская область", 3061],
      "aggregates: top0 != Белгород 3061")
check(agg["types"]["бпла"] == 5644 and agg["types"]["ракетная"] == 3485,
      "aggregates: types бпла/ракетная")

with io.open(OUT / "regime_split.csv", encoding="utf-8-sig") as f:
    rs = list(csv.DictReader(f, delimiter=";"))
check(len(rs) == 5, "regime_split строк != 5")
row26 = [r for r in rs if r["period"] == "2026 с 2026-05-30"]
check(row26 and row26[0]["events"] == "4216"
      and row26[0]["mean_per_day"] == "23.165",
      "regime_split: строка 2026-с-режимом неверна")

h_before = sha(OUT / "aggregates.json")
r1 = subprocess.run([sys.executable, "-I", str(CELLS / "s1_save1.py")],
                    capture_output=True, text=True)
check(r1.returncode == 0, "s1_save1 exit %d: %s"
      % (r1.returncode, r1.stderr[-300:]))
h_after = sha(OUT / "aggregates.json")
check(h_before == h_after, "save1 недетерминирован (aggregates.json изменился)")
r2 = subprocess.run([sys.executable, "-I", str(CELLS / "s1_check1.py")],
                    capture_output=True, text=True)
check(r2.returncode == 0, "s1_check1 exit %d: %s"
      % (r2.returncode, r2.stderr[-300:]))
check("все пройдены" in r2.stdout, "s1.check1 не подтвердил инварианты")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

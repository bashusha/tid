#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T25 (ноутбук S1 как S1.ipynb, Plotly).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T25_notebook_ipynb/test_notebook_ipynb.py
(из корня стенда, системный python — читает ipynb как JSON). Проверяет:
замороженные входы; валидность ipynb; порядок меток ячеек; исполненность
(execution_count + outputs); 4 plotly-фигуры; independent на отдельной панели;
отсутствие matplotlib; markdown-маркеры формата; пины в тексте; пины
aggregates.json. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import json
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
NB = PROJECT / "notebook" / "S1" / "S1.ipynb"
OUT = PROJECT / "work" / "notebook_s1"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/series2/base_day.csv": "12bbcc5e23927a21eef715ed35f607be06d2a0bbb792a6344e0fda1d40ed93bd",
    "projects/2026-11_ru-terrorism/work/series2/base_week_v2.csv": "ba53643c4fddf7148c1b40ce02c8be3327eb608036b47e747cd9a82f333ef568",
    "projects/2026-11_ru-terrorism/work/series2/layer_day.csv": "9c4de62fab8f2281411a9990551e8e7be8028ba4754d92f14437dcdf20136800",
    "projects/2026-11_ru-terrorism/work/notebook_s1/aggregates.json": "2f5b119c426fe3dea72431e62c9c54b4ff882456eeeb44b21c3cb2d91eac098c",
}

CELL_LABELS = ["# s1.import1 v1", "# s1.load1 v1", "# s1.prep1 v1",
               "# s1.check1 v1", "# s1.save1 v1", "# s1.plot1 v2",
               "# s1.plot2 v1", "# s1.plot3 v1", "# s1.plot4 v1"]
MD_MARKERS = ("Что делаем", "Актуарный смысл", "Как смотреть результат",
              "Результат прогона", "Что увидели", "Дальше")
MD_PINS = ("9 159", "2.94", "2026-05-30", "28 территори")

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

check(NB.exists() and NB.stat().st_size > 100000,
      "S1.ipynb отсутствует или слишком мал (< 100 КБ)")
nb = json.loads(io.open(NB, encoding="utf-8").read()) if NB.exists() else None
if nb is not None:
    check(nb.get("nbformat", 0) >= 4, "ipynb: nbformat < 4")
    check("python" in str(nb.get("metadata", {}).get("kernelspec", {}))
          .lower(), "ipynb: kernelspec не python")
    cells = nb.get("cells", [])
    codes = [c for c in cells if c.get("cell_type") == "code"]
    mds = [c for c in cells if c.get("cell_type") == "markdown"]
    check(len(codes) >= 9, "ipynb: code-ячеек %d, ожидалось >= 9" % len(codes))
    check(len(mds) >= 12, "ipynb: markdown-ячеек %d, ожидалось >= 12"
          % len(mds))

    src = "\n".join("".join(c.get("source", [])) for c in codes)
    mdtext = "\n".join("".join(c.get("source", [])) for c in mds)

    pos = -1
    for label in CELL_LABELS:
        i = src.find(label)
        check(i > pos, "метка ячейки отсутствует или порядок нарушен: " + label)
        if i > pos:
            pos = i
    for marker in MD_MARKERS:
        check(mdtext.count(marker) >= 6,
              "markdown-маркер %r: %d < 6" % (marker, mdtext.count(marker)))
    for pin in MD_PINS:
        check(pin in mdtext, "markdown: нет пина %r" % pin)

    executed = [c for c in codes
                if c.get("execution_count") is not None]
    check(len(executed) == len(codes),
          "ipynb: не все code-ячейки исполнены (%d/%d)"
          % (len(executed), len(codes)))
    with_outputs = [c for c in codes if c.get("outputs")]
    check(len(with_outputs) >= 8,
          "ipynb: code-ячеек с outputs %d < 8" % len(with_outputs))

    plotly_cells = [c for c in codes if "plotly" in "".join(
        c.get("source", []))]
    check(len(plotly_cells) >= 4,
          "ipynb: plotly-ячейки %d < 4" % len(plotly_cells))
    plotly_outputs = 0
    for c in codes:
        for o in c.get("outputs", []):
            data = (o.get("data") or {})
            if "application/vnd.plotly.v1+json" in data:
                plotly_outputs += 1
                break
    check(plotly_outputs >= 4,
          "ipynb: plotly-выводов %d < 4" % plotly_outputs)

    plot3 = ""
    for c in codes:
        s = "".join(c.get("source", []))
        if "# s1.plot3 v1" in s:
            plot3 = s
    check("independent" in plot3, "plot3: нет independent")
    check(("make_subplots" in plot3 or "secondary_y" in plot3
           or "secondary" in plot3),
          "plot3: independent не на отдельной панели/оси (нет make_subplots/"
          "secondary_y)")
    check("import matplotlib" not in src and "matplotlib.pyplot" not in src,
          "ipynb: найден matplotlib (требуется plotly)")

agg = json.loads(io.open(OUT / "aggregates.json", encoding="utf-8").read())
check(agg["base_day_events"] == 9159, "aggregates: base_day_events")
check(agg["regime"]["ratio26"] == 2.94, "aggregates: ratio26")
check(agg["regime"]["ratio12"] == 3.32, "aggregates: ratio12")
check(agg["layers"] == {"official_base": 9159, "radar": 25593,
                        "independent": 203}, "aggregates: layers")
check(agg["top_territories"][0] == ["Белгородская область", 3061],
      "aggregates: top0")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T26 (ноутбук S1 v2 по отзывам заказчика).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T26_notebook_s1v2/test_notebook_s1v2.py
(из корня стенда, системный python — читает ipynb как JSON). Проверяет:
замороженные входы; структуру ipynb (метки ячеек в порядке, исполненность,
plotly ≥ 5, нет matplotlib, нет «домон»); обязательные подстроки отзывов
R1–R11; fig0 из chain_layers; fig1 с двумя режимами; plot3 make_subplots;
пины aggregates.json; воспроизводимость (перегон build_ipynb_v2.py на .venv →
aggregates бит-в-бит, ipynb валиден, ячейки исполнены). Кода расчёта ответа нет.
"""
import hashlib
import io
import json
import re
import subprocess
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
NB = PROJECT / "notebook" / "S1" / "S1.ipynb"
OUT = PROJECT / "work" / "notebook_s1"
BUILD = PROJECT / "tasks" / "T26_notebook_s1v2" / "build_ipynb_v2.py"
VENV = STEND / ".venv" / "Scripts" / "python.exe"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/series2/base_day.csv": "12bbcc5e23927a21eef715ed35f607be06d2a0bbb792a6344e0fda1d40ed93bd",
    "projects/2026-11_ru-terrorism/work/series2/base_week_v2.csv": "ba53643c4fddf7148c1b40ce02c8be3327eb608036b47e747cd9a82f333ef568",
    "projects/2026-11_ru-terrorism/work/series2/layer_day.csv": "9c4de62fab8f2281411a9990551e8e7be8028ba4754d92f14437dcdf20136800",
    "projects/2026-11_ru-terrorism/work/notebook_s1/aggregates.json": "2f5b119c426fe3dea72431e62c9c54b4ff882456eeeb44b21c3cb2d91eac098c",
    "projects/2026-11_ru-terrorism/work/coverage_v2/chain_layers.csv": "ebb5af9c5c70af06b263f69f0229484ab42601f07aed8da01124ea0112921641",
}

CELL_LABELS = ["# s1.import1 v1", "# s1.load1 v1", "# s1.prep1 v1",
               "# s1.check1 v1", "# s1.save1 v1", "# s1.plot0 v1",
               "# s1.plot1 v3", "# s1.plot2 v1", "# s1.plot3 v2",
               "# s1.plot4 v1"]
MD_REQUIRED = ["три ряда", "две смены режима", "2024-08", "2026-05-30",
               "территориальному делению", "наше решение", "тщательн",
               "эвакуация 22", "минирование 5", "бпла и ракетная",
               "date;territory;events", "гипотез", "масштаб", "Москва",
               "покрытие", "Севастополь", "9 159", "2.94", "66",
               "28 территори"]
MD_ANY = [["кросс-чек", "lead-lag", "lead–lag"]]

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

check(NB.exists() and NB.stat().st_size > 300000,
      "S1.ipynb отсутствует или слишком мал (< 300 КБ)")
nb = json.loads(io.open(NB, encoding="utf-8").read()) if NB.exists() else None
if nb is not None:
    check(nb.get("nbformat", 0) >= 4, "ipynb: nbformat < 4")
    check("python" in str(nb.get("metadata", {}).get("kernelspec", {}))
          .lower(), "ipynb: kernelspec не python")
    cells = nb.get("cells", [])
    codes = [c for c in cells if c.get("cell_type") == "code"]
    mds = [c for c in cells if c.get("cell_type") == "markdown"]
    check(len(cells) >= 33, "ipynb: ячеек %d < 33" % len(cells))
    check(len(codes) >= 10, "ipynb: code-ячеек %d < 10" % len(codes))

    src_all = "\n".join("".join(c.get("source", [])) for c in cells)
    code_src = "\n".join("".join(c.get("source", [])) for c in codes)
    md_src = "\n".join("".join(c.get("source", [])) for c in mds)

    pos = -1
    for label in CELL_LABELS:
        i = code_src.find(label)
        check(i > pos, "метка ячейки отсутствует или порядок нарушен: " + label)
        if i > pos:
            pos = i

    check("домон" not in src_all, "ipynb: осталась подстрока «домон»")
    check("import matplotlib" not in code_src, "ipynb: найден matplotlib")

    norm = re.sub(r"\s+", " ", md_src).lower()
    for req in MD_REQUIRED:
        check(req.lower() in norm, "md: нет обязательной строки %r" % req)
    for alts in MD_ANY:
        check(any(a.lower() in norm for a in alts),
              "md: нет ни одной из %r" % alts)

    executed = [c for c in codes if c.get("execution_count") is not None]
    check(len(executed) == len(codes),
          "ipynb: не все code-ячейки исполнены (%d/%d)"
          % (len(executed), len(codes)))
    with_outputs = [c for c in codes if c.get("outputs")]
    check(len(with_outputs) >= 9,
          "ipynb: code-ячеек с outputs %d < 9" % len(with_outputs))
    plotly_outputs = 0
    for c in codes:
        for o in c.get("outputs", []):
            if "application/vnd.plotly.v1+json" in (o.get("data") or {}):
                plotly_outputs += 1
                break
    check(plotly_outputs >= 5, "ipynb: plotly-выводов %d < 5" % plotly_outputs)

    check("chain_layers" in code_src, "fig0: нет chain_layers в коде")
    check("2024-08" in code_src and "2026-05-30" in code_src,
          "fig1: нет обеих дат режимов в коде")
    check("make_subplots" in code_src,
          "fig3: independent не на отдельной панели (нет make_subplots)")

agg = json.loads(io.open(OUT / "aggregates.json", encoding="utf-8").read())
check(agg["base_day_events"] == 9159, "aggregates: base_day_events")
check(agg["regime"]["ratio26"] == 2.94, "aggregates: ratio26")
check(agg["layers"] == {"official_base": 9159, "radar": 25593,
                        "independent": 203}, "aggregates: layers")
check(agg["top_territories"][0] == ["Белгородская область", 3061],
      "aggregates: top0")

h_before = sha(OUT / "aggregates.json")
r = subprocess.run([str(VENV), "-I", str(BUILD)], capture_output=True,
                   text=True, cwd=str(STEND))
check(r.returncode == 0, "build_ipynb_v2 exit %d: %s"
      % (r.returncode, r.stderr[-400:]))
h_after = sha(OUT / "aggregates.json")
check(h_before == h_after, "воспроизводимость: aggregates.json изменился")
nb2 = json.loads(io.open(NB, encoding="utf-8").read())
codes2 = [c for c in nb2.get("cells", []) if c.get("cell_type") == "code"]
check(all(c.get("execution_count") is not None for c in codes2),
      "после пересборки: не все code-ячейки исполнены")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

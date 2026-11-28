#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T30 (ноутбук S2 «Индекс частоты» на events2).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T30_s2_index/test_s2_index.py
(из корня стенда, системный python). Проверяет: замороженные входы; структуру
S2_index.ipynb (метки, исполненность, plotly ≥ 3, нет «домон»); пины CSV
(base2_day 17 432/36, Москва 1 215, Крым+Сев 863, ISO-недели, индекс ==
пересчёт, sync ≥ 150 недель, фрагменты); T00/events2; воспроизводимость
(перегон build_s2.py → base2_day бит-в-бит). Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import json
import subprocess
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
NB = PROJECT / "notebook" / "S2" / "S2_index.ipynb"
IDX = PROJECT / "work" / "index2"
BUILD = PROJECT / "tasks" / "T30_s2_index" / "build_s2.py"
VENV = STEND / ".venv" / "Scripts" / "python.exe"
DATA_TG = PROJECT / "data" / "tg"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "projects/2026-11_ru-terrorism/work/series2/base_day.csv": "12bbcc5e23927a21eef715ed35f607be06d2a0bbb792a6344e0fda1d40ed93bd",
    "projects/2026-11_ru-terrorism/work/series2/base_week_v2.csv": "ba53643c4fddf7148c1b40ce02c8be3327eb608036b47e747cd9a82f333ef568",
    "projects/2026-11_ru-terrorism/work/series2/layer_day.csv": "9c4de62fab8f2281411a9990551e8e7be8028ba4754d92f14437dcdf20136800",
    "projects/2026-11_ru-terrorism/work/notebook_s1/aggregates.json": "2f5b119c426fe3dea72431e62c9c54b4ff882456eeeb44b21c3cb2d91eac098c",
    "tdlib/events2.py": "26c3561186bf2799a3bb890713311adb17571ee308996313f9b430f09cefbc72",
    "projects/2026-11_ru-terrorism/work/coverage_v2/chain_layers.csv": "ebb5af9c5c70af06b263f69f0229484ab42601f07aed8da01124ea0112921641",
    "projects/2026-11_ru-airspace/work/synthetic/airport_closures.csv": "b2d1e01b5c0e09327a9932e7dffd8e8dd04f75d945388d8d3711d27e5850afec",
}

LABELS = ["# s2.import1 v1", "# s2.load1 v1", "# s2.prep1 v1", "# s2.check1 v1",
          "# s2.save1 v1", "# s2.plot1 v1", "# s2.plot2 v1", "# s2.plot3 v1"]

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


def read_rows(p):
    with io.open(p, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        return rd.fieldnames or [], list(rd)


for rel, want in INPUT_HASHES.items():
    p = STEND / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

check(NB.exists() and NB.stat().st_size > 150000,
      "S2_index.ipynb отсутствует или мал (< 150 КБ)")
nb = json.loads(io.open(NB, encoding="utf-8").read()) if NB.exists() else {}
if nb:
    check(nb.get("nbformat", 0) >= 4, "ipynb: nbformat < 4")
    cells = nb.get("cells", [])
    codes = [c for c in cells if c.get("cell_type") == "code"]
    src = "\n".join("".join(c.get("source", [])) for c in codes)
    check(len(codes) >= 8, "ipynb: code-ячеек %d < 8" % len(codes))
    pos = -1
    for label in LABELS:
        i = src.find(label)
        check(i > pos, "метка отсутствует/порядок: " + label)
        if i > pos:
            pos = i
    check("домон" not in src, "ipynb: остался «домон»")
    check(all(c.get("execution_count") is not None for c in codes),
          "ipynb: не все code-ячейки исполнены")
    plotly = 0
    for c in codes:
        for o in c.get("outputs", []):
            if "application/vnd.plotly.v1+json" in (o.get("data") or {}):
                plotly += 1
                break
    check(plotly >= 3, "ipynb: plotly-выводов %d < 3" % plotly)

cols, rows = read_rows(IDX / "base2_day.csv")
check(cols == ["date", "territory", "events"], "base2_day: колонки %s" % cols)
check(sum(int(r["events"]) for r in rows) == 17432, "base2_day: сумма != 17 432")
check(len({r["territory"] for r in rows}) == 36, "base2_day: территорий != 36")
moscow = sum(int(r["events"]) for r in rows if r["territory"] == "Москва")
check(moscow == 1215, "base2_day: Москва %d != 1 215" % moscow)
kr = sum(int(r["events"]) for r in rows
         if r["territory"] == "Крым и Севастополь")
check(kr == 863, "base2_day: Крым+Сев %d != 863" % kr)
check(all(r["territory"] not in ("не определено", "РФ (федеральный)")
          and "страховой" not in r["territory"] for r in rows),
      "base2_day: посторонняя территория")

cols, rows = read_rows(IDX / "base2_week.csv")
check(cols == ["territory", "week", "type", "events"], "base2_week: колонки")
check(sum(int(r["events"]) for r in rows) == 17432, "base2_week: сумма != 17 432")
check(all(len(r["week"]) == 8 and r["week"][4] == "W" and r["week"][5:] != "00"
          for r in rows), "base2_week: ISO-недели/W00")

cols, rows = read_rows(IDX / "index_types.csv")
check(cols == ["type", "events"], "index_types: колонки")
tmap = {r["type"]: int(r["events"]) for r in rows}
check("бпла" in tmap and "ракетная" in tmap, "index_types: нет бпла/ракетная")

import tdlib.events2 as td_events2  # noqa: E402
msgs2 = td_events2.load_messages2(str(DATA_TG))
base2 = td_events2.base_events2(td_events2.cluster2(msgs2))
idx_events = [e for e in base2 if e["ty"] in ("бпла", "ракетная")]
check(len(idx_events) == sum(tmap.values()),
      "index_types: сумма %d != пересчёт %d" % (sum(tmap.values()), len(idx_events)))
check(len(base2) == 17432, "events2: base2 %d != 17 432" % len(base2))

cols, rows = read_rows(IDX / "sync_weekly.csv")
check(cols == ["week", "events"], "sync_weekly: колонки")
check(len(rows) >= 150, "sync_weekly: недель %d < 150" % len(rows))
check(sum(int(r["events"]) for r in rows) == sum(tmap.values()),
      "sync_weekly: сумма != индекс")
check(all(len(r["week"]) == 8 and r["week"][4] == "W" for r in rows),
      "sync_weekly: ISO-недели")

cols, rows = read_rows(IDX / "fragments.csv")
check(len(cols) >= 4 and len(rows) >= 100,
      "fragments: колонок %d, строк %d (ожидалось >= 4 / >= 100)"
      % (len(cols), len(rows)))

old26 = [r["username"] for r in list(csv.DictReader(
    io.open(str(STEND / "tdlib" / "channels.csv"), encoding="utf-8-sig"),
    delimiter=";"))[:26]]
import tdlib.events as td_events  # noqa: E402
ev26 = td_events.cluster(td_events.load_messages(str(DATA_TG), usernames=old26))
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"],
           str(e["n"]), e["text"][:150]] for e in ev26]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
check(rows26 == ref, "T00: rebuild 26 != events.csv")

h_before = sha(IDX / "base2_day.csv")
r = subprocess.run([str(VENV), "-I", str(BUILD)], capture_output=True, text=True,
                   cwd=str(STEND))
check(r.returncode == 0, "build_s2 exit %d: %s" % (r.returncode, r.stderr[-300:]))
check(h_before == sha(IDX / "base2_day.csv"), "воспроизводимость: base2_day изменился")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
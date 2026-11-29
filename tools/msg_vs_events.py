#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сообщения vs склеенные события: один ряд в двух видах, одинаковые модели.
Запуск: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tools/msg_vs_events.py
Выход: work/compare/msg_vs_events.csv"""
import csv, io, sys
from collections import Counter
from datetime import date
from pathlib import Path
import numpy as np
STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
sys.path.insert(0, str(STEND))
from wxlib import breaks as B
import tdlib.events2 as e2

REGW = [date(2024, 8, 1), date(2026, 5, 30)]


def wk(d):
    y, w, _ = d.isocalendar()
    return f"{y}W{w:03d}"


def pois_phi(y, X):
    beta = np.zeros(X.shape[1]); beta[0] = np.log(max(y.mean(), 1e-6))
    for _ in range(60):
        mu = np.exp(np.clip(X @ beta, -30, 30))
        H = (X.T * mu) @ X
        g = X.T @ (y - mu)
        beta = beta + np.linalg.solve(H + 1e-9 * np.eye(X.shape[1]), g)
    mu = np.exp(np.clip(X @ beta, -30, 30))
    return float(np.sum((y - mu) ** 2 / mu) / (len(y) - X.shape[1]))


def brk(y):
    c = B.fit(np.arange(len(y), dtype=float), y, margin=6)
    best = max(c, key=lambda x: x["logml"])
    return best["kind"], best["tau"]


msgs = e2.load_messages2(str(PROJ / "data" / "tg"))
mc = Counter()
for m in msgs:
    mc[wk(m["t"].date())] += 1
rows = list(csv.DictReader(io.open(PROJ / "work/index2/base2_week.csv", encoding="utf-8-sig"), delimiter=";"))
ec = Counter()
for r in rows:
    ec[r["week"]] += int(r["events"])
weeks = sorted(set(mc) | set(ec))
ym = np.array([mc.get(w, 0) for w in weeks], float)
ye = np.array([ec.get(w, 0) for w in weeks], float)


def des(ws):
    n = len(ws)
    cols = [np.ones(n), np.arange(n, dtype=float)]
    for rw in REGW:
        cols.append(np.array([1.0 if date.fromisocalendar(int(w[:4]), int(w[5:]), 1) >= rw else 0.0 for w in ws]))
    return np.column_stack(cols)


Xm = des(weeks)
pm, pe = pois_phi(ym, Xm), pois_phi(ye, Xm)
km, tm = brk(ym)
ke, te = brk(ye)
out = [("сообщения", len(weeks), int(ym.sum()), round(float(ym.mean()), 1), round(pm, 2), km, tm),
       ("события", len(weeks), int(ye.sum()), round(float(ye.mean()), 1), round(pe, 2), ke, te)]
with io.open(PROJ / "work/compare/msg_vs_events.csv", "w", encoding="utf-8", newline="") as f:
    f.write("series;weeks;total;mean;phi;best;tau\n")
    for r in out:
        f.write(";".join(str(x) for x in r) + "\n")
        print(r)
with io.open(PROJ / "work/compare/msg_weekly.csv", "w", encoding="utf-8", newline="") as f:
    f.write("week;messages\n")
    for w, v in zip(weeks, ym):
        f.write("%s;%d\n" % (w, int(v)))
with io.open(PROJ / "work/compare/events_weekly.csv", "w", encoding="utf-8", newline="") as f:
    f.write("week;events\n")
    for w, v in zip(weeks, ye):
        f.write("%s;%d\n" % (w, int(v)))
print("дубликация: сообщений на событие = %.2f" % (ym.sum() / ye.sum()))

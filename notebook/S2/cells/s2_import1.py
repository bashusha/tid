# s2.import1 v1
import csv
import io
import json
import math
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def find_project():
    # в ноутбуке __file__ недоступен; старт — от cwd ядра (каталог ноутбука)
    starts = [Path.cwd().resolve()]
    try:  # при запуске ячейки как скрипта
        starts.append(Path(__file__).resolve())
    except NameError:
        pass
    for s in starts:
        for p in s.parents:
            if p.name == "2026-11_ru-terrorism":
                return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
STEND = PROJECT.parents[1]
DATA_TG = PROJECT / "data" / "tg"
SERIES2 = PROJECT / "work" / "series2"
IDX = PROJECT / "work" / "index2"
AIRFIELD = STEND / "projects" / "2026-11_ru-airspace" / "work" / "synthetic"

if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))

INDEX_TYPES = ("бпла", "ракетная")
CRIMEA_PARTS = ("Республика Крым", "Севастополь")
CRIMEA_AGG = "Крым и Севастополь"
EYE_PRIOR = (date(2024, 8, 1), date(2026, 5, 30))   # «глаз» заказчика
SYNC_TOL_DAYS = 7          # допуск ±1 неделя (решение 72б)
EYE_TOL_DAYS = 31          # допуск ±1 месяц (решение 72а)
FRAG_GAP_DAYS = 3          # «малые промежутки» фрагмента
PIN = {"base2_events": 17432, "base2_terr": 36, "moscow": 1215, "mo": 6,
       "crimea": 529, "sevastopol": 334, "crimea_agg": 863,
       "months_2026": {"2026-08": 1307, "2026-07": 1290, "2026-10": 1139,
                       "2026-06": 1129, "2026-09": 977, "2026-05": 788,
                       "2026-11": 767, "2026-03": 640}}


def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def week_of(dt):
    return iso_week(dt.date() if isinstance(dt, datetime) else dt)


def all_weeks(d0, d1):
    out, cur = [], d0
    while cur <= d1:
        w = iso_week(cur)
        if w not in out:
            out.append(w)
        cur += timedelta(days=1)
    return out


def map_terr(t):
    """Агрегация «Крым и Севастополь» — наше решение, не адм. деление."""
    return CRIMEA_AGG if t in CRIMEA_PARTS else t


print("проект:", PROJECT)
print("стенд:", STEND)
print("вход events2:", DATA_TG)
print("артефакты блока:", IDX)
print("индексные типы:", INDEX_TYPES)
print("глаз-приор:", [d.isoformat() for d in EYE_PRIOR])
print("допуски: ±%d дней (между рядами), ±%d дней (к глазу)" % (SYNC_TOL_DAYS // 7, EYE_TOL_DAYS))
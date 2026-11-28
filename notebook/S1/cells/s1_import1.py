# s1.import1 v1
import csv
import io
import json
from collections import Counter
from datetime import date
from pathlib import Path


def find_project():
    for p in Path(__file__).resolve().parents:
        if p.name == "2026-11_ru-terrorism":
            return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
STEND = PROJECT.parents[1]
SERIES2 = PROJECT / "work" / "series2"
NB = PROJECT / "work" / "notebook_s1"
REGIME_DAY = date(2026, 5, 30)
LAYERS = ("official_base", "radar", "independent")
PIN = {"base_day_events": 9159, "base_day_rows": 3262, "base_day_terr": 28,
       "iso_weeks": 157, "layer_day_rows": 11914, "layer_day_events": 34955,
       "radar_events": 25593, "independent_events": 203,
       "official_events": 9159, "federal_events": 6}


def read_csv(path):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def write_csv(path, cols, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)

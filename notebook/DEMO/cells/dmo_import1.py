# dmo.import1 v1
# Общая ячейка импортов сборки DEMO (T36): merge s1.import1 v1 + s2.import1 v1
# + s3.import1 v1. Не вошли (и почему): write_csv и save-ячейки S1/S2 (DEMO
# read-only, ничего не пишет), rebuild events2 из data/tg (s2.load1/prep1 —
# заменён чтением принятых CSV work/index2, пины сверяются в dmo.load2),
# map_terr/CRIMEA_PARTS/FRAG_GAP_DAYS/all_weeks (агрегация Крыма уже в CSV).
import csv
import io
import math
from collections import Counter
from datetime import date, datetime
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
SERIES2 = PROJECT / "work" / "series2"        # ряды T01 (read-only)
NB_DIR = PROJECT / "work" / "notebook_s1"     # агрегаты T26 (read-only)
IDX = PROJECT / "work" / "index2"             # артефакты T30 (read-only)
CMP = PROJECT / "work" / "compare"            # бэктесты S3 (read-only)
MODELS = PROJECT / "work" / "models"          # банк моделей T31a-f (read-only)
AIRFIELD = STEND / "projects" / "2026-11_ru-airspace" / "work" / "synthetic"

# --- S1 (T01/T24/T26): ряды и пины -------------------------------------------
REGIME_DAY = date(2026, 5, 30)
LAYERS = ("official_base", "radar", "independent")
PIN = {"base_day_events": 9159, "base_day_rows": 3262, "base_day_terr": 28,
       "iso_weeks": 157, "layer_day_rows": 11914, "layer_day_events": 34955,
       "radar_events": 25593, "independent_events": 203,
       "official_events": 9159, "federal_events": 6}

# --- S2 (T29/T30): контур events2, индекс, пины ------------------------------
INDEX_TYPES = ("бпла", "ракетная")
CRIMEA_AGG = "Крым и Севастополь"
EYE_PRIOR = (date(2024, 8, 1), date(2026, 5, 30))   # «глаз» заказчика
SYNC_TOL_DAYS = 7          # допуск ±1 неделя (решение 72б)
EYE_TOL_DAYS = 31          # допуск ±1 месяц (решение 72а)
PIN2 = {"base2_events": 17432, "base2_terr": 36, "moscow": 1215, "mo": 6,
        "crimea_agg": 863, "index_events": 17359, "sync_weeks": 204,
        "fragments": 984, "radar_events": 25593, "radar_weeks": 139,
        "airport_episodes": 3696, "airport_weeks": 197,
        "months_2026": {"2026-08": 1307, "2026-07": 1290, "2026-10": 1139,
                        "2026-06": 1129, "2026-09": 977, "2026-05": 788,
                        "2026-11": 767, "2026-03": 640}}

# --- S3: банк моделей (решение 87) — порядок и подписи ------------------------
ORDER = ["poisson", "nb", "markov", "hawkes", "hier", "trends"]
LABEL = {
    "poisson": "Пуассон + режимные",
    "nb": "NB (отриц. биномиальное)",
    "markov": "Markov-switching (2 сост.)",
    "hawkes": "Hawkes (эксп. ядро)",
    "hier": "Иерархия Gamma-Poisson",
    "trends": "Тренд (линейный)",
}


def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def week_of(dt):
    return iso_week(dt.date() if isinstance(dt, datetime) else dt)


print("проект:", PROJECT)
print("стенд:", STEND)
print("ряды T01 (read-only):", SERIES2)
print("агрегаты S1 (read-only):", NB_DIR)
print("артефакты S2 (read-only):", IDX)
print("бэктесты S3 (read-only):", CMP)
print("пины S1: base_day %d/%d/%d, layer_day %d/%d, ISO-недель %d"
      % (PIN["base_day_events"], PIN["base_day_rows"], PIN["base_day_terr"],
         PIN["layer_day_events"], PIN["layer_day_rows"], PIN["iso_weeks"]))
print("пины S2: base2 %d/%d, индекс %d, sync %d нед, фрагменты %d"
      % (PIN2["base2_events"], PIN2["base2_terr"], PIN2["index_events"],
         PIN2["sync_weeks"], PIN2["fragments"]))
print("дата-ориентир:", [d.isoformat() for d in EYE_PRIOR])

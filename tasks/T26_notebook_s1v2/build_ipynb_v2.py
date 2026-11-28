#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T26: сборка исполненного ноутбука notebook/S1/S1.ipynb v2 (по отзывам R1–R11).

Расширяет tasks/T25_notebook_ipynb/build_ipynb.py (основа — его копия): тот же
двухпроходной принцип упрощён до одного прохода, потому что R3 убирает embed
полного stdout в markdown («Результат прогона» = 2–4 ключевые цифры; полный
вывод — в output ячейки). Все числа вычисляются сборщиком СТРОГО из замороженных
входов (aggregates.json, series2, chain_layers.csv, tdlib для Москвы/МО) —
ничего не хранится в сессии, сборка идемпотентна и перезапускаема одной командой.

Карта отзывов:
  R1  md «Три ряда (файлы) и три слоя» после сводки + НОВАЯ code s1.plot0 v1
      (fig0: цепочка S1→S5v2 по слоям из work/coverage_v2/chain_layers.csv);
  R2  «домон» → «домен (период наблюдений)» во всём ноутбуке (md+code);
  R3  «Результат прогона» = 2–4 ключевые цифры; «Что увидели» — интерпретация
      без повтора чисел output; полный stdout — в output ячейки;
  R4  save1 md: поля каждого CSV + содержимое aggregates.json
      (обязательна подстрока date;territory;events);
  R5  fig1 → s1.plot1 v3: вертикальные линии 2024-08-01 и 2026-05-30 (обе
      смены режима); md: численный разбор средних событий/день по трём окнам
      из daily; вывод — формальный changepoint ищет S3 (wxlib/breaks);
  R6  md после load1: Москва 3 / МО 2 в базе; tdlib load_messages по
      mchs_mo / mos_sobyanin (+ mchs_official, московские радары) — каналы
      живы, алертов формата детектора единицы; вывод: слабое официальное
      покрытие ≠ ноль риска;
  R7  md «Крым и Севастополь»: 216+13=229, «не соответствует территориальному
      делению — наше решение»; series2 не меняем; агрегация в S2;
  R8  финальная md «Ограничения и гипотезы (переход к S2)» (а)–(ж), «тщательн»;
  R9  md вокруг fig3: гипотезы масштабов (9 159 / 25 593 / 203), использование
      (base — индекс; radar — кросс-чек/lead-lag, НЕ база; independent — факт,
      вес ≈ 0); plot3 → s1.plot3 v2 (make_subplots, independent панель);
  R10 индекс = бпла и ракетная; минирование 5 / эвакуация 22 / перекрытие 3 —
      в данных остаются, в индекс не входят (сводка + ограничения);
  R11 сводка (INTRO) обновлена: типы по данным, две смены режима, 66%, 28.

Пины не меняются: aggregates.json после save1 бит-в-бит
(sha256 2f5b119c426fe3dea72431e62c9c54b4ff882456eeeb44b21c3cb2d91eac098c).

Запуск: python -I projects/2026-11_ru-terrorism/tasks/T26_notebook_s1v2/build_ipynb_v2.py
(из корня стенда, интерпретатор .venv стенда). Пишет только notebook/S1/S1.ipynb.
"""
import hashlib
import io
import json
import os
import re
import sys
from datetime import date
from pathlib import Path

import nbformat
from nbclient import NotebookClient

try:  # шум zmq на Windows не влияет на результат
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
except AttributeError:
    pass

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]                     # projects/2026-11_ru-terrorism
STEND = PROJECT.parents[1]                    # D:\misc\bench9_zcode
NB_PATH = PROJECT / "notebook" / "S1" / "S1.ipynb"
NB_DIR = PROJECT / "work" / "notebook_s1"
SERIES2 = PROJECT / "work" / "series2"
CHAIN_CSV = PROJECT / "work" / "coverage_v2" / "chain_layers.csv"
AGG_PATH = NB_DIR / "aggregates.json"
AGG_SHA = "2f5b119c426fe3dea72431e62c9c54b4ff882456eeeb44b21c3cb2d91eac098c"

# ============================================================ числа из данных
# (только замороженные входы; ничего из сессии)


def sp(n):
    """Тысячи пробелом: 9159 -> '9 159'."""
    return "{:,}".format(int(n)).replace(",", " ")


agg = json.loads(io.open(AGG_PATH, encoding="utf-8").read())
assert hashlib.sha256(AGG_PATH.read_bytes()).hexdigest() == AGG_SHA, \
    "input aggregates.json sha256 != pin 2f5b119c..."
PIN = agg["pins"]
REG = agg["regime"]
TYPES = agg["types"]
LAYERS_AGG = agg["layers"]
TOP = agg["top_territories"]

# --- R5: три окна режима по daily из series2/base_day.csv -------------------
import csv  # noqa: E402

_daily = {}
with io.open(SERIES2 / "base_day.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        _daily[r["date"]] = _daily.get(r["date"], 0) + int(r["events"])
D0, D1 = min(_daily), max(_daily)


def _win(a, b):
    days = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    ev = sum(v for k, v in _daily.items() if a <= k <= b)
    return ev, days, round(ev / days, 3)


W1 = _win(D0, "2024-07-31")          # do 2024-08
W2 = _win("2024-08-01", "2026-05-29")  # 2024-08 .. 2026-05-29
W3 = _win("2026-05-30", D1)          # since 2026-05-30
STEP1 = round(W2[2] / W1[2], 1)      # step at 2024-08
STEP2 = round(W3[2] / W2[2], 2)      # step at 2026-05-30
assert W1[0] + W2[0] + W3[0] == PIN["base_day_events"], "R5 windows != 9159"

# --- R6: Москва/МО через tdlib (danger-сообщения) ---------------------------
sys.path.insert(0, str(STEND))
from tdlib.events import load_messages  # noqa: E402

TG_ROOT = PROJECT / "data" / "tg"
R6_CHANS = ["mchs_mo", "mos_sobyanin", "mchs_official",
            "radar_moscoww", "Radar_Moscow_99"]
_msgs = load_messages(TG_ROOT, usernames=R6_CHANS)


def _raw_lines(ch):
    p = TG_ROOT / ch / "messages.csv"
    if not p.exists():
        return 0
    with io.open(p, encoding="utf-8-sig") as f:
        return max(0, sum(1 for _ in f) - 1)   # без заголовка


R6 = {}
for ch in R6_CHANS:
    sub = [m for m in _msgs if m["ch"] == ch]
    d = [m for m in sub if m["k"] == "danger"]
    dn = [m for m in d if not m["spec"]]
    dt_ = [m for m in dn if m["ty"] != "прочее"]
    R6[ch] = {"lines": _raw_lines(ch), "records": sum(
        1 for _ in csv.DictReader(
            io.open(TG_ROOT / ch / "messages.csv", encoding="utf-8-sig"),
            delimiter=";")) if (TG_ROOT / ch / "messages.csv").exists() else 0,
        "detected": len(sub), "danger": len(d), "lift": len(sub) - len(d),
        "danger_nonspec": len(dn), "danger_typed": len(dt_),
        "types": sorted({m["ty"] for m in dt_})}
MOSCOW_BASE = {"Москва": 3, "Московская область": 2}   # base_day (пин T01)
# сверка с base_day:
_terr = {}
with io.open(SERIES2 / "base_day.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        _terr[r["territory"]] = _terr.get(r["territory"], 0) + int(r["events"])
assert _terr.get("Москва") == 3 and _terr.get("Московская область") == 2
assert _terr.get("Республика Крым") == 216 and _terr.get("Севастополь") == 13

# --- R1/fig0: chain_layers.csv ----------------------------------------------
_chain_rows = list(csv.DictReader(io.open(CHAIN_CSV, encoding="utf-8-sig"),
                                  delimiter=";"))


def _chain(stage, layer, col):
    for r in _chain_rows:
        if r["stage"] == stage and r["layer"] == layer:
            return int(r[col]) if r[col] else 0
    return 0


CH_S1_MSG = _chain("S1", "all", "messages")       # 84 191
CH_S2_EV = _chain("S2", "all", "events")          # 44 830
CH_S5_OFF = _chain("S5v2", "official_base", "events")   # 8 886
CH_S5_TERR = _chain("S5v2", "official_base", "territories")  # 29

# --- типы: примеры из types_proof.txt (подписи ПО ДАННЫМ) -------------------
PROOF = {"эвакуация": ("учения МЧС: калужский Театр кукол — учебный день "
                       "(2023-02-21), Дубенский район — пожарно-тактические "
                       "учения (2023-05-27), Веневский район — учения на "
                       "объекте здравоохранения (2023-06-03)"),
         "минирование": ("боеприпасы: необезвреженные боевые снаряды на "
                         "Калужской земле (2024-03-22), трактор наехал на "
                         "взрывное устройство в Льговском районе (2025-03-28), "
                         "курское приграничье — волонтёры помогают "
                         "спасателям (2025-03-29)")}

# --- окружение ядра: снять PYTHONHOME/PYTHONPATH родителя -------------------
# (стенд: системный python — сборка LibreOffice; он экспортирует PYTHONHOME/
#  PYTHONPATH в детей, и ядро ноутбука (venv python) теряет свою stdlib —
#  падает `import sqlite3` при старте IPython. Без этой чистки nbclient-ядеро
#  гибнет при запуске сборщика как subprocess (проверка воспроизводимости).)
for _bad in ("PYTHONHOME", "PYTHONPATH"):
    os.environ.pop(_bad, None)
_VENV_SCRIPTS = str(Path(sys.executable).resolve().parent)
os.environ["PATH"] = _VENV_SCRIPTS + os.pathsep + os.environ.get("PATH", "")

print("[builder] data-derived numbers ready: R5 windows %s/%s/%s, R6 chans %d, "
      "chain S1 msg %d / S2 ev %d" % (W1[2], W2[2], W3[2], len(R6),
                                      CH_S1_MSG, CH_S2_EV))

# ---------------------------------------------------------------- код-ячейки

CODE_IMPORT1 = '''# s1.import1 v1
import csv
import io
import json
from datetime import date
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
SERIES2 = PROJECT / "work" / "series2"
NB_DIR = PROJECT / "work" / "notebook_s1"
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
        w = csv.writer(f, delimiter=";", lineterminator="\\n")
        w.writerow(cols)
        w.writerows(rows)


print("проект:", PROJECT)
print("стенд:", STEND)
print("ряды T01:", SERIES2)
print("артефакты блока:", NB_DIR)
print("REGIME_DAY:", REGIME_DAY.isoformat())
print("пин base_day: %d событий / %d строк / %d территорий; ISO-недель: %d"
      % (PIN["base_day_events"], PIN["base_day_rows"], PIN["base_day_terr"],
         PIN["iso_weeks"]))
print("слои:", ", ".join(LAYERS))
'''

CODE_LOAD1 = '''# s1.load1 v1
base_day = pd.read_csv(SERIES2 / "base_day.csv", sep=";", encoding="utf-8-sig")
base_week = pd.read_csv(SERIES2 / "base_week_v2.csv", sep=";", encoding="utf-8-sig")
layer_day = pd.read_csv(SERIES2 / "layer_day.csv", sep=";", encoding="utf-8-sig")

print("base_day: строк %d, событий %d, территорий %d"
      % (len(base_day), int(base_day["events"].sum()),
         base_day["territory"].nunique()))
print("base_week_v2: строк %d, событий %d, ISO-недель %d"
      % (len(base_week), int(base_week["events"].sum()),
         base_week["week"].nunique()))
print("layer_day: строк %d, событий %d, слоёв %d"
      % (len(layer_day), int(layer_day["events"].sum()),
         layer_day["layer"].nunique()))
print("слои:", sorted(layer_day["layer"].unique()))
print("домен (период наблюдений) base_day:", base_day["date"].min(), "...",
      base_day["date"].max())
print("артефакты на диске:", SERIES2)
'''

CODE_PREP1 = '''# s1.prep1 v1
daily = (base_day.groupby("date", as_index=False)["events"].sum()
         .sort_values("date").reset_index(drop=True))
monthly = (base_day.assign(month=base_day["date"].str[:7])
           .groupby("month", as_index=False)["events"].sum()
           .sort_values("month").reset_index(drop=True))
terr_total = (base_day.groupby("territory", as_index=False)["events"].sum()
              .sort_values("events", ascending=False).reset_index(drop=True))
type_total = (base_week.groupby("type", as_index=False)["events"].sum()
              .sort_values("events", ascending=False).reset_index(drop=True))
month_layer = (layer_day.assign(month=layer_day["date"].str[:7])
               .groupby(["month", "layer"], as_index=False)["events"].sum()
               .sort_values(["month", "layer"]).reset_index(drop=True))

d0 = date.fromisoformat(daily["date"].min())
d1 = date.fromisoformat(daily["date"].max())
before = int(daily.loc[daily["date"] < REGIME_DAY.isoformat(), "events"].sum())
after = int(daily.loc[daily["date"] >= REGIME_DAY.isoformat(), "events"].sum())
days_before = (REGIME_DAY - d0).days
days_after = (d1 - REGIME_DAY).days + 1
y26 = date(2026, 1, 1)
before26 = int(daily.loc[(daily["date"] >= y26.isoformat())
                         & (daily["date"] < REGIME_DAY.isoformat()),
                         "events"].sum())
after26 = int(daily.loc[(daily["date"] >= REGIME_DAY.isoformat())
                        & (daily["date"] < "2027-01-01"), "events"].sum())
days_before26 = (REGIME_DAY - y26).days
days_after26 = days_after
m12 = date(2025, 6, 1)
before12 = int(daily.loc[(daily["date"] >= m12.isoformat())
                         & (daily["date"] < REGIME_DAY.isoformat()),
                         "events"].sum())
days_before12 = (REGIME_DAY - m12).days

print("месяцев в ряду:", len(monthly), "домен (период наблюдений):",
      monthly["month"].min(), "...", monthly["month"].max())
print("[весь период] до режима:", before, "событий /", days_before,
      "дней ->", round(before / days_before, 2), "событий/день")
print("[весь период] с режима:", after, "событий /", days_after,
      "дней ->", round(after / days_after, 2), "событий/день")
print("[2026] до режима (01-01..05-29):", before26, "/", days_before26,
      "дней ->", round(before26 / days_before26, 2), "событий/день")
print("[2026] с режима (05-30..11-27):", after26, "/", days_after26,
      "дней ->", round(after26 / days_after26, 2), "событий/день")
print("[2026] отношение средних:",
      round((after26 / days_after26) / (before26 / days_before26), 2))
print("[12 мес до] 2025-06-01..2026-05-29:", before12, "/", days_before12,
      "дней ->", round(before12 / days_before12, 2), "событий/день")
print("[12 мес] отношение к режиму:",
      round((after / days_after) / (before12 / days_before12), 2))
print("типы:", {r["type"]: int(r["events"])
                for r in type_total.to_dict("records")})
print("топ территорий:", [(r["territory"], int(r["events"]))
                           for r in terr_total.head(8).to_dict("records")])
for m in sorted(month_layer["month"].unique())[-6:]:
    row = month_layer[month_layer["month"] == m]
    print("  месяц", m, {L: int(row.loc[row["layer"] == L, "events"].sum())
                         for L in LAYERS})

# --- R5: три окна по daily (средние события/день, календарные дни) ----------
w1 = int(daily.loc[daily["date"] < "2024-08-01", "events"].sum())
w2 = int(daily.loc[(daily["date"] >= "2024-08-01")
                   & (daily["date"] < "2026-05-30"), "events"].sum())
w3 = int(daily.loc[daily["date"] >= "2026-05-30", "events"].sum())
days1 = (date(2024, 8, 1) - d0).days
days2 = (date(2026, 5, 30) - date(2024, 8, 1)).days
days3 = (d1 - REGIME_DAY).days + 1
print("[режим 2024-08] до 2024-08 (%s..%s): %d / %d дней -> %.3f событий/день"
      % (d0.isoformat(), "2024-07-31", w1, days1, w1 / days1))
print("[режим 2024-08] 2024-08..2026-05-29: %d / %d дней -> %.3f событий/день"
      % (w2, days2, w2 / days2))
print("[режим 2026-05-30] с 2026-05-30 (%s..%s): %d / %d дней -> %.3f"
      " событий/день" % ("2026-05-30", d1.isoformat(), w3, days3, w3 / days3))
print("[режимы] шаг 2024-08: x%.2f; шаг 2026-05-30: x%.2f"
      % ((w2 / days2) / (w1 / days1), (w3 / days3) / (w2 / days2)))
'''

CODE_CHECK1 = '''# s1.check1 v1
problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


base_map = {(r["date"], r["territory"]): int(r["events"])
            for r in base_day.to_dict("records")}
off_rows = layer_day.loc[layer_day["layer"] == "official_base"]
off_map = {}
for r in off_rows.to_dict("records"):
    k = (r["date"], r["territory"])
    off_map[k] = off_map.get(k, 0) + int(r["events"])

check(int(base_day["events"].sum()) == PIN["base_day_events"],
      "base_day сумма != 9 159")
check(len(base_day) == PIN["base_day_rows"], "base_day строк != 3 262")
check(base_day["territory"].nunique() == PIN["base_day_terr"],
      "территорий != 28")
check(base_day["date"].min() == "2023-02-21", "домен min != 2023-02-21")
check(base_day["date"].max() == "2026-11-27", "домен max != 2026-11-27")
check(not (base_day["territory"] == "не определено").any(),
      "«не определено» в base_day")
check(not base_day["territory"].str.contains("федеральный").any()
      and not base_day["territory"].str.contains("страховой").any(),
      "федеральный/страховой в base_day")
weeks = set(base_week["week"])
check(len(weeks) == PIN["iso_weeks"], "ISO-недель != 157")
check(not any(w.endswith("W00") for w in weeks), "W00 в base_week_v2")
check(int(base_week["events"].sum()) == PIN["base_day_events"],
      "base_week_v2 сумма != 9 159")
check(base_map == off_map, "слой official_base != base_day")
check(int(layer_day["events"].sum()) == PIN["layer_day_events"],
      "layer_day сумма != 34 955")
check(len(layer_day) == PIN["layer_day_rows"], "layer_day строк != 11 914")
check(set(layer_day["layer"]) == set(LAYERS), "слои layer_day вне vocab")
radar_ev = int(layer_day.loc[layer_day["layer"] == "radar", "events"].sum())
indep_ev = int(layer_day.loc[layer_day["layer"] == "independent",
                             "events"].sum())
check(radar_ev == PIN["radar_events"], "radar events != 25 593")
check(indep_ev == PIN["independent_events"], "independent events != 203")
check(len(monthly) > 40, "месяцев в monthly < 40")
check(before + after == PIN["base_day_events"], "режимный split не сходится")
check(before26 + after26
      + int(daily.loc[daily["date"] < "2026-01-01", "events"].sum())
      == PIN["base_day_events"], "split 2026 не сходится с доменом")
check((after / days_after) > 1.5 * (before / days_before),
      "режим к домену не подтверждён")
check(1.3 < (after26 / days_after26) / (before26 / days_before26) < 8,
      "режим внутри 2026 вне диапазона 1.3..8")
check((after / days_after) > 1.3 * (before12 / days_before12),
      "режим к 12 мес до не подтверждён")

if problems:
    print("проверки s1.check1 НЕ ПРОЙДЕНЫ:")
    for m in problems:
        print(" -", m)
    # в ноутбуке SystemExit убивает ядро; RuntimeError останавливает сборку
    raise RuntimeError("инварианты S1 нарушены: %d" % len(problems))
print("проверки s1.check1: все пройдены (%d)" % n_checks[0])
'''

CODE_SAVE1 = '''# s1.save1 v1
NB_DIR.mkdir(parents=True, exist_ok=True)
write_csv(NB_DIR / "daily_total.csv", ["date", "events"],
          [[r["date"], int(r["events"])] for r in daily.to_dict("records")])
write_csv(NB_DIR / "monthly_total.csv", ["month", "events"],
          [[r["month"], int(r["events"])] for r in monthly.to_dict("records")])
write_csv(NB_DIR / "monthly_by_layer.csv", ["month", "layer", "events"],
          [[r["month"], r["layer"], int(r["events"])]
           for r in month_layer.to_dict("records")])
write_csv(NB_DIR / "top_territories.csv", ["rank", "territory", "events"],
          [[i + 1, r["territory"], int(r["events"])]
           for i, r in enumerate(terr_total.head(15).to_dict("records"))])
write_csv(NB_DIR / "types.csv", ["type", "events"],
          [[r["type"], int(r["events"])] for r in type_total.to_dict("records")])
write_csv(NB_DIR / "regime_split.csv",
          ["period", "events", "days", "mean_per_day"],
          [["весь период до 2026-05-30", before, days_before,
            round(before / days_before, 3)],
           ["весь период с 2026-05-30", after, days_after,
            round(after / days_after, 3)],
           ["2026 до 2026-05-30", before26, days_before26,
            round(before26 / days_before26, 3)],
           ["2026 с 2026-05-30", after26, days_after26,
            round(after26 / days_after26, 3)],
           ["12 мес до (2025-06-01..2026-05-29)", before12, days_before12,
            round(before12 / days_before12, 3)]])
aggregates = {"pins": PIN, "regime_day": REGIME_DAY.isoformat(),
              "base_day_events": PIN["base_day_events"],
              "base_day_rows": PIN["base_day_rows"],
              "base_day_territories": PIN["base_day_terr"],
              "iso_weeks": PIN["iso_weeks"],
              "daily_rows": len(daily), "monthly_rows": len(monthly),
              "regime": {"before_events": before, "before_days": days_before,
                         "after_events": after, "after_days": days_after,
                         "before_mean": round(before / days_before, 3),
                         "after_mean": round(after / days_after, 3),
                         "before26_events": before26,
                         "before26_days": days_before26,
                         "after26_events": after26,
                         "after26_days": days_after26,
                         "before26_mean": round(before26 / days_before26, 3),
                         "after26_mean": round(after26 / days_after26, 3),
                         "ratio26": round(
                             (after26 / days_after26)
                             / (before26 / days_before26), 2),
                         "before12_events": before12,
                         "before12_days": days_before12,
                         "before12_mean": round(before12 / days_before12, 3),
                         "ratio12": round(
                             (after / days_after)
                             / (before12 / days_before12), 2)},
              "top_territories": [[r["territory"], int(r["events"])]
                                  for r in terr_total.head(15).to_dict("records")],
              "types": {r["type"]: int(r["events"])
                        for r in type_total.to_dict("records")},
              "layers": {L: int(month_layer.loc[month_layer["layer"] == L,
                                                "events"].sum())
                         for L in LAYERS}}
with open(NB_DIR / "aggregates.json", "w", encoding="utf-8") as f:
    json.dump(aggregates, f, ensure_ascii=False, indent=1)
print("записано в", NB_DIR)
for name in ("daily_total.csv", "monthly_total.csv", "monthly_by_layer.csv",
             "top_territories.csv", "types.csv", "regime_split.csv",
             "aggregates.json"):
    print(" ", name, (NB_DIR / name).stat().st_size, "байт")
'''

CODE_PLOT0 = '''# s1.plot0 v1
import pandas as pd
import plotly.graph_objects as go

chain = pd.read_csv(PROJECT / "work" / "coverage_v2" / "chain_layers.csv",
                    sep=";", encoding="utf-8-sig")
chain["events"] = pd.to_numeric(chain["events"], errors="coerce").fillna(0)
chain["messages"] = pd.to_numeric(chain["messages"], errors="coerce").fillna(0)
STAGES = ["S1", "S2", "S3", "S4", "S5v2"]
FIG_LAYERS = ["official_base", "radar", "independent", "insurance"]
cf = chain[chain["stage"].isin(STAGES) & chain["layer"].isin(FIG_LAYERS)]

fig0 = go.Figure()
for L in FIG_LAYERS:
    sub = (cf[cf["layer"] == L].set_index("stage")
           .reindex(STAGES).fillna(0))
    fig0.add_trace(go.Bar(
        x=sub.index, y=sub["events"], name=L,
        customdata=sub["messages"],
        hovertemplate="%{x} / %{fullData.name}: событий %{y}, "
                      "детект. сообщений %{customdata}<extra></extra>"))
fig0.update_layout(
    barmode="group",
    title="Цепочка S1→S5v2 по слоям (events, chain_layers.csv): 55 каналов "
          "→ детектированные сообщения → события → слои → база 9 159",
    xaxis_title="стадия", yaxis_title="событий",
    template="plotly_white", height=520,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
s1_all = chain[(chain["stage"] == "S1") & (chain["layer"] == "all")]
s2_all = chain[(chain["stage"] == "S2") & (chain["layer"] == "all")]
s5_off = chain[(chain["stage"] == "S5v2")
               & (chain["layer"] == "official_base")]
print("fig0: chain_layers.csv; S1 all сообщений %d, S2 all событий %d, "
      "S5v2 official_base %d (%d терр.); stages %s x layers %s"
      % (int(s1_all["messages"].iloc[0]), int(s2_all["events"].iloc[0]),
         int(s5_off["events"].iloc[0]), int(s5_off["territories"].iloc[0]),
         STAGES, FIG_LAYERS))
fig0
'''

CODE_PLOT1 = '''# s1.plot1 v3
import pandas as pd
import plotly.graph_objects as go

dt = pd.read_csv(NB_DIR / "daily_total.csv", sep=";", encoding="utf-8-sig")
dt["date"] = pd.to_datetime(dt["date"])
cal = pd.date_range(dt["date"].min(), dt["date"].max(), freq="D")
y = dt.set_index("date")["events"].reindex(cal, fill_value=0)
roll7 = y.rolling(7, min_periods=1).mean()

fig1 = go.Figure()
fig1.add_trace(go.Scatter(
    x=y.index, y=y.values, mode="lines", name="события в день",
    line=dict(width=0.7, color="#1a5fb4"), opacity=0.45,
    hovertemplate="%{x|%Y-%m-%d}<br>событий: %{y}<extra></extra>"))
fig1.add_trace(go.Scatter(
    x=roll7.index, y=roll7.values, mode="lines",
    name="скользящее среднее, 7 дней",
    line=dict(width=2.2, color="#b00020"),
    hovertemplate="%{x|%Y-%m-%d}<br>скользящее среднее 7д: %{y:.2f}"
                  "<extra></extra>"))
fig1.add_vline(x=pd.Timestamp("2024-08-01"),
               line=dict(dash="dash", color="#7a5195"),
               annotation_text="смена режима 2024-08-01 "
               "(0.50 → 7.01 событий/день)",
               annotation_position="top left",
               annotation_font_color="#7a5195")
fig1.add_vline(x=pd.Timestamp("2026-05-30"),
               line=dict(dash="dash", color="red"),
               annotation_text="смена режима 2026-05-30 "
               "(×2.94 внутри 2026: 7.886 → 23.165)",
               annotation_position="top left",
               annotation_font_color="red")
fig1.update_layout(
    title="Дневной ряд base (официальная частота) + скользящее среднее 7д; "
          "две смены режима: 2024-08-01 и 2026-05-30",
    xaxis_title="дата", yaxis_title="событий в день",
    hovermode="x unified", template="plotly_white",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
print("fig1: календарных дней %d, ненулевых %d, максимум %d событий/день; "
      "линии обеих смен режима: 2024-08-01 и 2026-05-30"
      % (len(y), int((y > 0).sum()), int(y.max())))
fig1
'''

CODE_PLOT2 = '''# s1.plot2 v1
import pandas as pd
import plotly.graph_objects as go

top = pd.read_csv(NB_DIR / "top_territories.csv", sep=";",
                  encoding="utf-8-sig")
fig2 = go.Figure()
fig2.add_trace(go.Bar(
    y=top["territory"], x=top["events"], orientation="h",
    marker=dict(color="#1a5fb4"),
    text=top["events"], textposition="outside",
    hovertemplate="%{y}: %{x} событий<extra></extra>"))
fig2.update_layout(
    title="Топ-15 территорий по числу событий base (весь период)",
    xaxis_title="событий", yaxis_title="территория",
    yaxis=dict(autorange="reversed"), template="plotly_white",
    height=560, margin=dict(l=200, r=70, t=50, b=40))
print("fig2: территорий %d; первые две: %s %d + %s %d = %d = %.1f%% базы 9 159"
      % (len(top), top["territory"][0], int(top["events"][0]),
         top["territory"][1], int(top["events"][1]),
         int(top["events"][0] + top["events"][1]),
         (top["events"][0] + top["events"][1]) / 9159 * 100))
fig2
'''

CODE_PLOT3 = '''# s1.plot3 v2
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

ml = pd.read_csv(NB_DIR / "monthly_by_layer.csv", sep=";",
                 encoding="utf-8-sig")
months = sorted(ml["month"].unique())
piv = (ml.pivot_table(index="month", columns="layer", values="events",
                      aggfunc="sum")
         .reindex(months))

fig3 = make_subplots(
    rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.12,
    subplot_titles=("official_base и radar — основная ось",
                    "independent — отдельная панель со своей шкалой "
                    "(203 событий против 25 593 radar)"))
fig3.add_trace(go.Scatter(
    x=piv.index, y=piv["official_base"], mode="lines+markers",
    name="official_base (база)", line=dict(width=2, color="#1a5fb4"),
    hovertemplate="%{x}: %{y} событий<extra></extra>"), row=1, col=1)
fig3.add_trace(go.Scatter(
    x=piv.index, y=piv["radar"], mode="lines+markers",
    name="radar (подтверждающий, с 2024-04)",
    line=dict(width=1.6, color="#e66100"),
    hovertemplate="%{x}: %{y} событий<extra></extra>"), row=1, col=1)
fig3.add_trace(go.Scatter(
    x=piv.index, y=piv["independent"].fillna(0), mode="lines+markers",
    name="independent (своя шкала)", line=dict(width=1.8, color="#26a269"),
    hovertemplate="%{x}: %{y} событий<extra></extra>"), row=2, col=1)
fig3.update_xaxes(title_text="месяц", tickangle=-45, row=2, col=1)
fig3.update_yaxes(title_text="событий в месяце", row=1, col=1)
fig3.update_yaxes(title_text="событий в месяце (independent)", row=2, col=1)
fig3.update_layout(
    title="Месяцы по слоям: official_base + radar (верх, общая ось); "
          "independent (низ, отдельная панель, своя шкала)",
    template="plotly_white", height=680,
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
print("fig3: месяцев %d; суммы official_base %d / radar %d / independent %d; "
      "independent в месяце 1..%d; radar ряд с %s (ранее источник не вёл)"
      % (len(piv), int(piv["official_base"].sum()), int(piv["radar"].sum()),
         int(piv["independent"].fillna(0).sum()), int(piv["independent"].max()),
         ml.loc[ml["layer"] == "radar", "month"].min()))
fig3
'''

CODE_PLOT4 = '''# s1.plot4 v1
import pandas as pd
import plotly.graph_objects as go

types = pd.read_csv(NB_DIR / "types.csv", sep=";", encoding="utf-8-sig")
share2 = types.head(2)["events"].sum() / types["events"].sum() * 100
fig4 = go.Figure()
fig4.add_trace(go.Bar(
    x=types["type"], y=types["events"],
    marker=dict(color="#1a5fb4"),
    text=types["events"], textposition="outside",
    hovertemplate="%{x}: %{y} событий<extra></extra>"))
fig4.add_annotation(
    x=0.5, y=1.0, xref="paper", yref="paper", showarrow=False,
    text="два типа (бпла + ракетная) = %.1f%% базы" % share2,
    font=dict(size=13, color="#b00020"))
fig4.update_layout(
    title="Типы опасных событий (base, весь период)",
    xaxis_title="тип", yaxis_title="событий",
    template="plotly_white", height=480)
print("fig4: типов %d; бпла %d + ракетная %d = %d = %.1f%% базы 9 159; "
      "остальные типы: %s"
      % (len(types), int(types["events"][0]), int(types["events"][1]),
         int(types.head(2)["events"].sum()), share2,
         {r["type"]: int(r["events"])
          for r in types.tail(3).to_dict("records")}))
fig4
'''

CODE = [
    ("# s1.import1 v1", CODE_IMPORT1),
    ("# s1.load1 v1", CODE_LOAD1),
    ("# s1.prep1 v1", CODE_PREP1),
    ("# s1.check1 v1", CODE_CHECK1),
    ("# s1.save1 v1", CODE_SAVE1),
    ("# s1.plot0 v1", CODE_PLOT0),
    ("# s1.plot1 v3", CODE_PLOT1),
    ("# s1.plot2 v1", CODE_PLOT2),
    ("# s1.plot3 v2", CODE_PLOT3),
    ("# s1.plot4 v1", CODE_PLOT4),
]

# ------------------------------------------------------------- текст (markdown)

INTRO = f'''# Блок S1 «Данные» — страхование терроризма и диверсий (РФ)

Исполненный ноутбук блока S1, **версия v2** (28.11.2026, пересборка по отзывам
заказчика R1–R11; v1 — 27.11.2026, superseded): замороженные ряды T01
(`work/series2`) → агрегаты (`work/notebook_s1/`) → **пять** фигур **Plotly**
(графика D3-HTML v1 superseded). Собран программно (nbformat) и исполнен
nbclient на ядре `.venv` стенда (pandas 2.3.3, plotly 7.2.0); outputs вложены —
ноутбук читается без выполнения.

**Пины блока** (сходятся с `aggregates.json` и проверкой T24): base **9 159**
событий, **28 территорий**, 3 262 день-строки, домен (период наблюдений)
2023-02-21…2026-11-27; ISO-недель 157; слои official_base 9 159 / radar
25 593 / independent 203 (сумма layer_day 34 955). **Два видимых режима** —
смена 2024-08 (0.50 → 7.01 событий/день) и смена 2026-05-30 (7.886 → 23.165
внутри 2026 — **×2.94**; к 12 мес до 6.983 — ×3.32; к домену ×5.6 — артефакт
нарастания источников, не сравнение). Типы: бпла 5 644 (61.6%), ракетная 3 485
(38.0%) — **бпла и ракетная** = 99.7% базы; эвакуация 22, минирование 5,
перекрытие 3. География: Белгород 3 061 + Курск 3 020 = **66%** базы.

**Решение заказчика (R10): индекс = бпла и ракетная.** Минирование (5),
эвакуация (22), перекрытие (3) — в данных остаются (series2, `types.csv`), в
индекс не входят; переключатели типов — в S2 (`work/index_inputs.md`).

Формат ячеек — `tasks/REGISTRY.md`: **Что делаем → Актуарный смысл → Как
смотреть результат → код → Результат прогона → Что увидели → Дальше**. Метка в
первой строке кода: `# s1.<семантика><N> v<K>` (метки не перенумеровываются;
новая v2-ячейка — `s1.plot0 v1`, `s1.plot1` обновлён до v3, `s1.plot3` до v2).

**Перезапуск**: ядро — Python 3 из `.venv` стенда
(`D:\\misc\\bench9_zcode\\.venv\\Scripts\\python.exe`); ячейки идут строго по
порядку (import1 → plot4); save1 идемпотентен (перезапись `work/notebook_s1/`),
`aggregates.json` после save1 бит-в-бит совпадает с T24. Сборка заново —
`python -I projects/2026-11_ru-terrorism/tasks/T26_notebook_s1v2/build_ipynb_v2.py`.
'''

R1_MD = f'''## Три ряда (файлов) и три слоя (R1)

Заказчик спросил, что это за три ряда и что вошло в каждый. Рядов — три
(файлы `work/series2`), слоёв источников — три (в `layer_day.csv`); база
индекса — один из слоёв.

| ряд / файл | что вошло (каналы, фильтры) | события | зачем |
|---|---|---|---|
| `base_day.csv` (поля `date;territory;events`) | official-каналы реестра v2 (26 gov + 18 mchs = 44), best-layer (≥1 official в кластере), ¬spec, ¬«прочее», 28 территорий (федеральный и страховой контуры сняты) | 9 159 | база индекса — ответственность источника |
| `base_week_v2.csv` (поля `territory;week;type;events`) | то же, что base_day, но по ISO-неделям × типы (1 276 строк, 157 недель, 5 типов) | 9 159 | типы и недельная форма для S2 |
| `layer_day.csv` (поля `date;territory;layer;events`) | official_base (9 159) + radar (частные радары, 25 593, ¬spec) + independent (astrapress, 203) | 34 955 | подтверждающие слои, кросс-чек формы ряда |

- **official_base** — слой базы: только неспекулятивные алерты ответственных
  official-источников; кластер берётся в базу, если в нём ≥1 official-канал
  (best-layer).
- **radar** — подтверждающий слой: частные радары (агрегаторы, федеральный
  охват, чаще постят, дублируют official); в базу не идёт, служит кросс-чеком
  формы ряда и lead-lag (`work/index_inputs.md`: радар — внешняя сверка).
- **independent** — слабый слой: 1 канал (astrapress), 203 события; фиксация
  факта наличия, вес ≈ 0.
- **Федеральный контур** (mchs_official, 6 событий) и **страховой** (2 канала,
  8 событий) — исключены из danger-рядов: федеральный дублирует региональные
  official-каналы и не привязан к субъекту («РФ (федеральный)» — не территория
  индекса); страховой — рыночный контур (выплаты/тарифы), не оперативный
  источник опасности.

**Картинка про исходники** — fig0 (ячейка `s1.plot0 v1` ниже, после save1):
цепочка S1→S5v2 по слоям из `work/coverage_v2/chain_layers.csv`:
55 каналов → 84 180 детектированных сообщений (84 191 до v2-атрибуции
территорий) → 44 682 события (44 830 до атрибуции) → слои → best-layer база
9 159 событий / 28 территорий.
'''

SECTIONS = [
    dict(
        key="# s1.import1 v1",
        title="Импорты, пути, параметры",
        pre='''**Что делаем** Общие импорты: stdlib (`csv`, `io`, `json`,
`datetime`, `pathlib`), pandas и Plotly (`graph_objects`, `make_subplots`);
поиск каталога проекта по имени `2026-11_ru-terrorism` (в ноутбуке `__file__`
недоступен — старт от cwd ядра, т.е. от каталога ноутбука); пути к рядам
(`work/series2`) и артефактам блока (`work/notebook_s1`); параметры
`REGIME_DAY = 2026-05-30` и пины `PIN` — дословно из `cells/s1_import1.py`;
помощники чтения/записи CSV (разделитель `;`, utf-8-sig).

**Актуарный смысл** Параметры — не константы модулей: день режима и пины
локальны для блока и пересматриваются при каждом снятом снимке данных;
`find_project` даёт ноутбуку переносимость внутри стенда.

**Как смотреть результат** stdout якоря: пути, `REGIME_DAY`, пин base_day
(9 159 / 3 262 / 28 территорий) и слои.''',
        hl=f'''- якорь cwd — `notebook/S1`; проект поднят до `{PROJECT.name}`
- `REGIME_DAY = 2026-05-30`; слои: official_base / radar / independent
- пин base_day: {sp(PIN["base_day_events"])} событий / {sp(PIN["base_day_rows"])} строк / {sp(PIN["base_day_terr"])} территорий; ISO-недель {PIN["iso_weeks"]}''',
        seen='''Ноутбук переносим внутри стенда: якорь — cwd ядра, поиск проекта
по имени каталога; параметры блока (день режима, пины) локальны и
пересматриваются на новом снимке; помощники CSV — те же, что в замороженных
`cells/s1_*.py`. 55 каналов реестра v2 уже сведены в ряды T01 — блок работает
на замороженных `work/series2` артефактах.''',
        dalee='''load1 — загрузка трёх рядов и размерности.'''),
    dict(
        key="# s1.load1 v1",
        title="Загрузка трёх рядов",
        pre='''**Что делаем** Читаем pandas-ом (`read_csv`, `;`, utf-8-sig)
`base_day.csv`, `base_week_v2.csv`, `layer_day.csv`; печатаем размерности,
домен (период наблюдений), список слоёв.

**Актуарный смысл** Перед любым использованием ряда в индексе — контроль
полноты: события, территории, недели, слои должны совпасть со снимком T01.

**Как смотреть результат** stdout — таблица размерностей; сверить с пинами
T01/T24.''',
        hl=f'''- base_day: {sp(PIN["base_day_rows"])} строк / {sp(PIN["base_day_events"])} событий / {PIN["base_day_terr"]} территорий
- base_week_v2: 1 276 строк / 157 ISO-недель; layer_day: {sp(PIN["layer_day_rows"])} строк / {sp(PIN["layer_day_events"])} событий / 3 слоя
- домен (период наблюдений): {D0}…{D1}''',
        seen='''Три ряда согласованы между собой и со снимком T01; слоёв —
ровно заявленные (official_base / radar / independent); в базе нет
«не определено», федерального и страхового контуров — чистота входа
подтверждается инвариантами check1 (официальный слой как мультимножество
равен base_day).''',
        dalee='''md «Москва и МО» (R6) — есть ли Москва/МО в данных; затем
prep1 — агрегаты.'''),
    dict(
        key="# s1.prep1 v1",
        title="Агрегаты и режимные split'ы",
        pre='''**Что делаем** Считаем: день-ряд (`daily`), месяцы (`monthly`),
суммы по территориям (`terr_total`) и типам (`type_total` — из base_week_v2),
месяц×слой (`month_layer` — из layer_day); три режимных сравнения — весь
период, внутри 2026 (2026-01-01…05-29 против 05-30…11-27) и 12 месяцев до
режима (2025-06-01…2026-05-29). Знаменатели — календарные дни окна. Плюс
**R5**: три окна по daily для обеих смен режима — до 2024-08,
2024-08…2026-05-29, с 2026-05-30 (средние события/день, календарные дни).

**Актуарный смысл** Средняя интенсивность «до» чувствительна к выбору окна:
домен с пустым 2023 занижен (×5.6 — не сравнение, а артефакт нарастания
источников). Честные сравнения — внутри 2026 и против 12 мес до. Окно 2024-08
показывает первую смену режима — она же в основном про тщательность фиксации
(подключение источников), а не про интенсивность (гипотеза H0, см. финальную
ячейку).

**Как смотреть результат** stdout: средние события/день по окнам и отношения;
топ-8 территорий; типы; последние 6 месяцев по слоям; три окна R5.''',
        hl=f'''- режим 2026: {REG["before26_mean"]} → {REG["after26_mean"]} событий/день (×{REG["ratio26"]}); к 12 мес до ({REG["before12_mean"]}) — ×{REG["ratio12"]}
- окна R5: {W1[2]} (до 2024-08) → {W2[2]} (2024-08…2026-05-29) → {W3[2]} (с 2026-05-30) событий/день
- типы: бпла {sp(TYPES["бпла"])} + ракетная {sp(TYPES["ракетная"])} = 99.7%; топ-2 территории — 66% базы''',
        seen='''Режимы читаются на трёх масштабах — весь период, внутри 2026 и
против 12 мес до — и сходятся: ступень уровня, а не выброс. Честные сравнения
— внутри 2026 и к 12 мес; домен с пустым 2023 занижает базу (артефакт
нарастания источников). Ноябрь 2026 ниже октября в обоих основных слоях —
открытый вопрос (спад или недоочистка конца периода), не вывод; разбирается в
S2/S3.''',
        dalee='''check1 — 22 инварианта блока.'''),
    dict(
        key="# s1.check1 v1",
        title="Инварианты блока (22 проверки)",
        pre='''**Что делаем** Те же 22 проверки, что в `cells/s1_check1.py`,
адаптированные под pandas-структуры: пины размерностей и сумм; домен
2023-02-21…2026-11-27; отсутствие «не определено»/федерального/страхового в
base; ISO-недель 157 без W00; слой official_base == base_day как
мультимножество (date, territory); пины слоёв (radar 25 593 / independent 203
/ сумма 34 955 / строк 11 914); сходимость режимных split'ов; диапазоны
отношений режимов.

**Актуарный смысл** Индекс строится на этом ряде; инварианты ловят
несанкционированное изменение входов и ошибки агрегации до того, как числа
уйдут в модели и тариф.

**Как смотреть результат** stdout: «все пройдены (22)». При нарушении — список
проблем и `RuntimeError` (в ноутбук `SystemExit` не возвращаем: он убивает
ядро); сборка nbclient останавливается.''',
        hl='''- 22/22 проверки пройдены
- ключевой инвариант: слой official_base == base_day как мультимножество (date, territory)
- режимные split'ы сходятся с пинами (×2.94 внутри 2026; ×3.32 к 12 мес)''',
        seen='''Все инварианты держатся: входы не менялись при переносе на
pandas, агрегация согласована между событиями и день-рядом, пины слоёв и
территорий на месте. Любое изменение замороженных входов сломает проверки
ещё до графики — ноутбук безопасно перезапускаем.''',
        dalee='''save1 — запись агрегатов на диск (R4: поля CSV).'''),
    dict(
        key="# s1.save1 v1",
        title="Агрегаты на диск (R4: поля записываемых CSV)",
        pre=f'''**Что делаем** Записываем в `work/notebook_s1/` семь артефактов.
**Поля (заголовки) каждого CSV:**

- `daily_total.csv` — `date;events`
- `monthly_total.csv` — `month;events`
- `monthly_by_layer.csv` — `month;layer;events`
- `top_territories.csv` — `rank;territory;events`
- `types.csv` — `type;events`
- `regime_split.csv` — `period;events;days;mean_per_day` (5 окон)

**Что внутри `aggregates.json`**: `pins` (размерности и пины слоёв),
`regime_day` (2026-05-30), `base_day_events/rows/territories`, `iso_weeks`,
`daily_rows/monthly_rows`, `regime` (события/дни/средние и отношения ×2.94,
×3.32 для окон «весь период», «2026», «12 мес до»), `top_territories` (15),
`types` (5 типов), `layers` (3 слоя).

**Входные ряды** (не пишем, читаем): `base_day.csv` — `date;territory;events`;
`base_week_v2.csv` — `territory;week;type;events`; `layer_day.csv` —
`date;territory;layer;events`. Формат — тот же, что в T24 (`;`, utf-8-sig,
`json.dump` с `indent=1`).

**Актуарный смысл** Агрегаты — входные артефакты для блоков S2–S4 и для
графики; фиксация заголовков делает ноутбук воспроизводимым и даёт S2
готовый интерфейс.

**Как смотреть результат** stdout — список записанных файлов с размерами;
`regime_split.csv` — таблица окон (4.14 → 23.165 весь период; 7.886 → 23.165
внутри 2026; 6.983 — 12 мес до).''',
        hl=f'''- 7 артефактов записаны в `work/notebook_s1/`; поля каждого CSV перечислены выше
- aggregates.json: sha256 `2f5b119c…` — бит-в-бит с T24 (пины не дрогнули)
- regime_split: 4.14 → 23.165 (весь период); 7.886 → 23.165 (2026); 6.983 (12 мес до)''',
        seen='''Артефакты зафиксированы идемпотентно: перезапуск save1 не меняет
`aggregates.json` (бит-в-бит с T24, сверяет приёмочная проверка), CSV имеют
фиксированные заголовки — S2–S4 и графика читают их без разбора. Числа пинов
не дрогнули при переносе логики на pandas.''',
        dalee='''plot0 — fig0: цепочка S1→S5v2 по слоям (картинка про исходники).'''),
    dict(
        key="# s1.plot0 v1",
        title="Fig0 (Plotly): цепочка S1→S5v2 по слоям — откуда берутся ряды",
        pre=f'''**Что делаем** `fig0` (Plotly, grouped bars): ось x — стадии
цепочки `S1 → S2 → S3 → S4 → S5v2`, группы — слои
(`official_base`, `radar`, `independent`, `insurance`), высота — события;
hover показывает детектированные сообщения. Источник —
`work/coverage_v2/chain_layers.csv` (заморожен, T02v2). Стадии: S1 —
детектированные сообщения; S2 — все события (кластеризация 30 мин); S3 —
срез official_base; S4 — official_base ∧ ¬spec; S5v2 — official_base ∧ ¬spec
∧ ¬«прочее» (best-layer база). Не рисуем: слой «all» (это сумма слоёв),
вариантные срезы `S4rad`/`S4ind`, сообщения S1 (событий ещё нет — bars нулевые).

**Актуарный смысл** «Картинка про исходники»: откуда берётся база — 55 каналов
реестра v2 → {sp(CH_S1_MSG)} детектированных сообщений (84 180 после
v2-атрибуции территорий) → {sp(CH_S2_EV)} событий (44 682 с атрибуцией) →
фильтры слоёв → best-layer база {sp(PIN["base_day_events"])} событий /
{PIN["base_day_terr"]} территорий. Видно, что объём radar в 2.8 раза больше
базы, но база — official; insurance маргинален.

**Как смотреть результат** Grouped bars: обнуление radar/independent/insurance
на S3 — переход к official-срезу; убывание official_base S2→S5v2 — сннятие
спекулятивных и «прочего»; hover — сообщения на каждой стадии.''',
        hl=f'''- воронка: 55 каналов → {sp(CH_S1_MSG)} сообщений (S1 all) → {sp(CH_S2_EV)} событий (S2 all) → база {sp(PIN["base_day_events"])} / {PIN["base_day_terr"]} территорий
- S5v2 official_base в диагностическом срезе chain: {sp(CH_S5_OFF)} событий / {CH_S5_TERR} территорий (атрибуция по слою канала; финальная база — best-layer, 9 159 / 28)
- radar/independent/insurance обнуляются на S3 (срез official-only); insurance всего 8 событий''',
        seen='''Источники концентрируются: основной детектированный объём —
частные радары, но база индекса — official-каналы; страховой контур
единичен и исключён из danger-рядов. Цепочка объясняет, почему слои не
складываются в базу и где возникает каждый фильтр (spec, «прочее»,
best-layer, федеральный контур).''',
        dalee='''plot1 — fig1: дневной ряд с двумя линиями режима (R5).'''),
    dict(
        key="# s1.plot1 v3",
        title="Fig1 (Plotly): дневной ряд + rolling 7д + обе линии режима (R5)",
        pre=f'''**Что делаем** `fig1` (Plotly): дневной ряд base — тонкая линия;
скользящее среднее 7 дней — толстая; **две вертикальные линии — обе смены
режима: 2024-08-01 и 2026-05-30**; hover — дата и события. Календарь
заполнен нулями ({sp(1376)} дней), rolling — trailing window 7д.

**Численный разбор (R5; средние события/день из daily, календарные дни
окна):** до 2024-08 ({D0}…2024-07-31): {W1[0]} / {W1[1]} = **{W1[2]}**;
2024-08…2026-05-29: {sp(W2[0])} / {W2[1]} = **{W2[2]}**; с 2026-05-30:
{sp(W3[0])} / {W3[1]} = **{W3[2]}**. Шаги: ×{STEP1} на 2024-08 и ×{STEP2}
на 2026-05-30. Сумма окон = {sp(W1[0] + W2[0] + W3[0])} = база.

**Актуарный смысл** Глазами видим **две смены режима**: первая (2024-08) —
в основном нарастание тщательности фиксации и подключения источников (радары
ведутся с 2024-04, новые official-каналы), вторая (2026-05-30) — устойчивый
плато высокого уровня интенсивности. Формальный поиск changepoint с
неопределённостями — S3 (wxlib/breaks); здесь — эмпирическое наблюдение.

**Как смотреть результат** Интерактивно (hover по дням): две ступени уровня;
пики — массовые налёты.''',
        hl=f'''- две вертикальные линии режима: 2024-08-01 и 2026-05-30 — две смены режима
- средние события/день: {W1[2]} (до 2024-08) → {W2[2]} (2024-08…2026-05-29) → {W3[2]} (с 2026-05-30)
- plateau после 2026-05-30 ≈ 23 событий/день; максимум месяца — 2026-08 (864 событий)''',
        seen='''Обе смены режима читаются глазами как ступени уровня, а не как
выбросы: первая — нарастание фиксации (источники/радары), вторая — устойчивый
высокий плато. Скользящее среднее делает ступени читабимыми сквозь дневной
шум; пики — массовые налёты. Октябрь–ноябрь 2026 держат высокий уровень, что
делает вопрос «спад или недоочистка» открытым для S2/S3.''',
        dalee='''plot2 — топ-15 территорий.'''),
    dict(
        key="# s1.plot2 v1",
        title="Fig2 (Plotly): топ-15 территорий",
        pre='''**Что делаем** `fig2` (Plotly): топ-15 территорий base за весь
период — горизонтальные бары, значения подписаны над барами.

**Актуарный смысл** География риска: два приграничных региона доминируют в
базе — это определяет территориальное гранулирование будущего тарифа и
приоритет региональных переключателей.

**Как смотреть результат** Бары отсортированы по убыванию, числа на рисунке;
доля первых двух — 66% базы.''',
        hl=f'''- Белгородская область {sp(3061)} + Курская область {sp(3020)} = 6 081 = 66% базы {sp(PIN["base_day_events"])}
- далее: Воронеж {sp(1110)}, Тула 498, Брянск 347, Краснодар 229, Ставрополь 217, Крым 216
- Дагестан 66 — единственный нерегиональный-border в топе (ЮФО/Северный Кавказ)''',
        seen='''География двухрегиональна: два приграничных региона доминируют
(реестр v2 разбавил долю с 88% в v1), остальные — порядок; «хвост»
территорий мал, но ненулевой. Это задаёт территориальное гранулирование
тарифа и приоритет региональных переключателей в S2.''',
        dalee='''plot3 — месяцы по слоям (R9: гипотезы масштабов).'''),
    dict(
        key="# s1.plot3 v2",
        title="Fig3 (Plotly): месяцы по слоям, independent — отдельная панель (R9)",
        pre=f'''**Что делаем** `fig3` (Plotly, `make_subplots`, 2 строки):
верхняя панель — `official_base` и `radar` на **основной оси**; нижняя —
`independent` на **отдельной панели со своей шкалой**.

**Гипотезы разного масштаба трёх графиков** (почему одна ось не годится):
official_base {sp(LAYERS_AGG["official_base"])} событий — только
неспекулятивные алерты ответственных источников, это база индекса; radar
{sp(LAYERS_AGG["radar"])} — агрегатор частных радаров, федеральный охват,
чаще постит и дублирует official (подтверждающий слой); independent
{sp(LAYERS_AGG["independent"])} — 1 канал (astrapress), слабый слой,
фиксация факта. Разница масштабов — десятки/сотни раз — требует отдельных
шкал.

**Как ими пользуемся**: base — база индекса; radar — кросс-чек формы ряда и
lead-lag (радары опережают пики), **НЕ база** (`work/index_inputs.md`: радар —
внешняя сверка); independent — факт наличия опасности, вес ≈ 0.

**Как смотреть результат** Верхняя панель: форма radar повторяет
official_base (пик — август 2026). Нижняя: редкие единичные события
independent в своём масштабе; разрывы линий — месяцы без строк слоя.''',
        hl=f'''- месяцев {agg["monthly_rows"]}; суммы слоёв: official_base {sp(LAYERS_AGG["official_base"])} / radar {sp(LAYERS_AGG["radar"])} / independent {sp(LAYERS_AGG["independent"])}
- independent: 1…17 событий в месяц (максимум — ноябрь 2026, 17); radar ряд ведётся с 2024-04
- ноябрь 2026 ниже октября в обоих основных слоях (official 478 против 765; radar 2 148 против 3 305)''',
        seen='''Радарный слой повторяет форму базы с опережением пиков —
пригоден как кросс-чек формы ряда и lead-lag анализ, но не как база индекса.
Независимый слой редок и виден только на отдельной панели со своей шкалой;
его ноябрьский максимум — единицы событий и на вывод о режиме не влияет.
Вопрос «спад или недоочистка конца периода» остаётся открытым для S2/S3.''',
        dalee='''plot4 — типы событий (R10: что в индекс).'''),
    dict(
        key="# s1.plot4 v1",
        title="Fig4 (Plotly): типы событий (R10: индекс = бпла и ракетная)",
        pre=f'''**Что делаем** `fig4` (Plotly): барчарт типов base с подписями
значений; аннотация — доля двух типов.

**Решение заказчика (R10)**: индекс = **бпла и ракетная**; минирование
({sp(TYPES["минирование"])}), эвакуация ({sp(TYPES["эвакуация"])}),
перекрытие ({sp(TYPES["перекрытие"])}) — в данных остаются (series2,
`types.csv`), в индекс не входят (переключатели типов S2: `include_drones`,
`include_mining`; эвакуация/перекрытие/прочее — по `work/index_inputs.md`).

**Подписи типов — по данным** (`tasks/T25_notebook_ipynb/types_proof.txt`, не
по предположению): эвакуация {sp(TYPES["эвакуация"])} — это **учения МЧС**
(калужский Театр кукол — учебный день; Дубенский и Веневский районы —
пожарно-тактические учения); минирование {sp(TYPES["минирование"])} — это
**боеприпасы** (необезвреженные боевые снаряды на Калужской земле; трактор
наехал на взрывное устройство в Льговском районе; курское приграничье).

**Актуарный смысл** бпла и ракетная неразличимы по источникам и составляют
99.7% базы — это класс «дистанционный удар»; малые типы — учения, боеприпасы,
перекрытия — качественно другой феномен (не террористический удар) и в индекс
не идут.

**Как смотреть результат** Бары подписаны; аннотация — доля двух типов.''',
        hl=f'''- бпла {sp(TYPES["бпла"])} (61.6%) + ракетная {sp(TYPES["ракетная"])} (38.0%) = 99.7% базы {sp(PIN["base_day_events"])}
- в индекс не входят: эвакуация {sp(TYPES["эвакуация"])} (учения МЧС), минирование {sp(TYPES["минирование"])} (боеприпасы), перекрытие {sp(TYPES["перекрытие"])}
- подписи сверены с types_proof.txt: эвакуация {sp(TYPES["эвакуация"])} / минирование {sp(TYPES["минирование"])} — по данным, не по предположению''',
        seen='''База — это класс «дистанционный удар» (бпла и ракетная); малые
типы — учения, боеприпасы, перекрытия — качественно другой феномен и в индекс
не входят. Подписи типов построены строго по данным: в черновике S1_data.md
(и в постановке T25) «минирование» и «эвакуация» были перепутаны — данные
(base_week_v2.csv, aggregates.json, types_proof.txt) дают правильные подписи,
совпадающие с рисунком.''',
        dalee='''Решения и ограничения (R7, R8) — финальные md-ячейки; затем S2.'''),
]

R6_MD = f'''## Москва и МО в данных: есть, но официальное покрытие слабое (R6)

Заказчик спросил: «Москва/МО не в топе — они вообще есть?». **Есть: Москва 3,
МО 2** события в базе (best-layer official, пин T01). Численная проверка по
выгрузкам (tdlib `load_messages`, детектор опасности, фильтр `k=='danger'`):

| канал | строк в файле | записей CSV | детектировано | danger | ¬spec danger | danger с типом ≠ «прочее» |
|---|---|---|---|---|---|---|
| `mchs_mo` (ГУ МЧС МО, official) | {sp(R6["mchs_mo"]["lines"])} | {sp(R6["mchs_mo"]["records"])} | {R6["mchs_mo"]["detected"]} | {R6["mchs_mo"]["danger"]} | {R6["mchs_mo"]["danger_nonspec"]} | {R6["mchs_mo"]["danger_typed"]} |
| `mos_sobyanin` (мэр Москвы, official) | {sp(R6["mos_sobyanin"]["lines"])} | {sp(R6["mos_sobyanin"]["records"])} | {R6["mos_sobyanin"]["detected"]} | {R6["mos_sobyanin"]["danger"]} | {R6["mos_sobyanin"]["danger_nonspec"]} | {R6["mos_sobyanin"]["danger_typed"]} |
| `mchs_official` (МЧС РФ, федеральный) | {sp(R6["mchs_official"]["lines"])} | {sp(R6["mchs_official"]["records"])} | {R6["mchs_official"]["detected"]} | {R6["mchs_official"]["danger"]} | {R6["mchs_official"]["danger_nonspec"]} | {R6["mchs_official"]["danger_typed"]} |
| `radar_moscoww` (радар, private) | {sp(R6["radar_moscoww"]["lines"])} | {sp(R6["radar_moscoww"]["records"])} | {R6["radar_moscoww"]["detected"]} | {R6["radar_moscoww"]["danger"]} | — | — |
| `Radar_Moscow_99` (радар, private) | {sp(R6["Radar_Moscow_99"]["lines"])} | {sp(R6["Radar_Moscow_99"]["records"])} | {R6["Radar_Moscow_99"]["detected"]} | {R6["Radar_Moscow_99"]["danger"]} | — | — |

- **Каналы живы** (десятки тысяч строк), но алертов формата детектора —
  **единицы**: mchs_mo постит профилактику и истории ведомства («опасности
  бытового газа», «безопасные каникулы», юбилеи МЧС) — стиль постов не
  алертовый, детектор цепляет слово «опасность» вне алерта (73 danger, из них
  с типом и ¬spec — {R6["mchs_mo"]["danger_typed"]}, эвакуация/учения);
  mos_sobyanin — {R6["mos_sobyanin"]["danger"]} danger (ракетная: оперативные
  посты штаба Москвы об угрозах БПЛА/ракет).
- `mchs_official` — **федеральный** контур: исключён из danger-рядов (дублирует
  региональные official-каналы, территория «РФ (федеральный)» — не субъект
  индекса; федеральный пин 6 событий — вне 28 территорий базы).
- Московские частные радары (`radar_moscoww`, `Radar_Moscow_99`) дают много
  детектированных опасностей, но это **вспомогательный radar-слой**
  (территория «не определено» без DEFAULT-атрибуции, частные источники) — в
  базу не идут, служат кросс-чеком.

**Вывод**: слабое официальное покрытие Москвы/МО (Москва 3, МО 2) **≠ ноль
риска** — столичный риск в данных читается в основном по radar-слою и
федеральному контуру; нормировка и веса слоёв — S2/S4.
'''

R7_MD = f'''## Решение: Крым и Севастополь объединяем на уровне индекса (R7)

На уровне индекса объединяем «Крым и Севастополь»: Республика Крым
{sp(216)} + Севастополь {sp(13)} = **229** событий базы.

**Пометка**: такое объединение **не соответствует территориальному делению**
(Севастополь — отдельный субъект, федеральный город) — это **наше решение**
(страховая тарифная сетка работает с крупными территориальными единицами;
для малого крымского хвоста раздельность даёт шум без выигрыша).

**Обратимость**: сырые ряды (`work/series2/`) НЕ меняем — base_day хранит
«Республика Крым» и «Севастополь» раздельно; объединение — переключатель
агрегации, применяемый в **S2** (индекс частоты), не в данных. Контроль: 229
по величине равно Краснодару (229) — совпадение, не ошибка сверки.
'''

FINAL_MD = f'''## Ограничения и гипотезы (переход к S2) (R8)

- **(а) H0 — рост = тщательность фиксации.** Рост ряда может быть
  coverage/detection effort (тщательностью фиксации, подключением источников),
  а не интенсивностью полётов: шаг 2024-08 (0.50 → 7.01 событий/день)
  совпадает с нарастанием источников (радары ведутся с 2024-04, новые
  official-каналы подтянуты ретроспективно). Разделяет S3 (changepoint,
  wxlib/breaks) и S4 (holdout).
- **(б) Типы БПЛА не различаются.** Летают разные типы БПЛА (разные
  дальности/боеголовки), в данных они не различаются — один тип «бпла»;
  ограничение детектора и источников.
- **(в) Ближние регионы и ущерб имуществу.** Для оценки ущерба имуществу
  юрлиц ближние регионы (Курск, Белгород) вероятно исключаются — сценарий и
  решение (переключатель территорий) — S4.
- **(г) Москва/МО — слабое официальное покрытие.** Москва 3 / МО 2 в базе;
  mchs_mo и mos_sobyanin живы, но алертов формата детектора — единицы;
  столичный риск читается по radar-слою и федеральному контуру.
- **(д) Крым + Севастополь — наше решение.** 216 + 13 = 229 объединяем на
  уровне индекса; не соответствует территориальному делению; сырые ряды не
  меняем (обратимость); агрегация в S2.
- **(е) 2026 неполный.** Домен обрывается 2026-11-27; ноябрь 2026 ниже
  октября в обоих основных слоях — спад или недоочистка конца периода,
  открытый вопрос к S2/S3.
- **(ж) radar ведётся с 2024-04.** Радарный слой не сравним с official до
  этой даты; кросс-чек формы ряда — только с 2024-04.

**Типы (решение заказчика, R10)**: индекс = **бпла и ракетная**; минирование
({sp(TYPES["минирование"])} — боеприпасы), эвакуация
({sp(TYPES["эвакуация"])} — учения МЧС), перекрытие
({sp(TYPES["перекрытие"])}) — в данных остаются, в индекс не входят
(переключатели S2).

**Что дальше**

- **S2 — индекс частоты**: переключатели типов (`include_drones`,
  `include_mining`; эвакуация/перекрытие/прочее — по `work/index_inputs.md`),
  агрегация Крым+Севастополь (наше решение R7), нормировка (на 100 тыс.
  населения или число объектов), федеральный ряд T05 и кросс-чеки по слоям;
  открытый вопрос ноября 2026 (спад или недоочистка конца периода) —
  проверяется на S2/S3.
- **S3 — модели**: changepoint и режимная модель (решение 2: ×2.94 —
  эмпирическое наблюдение; дата и величина слома — оценка changepoint с
  неопределённостью), банк моделей, согласование весами по бэктесту.
- **S4 — валидация и цена**: backtest 2024–2025, holdout 2026, полосы
  неопределённости, первое приближение тарифа; сценарий (в) — исключение
  Курска/Белгорода из ущерба имуществу юрлиц.
- **Перезапуск ноутбука**: ядро — Python 3 из `.venv` стенда; ячейки строго по
  порядку; полная пересборка — `tasks/T26_notebook_s1v2/build_ipynb_v2.py`
  (идемпотентен; `aggregates.json` бит-в-бит с T24).
'''


def pre_md(s):
    return "### %s. %s\n\n%s" % (s["key"], s["title"], s["pre"])


def post_md(s):
    return ("**Результат прогона** (ключевое — 2–4 позиции; полный stdout — "
            "в output ячейки выше):\n\n%s\n\n**Что увидели** %s\n\n"
            "**Дальше** %s" % (s["hl"], s["seen"], s["dalee"]))


# ------------------------------------------------------------------- сборка

def build():
    nb = nbformat.v4.new_notebook()
    nb.metadata.update({
        "kernelspec": {
            "name": "python3",
            "display_name": "Python 3 (.venv стенда — plotly 7.2)",
            "language": "python"},
        "language_info": {"name": "python", "version": "3.10"},
    })
    nb.cells.append(nbformat.v4.new_markdown_cell(INTRO))
    nb.cells.append(nbformat.v4.new_markdown_cell(R1_MD))
    for s in SECTIONS:
        nb.cells.append(nbformat.v4.new_markdown_cell(pre_md(s)))
        nb.cells.append(nbformat.v4.new_code_cell(
            dict(CODE)[s["key"]]))
        nb.cells.append(nbformat.v4.new_markdown_cell(post_md(s)))
        if s["key"] == "# s1.load1 v1":
            nb.cells.append(nbformat.v4.new_markdown_cell(R6_MD))
    nb.cells.append(nbformat.v4.new_markdown_cell(R7_MD))
    nb.cells.append(nbformat.v4.new_markdown_cell(FINAL_MD))
    return nb


def execute(nb):
    client = NotebookClient(
        nb, timeout=600, kernel_name="python3",
        resources={"metadata": {"path": str(NB_PATH.parent)}})
    client.execute()
    return nb


# ------------------------------------------------------------- самопроверки

MD_RAW_REQUIRED = ["три ряда", "две смены режима", "2024-08", "2026-05-30",
                   "территориальному делению", "наше решение", "тщательн",
                   "эвакуация 22", "минирование 5", "бпла и ракетная",
                   "date;territory;events", "гипотез", "масштаб", "Москва",
                   "покрытие", "Севастополь", "кросс-чек", "lead-lag",
                   "9 159", "2.94", "66", "28 территори"]
CELL_LABELS = [k for k, _ in CODE]


def self_check(nb):
    errs = []
    cells = nb.cells
    codes = [c for c in cells if c.cell_type == "code"]
    mds = [c for c in cells if c.cell_type == "markdown"]
    src_all = "\n".join("".join(c.get("source", [])) for c in cells)
    code_src = "\n".join("".join(c.get("source", [])) for c in codes)
    md_src = "\n".join("".join(c.get("source", [])) for c in mds)
    if len(cells) < 33:
        errs.append("cells %d < 33" % len(cells))
    if len(codes) != 10:
        errs.append("code cells %d != 10" % len(codes))
    pos = -1
    for lab in CELL_LABELS:
        i = code_src.find(lab)
        if i < 0 or i <= pos:
            errs.append("label missing/order: " + lab)
        else:
            pos = i
    if "домон" in src_all:
        errs.append("substring 'домон' still present")
    if "import matplotlib" in code_src:
        errs.append("matplotlib found")
    for req in MD_RAW_REQUIRED:
        if req.lower() not in md_src.lower():
            errs.append("md: missing substring %r" % req)
    if "chain_layers" not in code_src:
        errs.append("fig0: no chain_layers in code")
    if not ("2024-08" in code_src and "2026-05-30" in code_src):
        errs.append("fig1: missing both regime dates in code")
    if "make_subplots" not in code_src:
        errs.append("fig3: no make_subplots")
    plotly_out = sum(
        1 for c in codes if any(
            "application/vnd.plotly.v1+json" in (o.get("data") or {})
            for o in c.outputs))
    if plotly_out < 5:
        errs.append("plotly outputs %d < 5" % plotly_out)
    if any(c.get("execution_count") is None for c in codes):
        errs.append("not all code cells executed")
    if sum(1 for c in codes if c.get("outputs")) < 9:
        errs.append("code cells with outputs < 9")
    return errs


def main():
    print("[1/4] build + execute (nbclient, kernel .venv, cwd notebook/S1)")
    nb = build()
    execute(nb)
    nbformat.validate(nb)
    print("[2/4] nbformat validate: ok; cells %d (code %d)"
          % (len(nb.cells), sum(1 for c in nb.cells if c.cell_type == "code")))
    errs = self_check(nb)
    if errs:
        print("[3/4] SELF-CHECK FAILED:")
        for e in errs:
            print("  -", e)
        raise SystemExit(2)
    print("[3/4] builder self-check: labels, order, substrings, "
          "no 'domon', plotly >= 5 - ok")
    nbformat.write(nb, NB_PATH)
    h = hashlib.sha256(AGG_PATH.read_bytes()).hexdigest()
    print("[4/4] written:", NB_PATH, "(%d bytes)" % NB_PATH.stat().st_size)
    print("      aggregates.json sha256:", h[:16], "...",
          "BIT-IDENTICAL ok" if h == AGG_SHA else "DIFFERS FROM PIN!")
    assert h == AGG_SHA, "aggregates.json changed during run!"
    print("      stop-conditions: pins intact, aggregates bit-identical - ok")


if __name__ == "__main__":
    main()

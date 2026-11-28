#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T25: сборка исполненного ноутбука notebook/S1/S1.ipynb.

Собирает ноутбук программно (nbformat): markdown-ячейки по формату REGISTRY
(Что делаем → Актуарный смысл → Как смотреть результат → код → Результат прогона →
Что увидели → Дальше) + 9 код-ячеек с метками # s1.<семантика><N> v<K>.
Исполнение — nbclient на ядре .venv стенда (python3). Графика — только Plotly
(4 фигуры; independent — отдельная панель make_subplots).

Два прохода (сборка идемпотентна, перезапускаема одной командой):
  1) сборка с заглушкой «Результата прогона» + исполнение — захват реального
     stdout каждой код-ячейки;
  2) сборка с подставленным реальным выводом + исполнение + запись S1.ipynb.

Агрегаты переносятся из notebook/S1/cells/s1_*.py (числа бит-в-бит == пинам T24;
aggregates.json после save1 не меняется). Пишет только notebook/S1/S1.ipynb
(save1 идемпотентно перезаписывает work/notebook_s1/ — допускается TASK).

Запуск:  python -I tasks/T25_notebook_ipynb/build_ipynb.py   (из корня стенда,
интерпретатор .venv стенда).
"""
import asyncio
import re
from pathlib import Path

import nbformat
from nbclient import NotebookClient

try:  # шум zmq на Windows не влияет на результат
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
except AttributeError:
    pass

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]                     # projects/2026-11_ru-terrorism
NB_PATH = PROJECT / "notebook" / "S1" / "S1.ipynb"
NB_DIR = PROJECT / "work" / "notebook_s1"
OUT_TOKEN = "%%OUT%%"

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
print("домон base_day:", base_day["date"].min(), "...", base_day["date"].max())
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

print("месяцев в ряду:", len(monthly), "домон:", monthly["month"].min(), "...",
      monthly["month"].max())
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
check(base_day["date"].min() == "2023-02-21", "домон min != 2023-02-21")
check(base_day["date"].max() == "2026-11-27", "домон max != 2026-11-27")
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
      == PIN["base_day_events"], "split 2026 не сходится с домоном")
check((after / days_after) > 1.5 * (before / days_before),
      "режим к домону не подтверждён")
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

CODE_PLOT1 = '''# s1.plot1 v2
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
fig1.add_vline(x=pd.Timestamp("2026-05-30"),
               line=dict(dash="dash", color="red"),
               annotation_text="режим ×2.94 в 2026 (с 2026-05-30)",
               annotation_position="top left",
               annotation_font_color="red")
fig1.update_layout(
    title="Дневной ряд base (официальная частота) + скользящее среднее 7д; "
          "вертикальная линия — режим 2026-05-30",
    xaxis_title="дата", yaxis_title="событий в день",
    hovermode="x unified", template="plotly_white",
    legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right",
                x=1))
print("fig1: календарных дней %d, ненулевых %d, максимум %d событий/день, "
      "линия режима 2026-05-30" % (len(y), int((y > 0).sum()), int(y.max())))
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

CODE_PLOT3 = '''# s1.plot3 v1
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

CODE = {
    "s1.import1 v1": CODE_IMPORT1,
    "s1.load1 v1": CODE_LOAD1,
    "s1.prep1 v1": CODE_PREP1,
    "s1.check1 v1": CODE_CHECK1,
    "s1.save1 v1": CODE_SAVE1,
    "s1.plot1 v2": CODE_PLOT1,
    "s1.plot2 v1": CODE_PLOT2,
    "s1.plot3 v1": CODE_PLOT3,
    "s1.plot4 v1": CODE_PLOT4,
}

# ------------------------------------------------------------- текст (markdown)

INTRO = '''# Блок S1 «Данные» — страхование терроризма и диверсий (РФ)

Исполненный ноутбук блока S1 (S1 v1, 27.11.2026): замороженные ряды T01
(`work/series2`) → агрегаты (`work/notebook_s1/`) → четыре фигуры **Plotly**
(графика D3-HTML v1 superseded). Собран программно (nbformat) и исполнен
nbclient на ядре `.venv` стенда (pandas 2.3.3, plotly 7.2.0); outputs вложены —
ноутбук читается без выполнения.

**Пины блока** (сходятся с `aggregates.json` и проверкой T24): base **9 159**
событий, **28 территорий**, 3 262 день-строки, домон 2023-02-21…2026-11-27;
ISO-недель 157; слои official_base 9 159 / radar 25 593 / independent 203
(сумма layer_day 34 955); режим с **2026-05-30**: внутри 2026 7.886 → 23.165
событий/день — **×2.94**; к 12 мес до (6.983) — ×3.32; к домону (4.14) — ×5.6
(артефакт нарастания источников, не сравнение). Типы: бпла 5 644 (61.6%),
ракетная 3 485 (38.0%) — два типа = 99.7% базы; эвакуация 22, минирование 5,
перекрытие 3. География: Белгород 3 061 + Курск 3 020 = 66% базы.

Формат ячеек — `tasks/REGISTRY.md`: **Что делаем → Актуарный смысл → Как
смотреть результат → код → Результат прогона → Что увидели → Дальше**. Метка в
первой строке кода: `# s1.<семантика><N> v<K>` (метки не перенумеровываются).

**Перезапуск**: ядро — Python 3 из `.venv` стенда
(`D:\\misc\\bench9_zcode\\.venv\\Scripts\\python.exe`); ячейки идут строго по
порядку (import1 → plot4); save1 идемпотентен (перезапись `work/notebook_s1/`),
`aggregates.json` после save1 бит-в-бит совпадает с T24. Сборка заново —
`python -I projects/2026-11_ru-terrorism/tasks/T25_notebook_ipynb/build_ipynb.py`.
'''

FINAL = '''## Что дальше

- **S2 — индекс частоты**: переключатели типов (`include_drones`,
  `include_mining`; эвакуация/перекрытие/прочее — по `work/index_inputs.md`),
  нормировка (на 100 тыс. населения или число объектов), федеральный ряд T05 и
  кросс-чеки по слоям; открытый вопрос ноября 2026 (спад или недоочистка конца
  периода) — проверяется на S2/S3.
- **S3 — модели**: changepoint и режимная модель (решение 2: ×2.94 —
  эмпирическое наблюдение; дата и величина слома — оценка changepoint с
  неопределённостью), банк моделей, согласование весами по бэктесту.
- **S4 — валидация и цена**: backtest 2024–2025, holdout 2026, полосы
  неопределённости, первое приближение тарифа.
- **Перезапуск ноутбука**: ядро — Python 3 из `.venv` стенда; ячейки строго по
  порядку; полная пересборка — скриптом `build_ipynb.py` (идемпотентен).
'''

SECTIONS = [
    dict(
        key="s1.import1 v1",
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
        seen='''Ядро стартует с cwd = `notebook/S1` (nbclient исполняет ноутбук в
его каталоге), `find_project` поднялся до `projects/2026-11_ru-terrorism`;
выведенные пины равны пинам T24. 55 каналов реестра v2 уже сведены в ряды T01 —
блок работает на замороженных `work/series2` артефактах.''',
        dalee='''load1 — загрузка трёх рядов и размерности.'''),
    dict(
        key="s1.load1 v1",
        title="Загрузка трёх рядов",
        pre='''**Что делаем** Читаем pandas-ом (`read_csv`, `;`, utf-8-sig)
`base_day.csv`, `base_week_v2.csv`, `layer_day.csv`; печатаем размерности,
домон, список слоёв.

**Актуарный смысл** Перед любым использованием ряда в индексе — контроль
полноты: события, территории, недели, слои должны совпасть со снимком T01.

**Как смотреть результат** stdout — таблица размерностей; сверить с пинами
T01/T24.''',
        seen='''Размерности == пинам: base_day 3 262 строк / 9 159 событий /
28 территорий; base_week_v2 1 276 строк / 157 ISO-недель; layer_day 11 914
строк / 34 955 событий / 3 слоя. Слоёв ровно три; «не определено» и
федеральный/страховой контуры в base отсутствуют.''',
        dalee='''prep1 — агрегаты (месяцы, территории, типы, слои, режимные
split'ы).'''),
    dict(
        key="s1.prep1 v1",
        title="Агрегаты и режимные split'ы",
        pre='''**Что делаем** Считаем: день-ряд (`daily`), месяцы (`monthly`),
суммы по территориям (`terr_total`) и типам (`type_total` — из base_week_v2),
месяц×слой (`month_layer` — из layer_day); три режимных сравнения — весь
период, внутри 2026 (2026-01-01…05-29 против 05-30…11-27) и 12 месяцев до
режима (2025-06-01…2026-05-29). Знаменатели — календарные дни окна.

**Актуарный смысл** Средняя интенсивность «до» чувствительна к выбору окна:
домон с пустым 2023 занижен (×5.6 — не сравнение, а артефакт нарастания
источников). Честные сравнения — внутри 2026 и против 12 мес до.

**Как смотреть результат** stdout: средние события/день по окнам и отношения;
топ-8 территорий; типы; последние 6 месяцев по слоям.''',
        seen='''Режим внутри 2026 — **×2.94** (7.886 → 23.165 событий/день);
к 12 мес до — **×3.32** (6.983); к домону ×5.6 — артефакт нарастания, не
сравнение. Белгород 3 061 + Курск 3 020 = 66% базы (реестр v2 разбавил
двухрегиональность; в v1 было 88%). Ноябрь 2026 (до 27.11) ниже октября в
обоих основных слоях (official 478/27дн против 765/31дн; radar 2 148 против
3 305) — либо начало спада, либо недоочистка конца периода; открытый вопрос к
S2/S3, не вывод.''',
        dalee='''check1 — 22 инварианта блока.'''),
    dict(
        key="s1.check1 v1",
        title="Инварианты блока (22 проверки)",
        pre='''**Что делаем** Те же 22 проверки, что в `cells/s1_check1.py`,
адаптированные под pandas-структуры: пины размерностей и сумм; домон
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
        seen='''22/22 пройдены. Ключевой инвариант — «слой official_base ==
base_day» как мультимножество (date, territory) — держится: best-layer и
territories v2 согласованы между событиями и день-рядом.''',
        dalee='''save1 — запись агрегатов на диск.'''),
    dict(
        key="s1.save1 v1",
        title="Агрегаты на диск",
        pre='''**Что делаем** Записываем в `work/notebook_s1/` семь артефактов:
`daily_total.csv`, `monthly_total.csv`, `monthly_by_layer.csv`,
`top_territories.csv`, `types.csv`, `regime_split.csv` (5 окон),
`aggregates.json` (пины + режимы + топ-15 + типы + слои). Формат — тот же, что
в T24 (`;`, utf-8-sig, `json.dump` с `indent=1`).

**Актуарный смысл** Агрегаты — входные артефакты для блоков S2–S4 и для
графики; их фиксация делает ноутбук воспроизводимым независимо от прогонов.

**Как смотреть результат** stdout — список записанных файлов с размерами;
`regime_split.csv` — таблица окон (4.14 → 23.165 весь период; 7.886 → 23.165
внутри 2026; 6.983 — 12 мес до).''',
        seen='''Файлы перезаписаны идемпотентно; `aggregates.json` бит-в-бит
совпадает с T24 (sha256 `2f5b119c…`, сверяет приёмочная проверка) — числа
пинов не дрогнули при переносе логики на pandas. Размеры файлов в stdout —
те же, что в T24.''',
        dalee='''plot1 — графика Plotly (D3-HTML v1 superseded).'''),
    dict(
        key="s1.plot1 v2",
        title="Fig1 (Plotly): дневной ряд + rolling 7д + линия режима",
        pre='''**Что делаем** `fig1` (Plotly): дневной ряд base — тонкая линия;
скользящее среднее 7 дней — толстая; вертикальная линия режима **2026-05-30**
с аннотацией «режим ×2.94 в 2026»; hover — дата и события. Календарь заполнен
нулями (1 376 дней), rolling — trailing window 7д.

**Актуарный смысл** Режим должен читаться глазами как уровень, а не как
выброс: ×2.94 — внутри 2026 (7.886 → 23.165 событий/день); это эмпирическое
наблюдение, дата слома — оценка changepoint (S3).

**Как смотреть результат** Интерактивно (hover по дням): ступень уровня после
2026-05-30; пики — массовые налёты.''',
        seen='''До режима — уровень единицы–десятки событий в день с всплесками;
с 30.05.2026 — plateau около 23/день против 7.9 ранее в 2026 (×2.94);
rolling7 сглаживает дневной шум и делает ступень видимой; максимум месяца —
август 2026 (864 события official_base).''',
        dalee='''plot2 — топ-15 территорий.'''),
    dict(
        key="s1.plot2 v1",
        title="Fig2 (Plotly): топ-15 территорий",
        pre='''**Что делаем** `fig2` (Plotly): топ-15 территорий base за весь
период — горизонтальные бары, значения подписаны над барами.

**Актуарный смысл** География риска: два приграничных региона доминируют в
базе — это определяет территориальное гранулирование будущего тарифа и
приоритет региональных переключателей.

**Как смотреть результат** Бары отсортированы по убыванию, числа на рисунке;
доля первых двух — 66% базы.''',
        seen='''Белгородская область 3 061 + Курская область 3 020 = 6 081 =
**66% базы** (в реестре v1 — 88%, v2 разбавил двухрегиональность); топ-8
территорий ≈ 95%. Далее: Воронеж 1 110, Тула 498, Брянск 347, Краснодар 229,
Ставрополь 217, Крым 216 — «хвост» территорий мал, но ненулевой.''',
        dalee='''plot3 — месяцы по слоям.'''),
    dict(
        key="s1.plot3 v1",
        title="Fig3 (Plotly): месяцы по слоям, independent — отдельная панель",
        pre='''**Что делаем** `fig3` (Plotly, `make_subplots`, 2 строки):
верхняя панель — `official_base` и `radar` на **основной оси**; нижняя —
`independent` на **отдельной панели со своей шкалой**. Легенда, подписи осей.

**Актуарный смысл** radar (25 593 событий, ряд ведётся с 2024-04) и
independent (всего 203 события, 1–17 в месяц) — подтверждающие слои, в базу не
складываются (кросс-чеки). На общей шкале 203 события против 25 593 radar
невидимы — заказчик это отметил, поэтому independent — своя панель со своей
шкалой.

**Как смотреть результат** Верхняя панель: форма radar повторяет official_base
(пик — август 2026: 3 513). Нижняя: редкие единичные события independent в
своём масштабе; разрывы линий — месяцы без строк слоя.''',
        seen='''Radar повторяет форму базы с опережением пиков; independent
**есть, но мал** — 203 событий, 1–17 в месяц, максимум ноябрь 2026 (17) — виден
только на отдельной панели со своей шкалой. Ноябрь 2026 ниже октября в обоих
основных слоях (official 478 против 765; radar 2 148 против 3 305; в independent
наоборот, 17 против 12 — но это единицы событий): спад или недоочистка конца
периода — открытый вопрос к S2/S3, не вывод.''',
        dalee='''plot4 — типы событий.'''),
    dict(
        key="s1.plot4 v1",
        title="Fig4 (Plotly): типы событий",
        pre='''**Что делаем** `fig4` (Plotly): барчарт типов base с подписями
значений; аннотация «два типа = 99.7% базы».

**Актуарный смысл** бпла и ракетная неразличимы по источникам и составляют
99.7% базы — это класс «дистанционный удар»; минирование/эвакуация/перекрытие
— единицы–десятки, в индекс включаются переключателями типов
(`work/index_inputs.md`).

**Как смотреть результат** Бары подписаны; аннотация — доля двух типов.''',
        seen='''бпла 5 644 (61.6%) + ракетная 3 485 (38.0%) = 9 129 = **99.7%
базы**; остальные — эвакуация 22, минирование 5, перекрытие 3. Примечание: в
черновике `S1_data.md` (и в постановке T25) подписи «минирование/эвакуация»
перепутаны местами; данные `base_week_v2.csv` и `aggregates.json` дают
**эвакуация 22 / минирование 5** — рисунок построен по данным.''',
        dalee='''S2 — индекс частоты (см. финальную ячейку).'''),
]


def pre_md(s):
    return "### %s. %s\n\n%s" % (s["key"], s["title"], s["pre"])


def post_md(s, results):
    out = results.get(s["key"], "(вывод захватывается сборщиком на первом "
                                 "проходе)")
    return ("**Результат прогона**\n\n```\n%s\n```\n\n**Что увидели** %s\n\n"
            "**Дальше** %s" % (out, s["seen"], s["dalee"]))


# ------------------------------------------------------------------- сборка

def build(results):
    nb = nbformat.v4.new_notebook()
    nb.metadata.update({
        "kernelspec": {
            "name": "python3",
            "display_name": "Python 3 (.venv стенда — plotly 7.2)",
            "language": "python"},
        "language_info": {"name": "python", "version": "3.10"},
    })
    nb.cells.append(nbformat.v4.new_markdown_cell(INTRO))
    for s in SECTIONS:
        nb.cells.append(nbformat.v4.new_markdown_cell(pre_md(s)))
        nb.cells.append(nbformat.v4.new_code_cell(CODE[s["key"]]))
        nb.cells.append(nbformat.v4.new_markdown_cell(post_md(s, results)))
    nb.cells.append(nbformat.v4.new_markdown_cell(FINAL))
    return nb


def execute(nb):
    client = NotebookClient(
        nb, timeout=600, kernel_name="python3",
        resources={"metadata": {"path": str(NB_PATH.parent)}})
    client.execute()
    return nb


def harvest(nb):
    out = {}
    for c in nb.cells:
        if c.cell_type != "code":
            continue
        m = re.match(r"# (s1\.\w+\d+ v\d+)", c.source)
        if not m:
            continue
        text = "".join(o.get("text", "") for o in c.outputs
                       if o.output_type == "stream")
        out[m.group(1)] = text.strip("\n")
    return out


def main():
    print("[1/4] проход 1: сборка с заглушками + исполнение (захват stdout)")
    nb = build({})
    execute(nb)
    results = harvest(nb)
    print("      захвачен stdout ячеек:", len(results),
          sorted(results.keys()))
    print("[2/4] проход 2: сборка с реальным выводом + исполнение")
    nb = build(results)
    execute(nb)
    nbformat.validate(nb)
    print("[3/4] валидация nbformat: ok")
    nbformat.write(nb, NB_PATH)
    codes = [c for c in nb.cells if c.cell_type == "code"]
    mds = [c for c in nb.cells if c.cell_type == "markdown"]
    plotly_out = sum(
        1 for c in codes if any(
            "application/vnd.plotly.v1+json" in (o.get("data") or {})
            for o in c.outputs))
    print("[4/4] записан:", NB_PATH, "(%d байт)" % NB_PATH.stat().st_size)
    print("      ячеек всего %d: code %d (все с execution_count=%s), "
          "markdown %d; plotly-выводов %d"
          % (len(nb.cells), len(codes),
             all(c.execution_count is not None for c in codes),
             len(mds), plotly_out))


if __name__ == "__main__":
    main()

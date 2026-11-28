#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T26 scratch: все числа для build_ipynb_v2.py — строго из замороженных данных.

Запуск: .venv/Scripts/python.exe -I scratch_numbers.py   (из любого cwd)
Пишет stdout-JSON; ничего не меняет на диске.
"""
import csv
import hashlib
import io
import json
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent          # tasks/T26_notebook_s1v2
PROJECT = HERE.parents[1]                        # projects/2026-11_ru-terrorism
STEND = PROJECT.parents[1]                       # D:\misc\bench9_zcode
sys.path.insert(0, str(STEND))

out = {}

# ---- aggregates (пины) + sha256 -------------------------------------------
agg_path = PROJECT / "work" / "notebook_s1" / "aggregates.json"
out["aggregates_sha256"] = hashlib.sha256(agg_path.read_bytes()).hexdigest()
agg = json.loads(io.open(agg_path, encoding="utf-8").read())
out["pins"] = agg["pins"]
out["regime"] = agg["regime"]
out["types"] = agg["types"]
out["layers"] = agg["layers"]

# ---- R5: три окна по daily из series2/base_day.csv ------------------------
rows = list(csv.DictReader(io.open(
    PROJECT / "work" / "series2" / "base_day.csv", encoding="utf-8-sig"),
    delimiter=";"))
daily = {}
for r in rows:
    daily[r["date"]] = daily.get(r["date"], 0) + int(r["events"])
d0 = min(daily)
d1 = max(daily)
out["daily_domain"] = [d0, d1]
out["daily_nonzero_days"] = len(daily)


def window_mean(a, b):  # [a, b] включительно, календарные дни
    days = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    ev = sum(v for k, v in daily.items() if a <= k <= b)
    return {"from": a, "to": b, "events": ev, "days": days,
            "mean": round(ev / days, 3)}


out["R5_windows"] = {
    "до 2024-08": window_mean(d0, "2024-07-31"),
    "2024-08..2026-05-29": window_mean("2024-08-01", "2026-05-29"),
    "с 2026-05-30": window_mean("2026-05-30", d1),
}

# ---- R7: Крым + Севастополь -----------------------------------------------
terr = {}
for r in rows:
    terr[r["territory"]] = terr.get(r["territory"], 0) + int(r["events"])
out["crimea"] = terr.get("Республика Крым")
out["sevastopol"] = terr.get("Севастополь")
out["crimea_plus_sev"] = (terr.get("Республика Крым") or 0) + \
    (terr.get("Севастополь") or 0)
out["n_territories"] = len(terr)
out["moscow_events"] = terr.get("Москва")
out["mo_events"] = terr.get("Московская область")

# ---- R6: Москва/МО через tdlib -------------------------------------------
from tdlib.events import load_messages  # noqa: E402

root = PROJECT / "data" / "tg"
CHANS = ["mchs_mo", "mos_sobyanin", "mchs_official",
         "radar_moscoww", "Radar_Moscow_99"]
msgs = load_messages(root, usernames=CHANS)
per = {}
for ch in CHANS:
    sub = [m for m in msgs if m["ch"] == ch]
    per[ch] = {"detected_msgs": len(sub),
               "danger": sum(1 for m in sub if m["k"] == "danger"),
               "lift": sum(1 for m in sub if m["k"] == "lift")}
out["R6_channels"] = per
# сырые строки выгрузки (без заголовка)
for ch in CHANS:
    p = root / ch / "messages.csv"
    n = 0
    if p.exists():
        with io.open(p, encoding="utf-8-sig") as f:
            n = sum(1 for _ in csv.DictReader(f, delimiter=";"))
    per[ch]["raw_rows"] = n
# примеры danger-текстов mchs_mo / mos_sobyanin (для REPORT)
out["R6_danger_examples"] = {
    ch: [m["text"][:160] for m in msgs
         if m["ch"] == ch and m["k"] == "danger"][:3]
    for ch in ("mchs_mo", "mos_sobyanin")}

# ---- fig0: chain_layers.csv ------------------------------------------------
chain = list(csv.DictReader(io.open(
    PROJECT / "work" / "coverage_v2" / "chain_layers.csv",
    encoding="utf-8-sig"), delimiter=";"))
out["chain_rows"] = len(chain)
out["chain_S1_all_messages"] = [r for r in chain
                                if r["stage"] == "S1" and r["layer"] == "all"][0]["messages"]
out["chain_S2_all_events"] = [r for r in chain
                              if r["stage"] == "S2" and r["layer"] == "all"][0]["events"]
out["chain_S5v2_official"] = [r for r in chain
                              if r["stage"] == "S5v2" and r["layer"] == "official_base"][0]["events"]
out["chain_S5v2_official_terr"] = [r for r in chain
                                   if r["stage"] == "S5v2" and r["layer"] == "official_base"][0]["territories"]

# ---- типы/слоя из series2 (сверка пинов) -----------------------------------
wk = list(csv.DictReader(io.open(
    PROJECT / "work" / "series2" / "base_week_v2.csv", encoding="utf-8-sig"),
    delimiter=";"))
types = {}
for r in wk:
    types[r["type"]] = types.get(r["type"], 0) + int(r["events"])
out["types_from_base_week"] = types
lay = {}
lr = list(csv.DictReader(io.open(
    PROJECT / "work" / "series2" / "layer_day.csv", encoding="utf-8-sig"),
    delimiter=";"))
for r in lr:
    lay[r["layer"]] = lay.get(r["layer"], 0) + int(r["events"])
out["layers_from_layer_day"] = lay

# ---- месяцы top (контекст plot1) -------------------------------------------
mon = {}
for k, v in daily.items():
    mon[k[:7]] = mon.get(k[:7], 0) + v
out["top_months"] = sorted(mon.items(), key=lambda kv: -kv[1])[:6]

with io.open(HERE / "scratch_numbers.json", "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, indent=1)
print("записано:", HERE / "scratch_numbers.json")

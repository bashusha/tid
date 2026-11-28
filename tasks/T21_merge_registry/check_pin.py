#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T21: ранняя проверка пин-инварианта T00 и фильтра usernames (до полного теста).

Запуск: python -I check_pin.py (из корня стенда).
"""
import csv
import io
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA_TG = PROJECT / "data" / "tg"
sys.path.insert(0, str(STEND))

import tdlib.channels as td_channels
import tdlib.events as td_events

ORIGINAL26 = ["RDFradar", "Radar_Moscow_99", "YakutiaOpershtab",
              "coronavirus_stavropol", "fedorishchev_official", "gubernator_46",
              "insurancenew", "mchs_mo", "mchs_official", "mchs_sevastopol",
              "mchs_sochi", "mchsdagestan", "mchskbr", "mchstomsk",
              "mos_sobyanin", "operativ_crimea", "operativno31", "opershtab23",
              "opershtab_murmansk", "radar_moscoww", "radar_russia_monitor",
              "radarrrussi", "radarrussiia", "ryazanoblast_official",
              "shtabkrsk", "tatar_opershtab"]

reg = td_channels.load()
print("channels.csv v2: %d каналов" % len(reg))
print("STATUS_VOCAB:", td_channels.STATUS_VOCAB)

# фильтр
msgs1 = td_events.load_messages(str(DATA_TG), usernames=["mchs_official"])
print("filter mchs_official: %d сообщений, каналы=%s" % (
    len(msgs1), sorted({m["ch"] for m in msgs1})))

# пин-инвариант
msgs26 = td_events.load_messages(str(DATA_TG), usernames=ORIGINAL26)
ev26 = td_events.cluster(msgs26)
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"],
           str(e["n"]), e["text"][:150]] for e in ev26]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
print("pin: rebuild26=%d строк, events.csv=%d строк, равны=%s" % (
    len(rows26), len(ref), rows26 == ref))
if rows26 != ref:
    for i, (a, b) in enumerate(zip(rows26, ref)):
        if a != b:
            print("первое расхождение в строке %d:" % i)
            print("  rebuild:", a)
            print("  events :", b)
            break

# полный rebuild (лёгкий вариант — только счёт)
msgs_full = td_events.load_messages(str(DATA_TG))
ev_full = td_events.cluster(msgs_full)
print("full rebuild: сообщений=%d, событий=%d, территорий=%d" % (
    len(msgs_full), len(ev_full), len({e["terr"] for e in ev_full})))

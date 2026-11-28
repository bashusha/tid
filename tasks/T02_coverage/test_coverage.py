#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T02 (покрытие).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T02_coverage/test_coverage.py   (из корня стенда)
Независимые пересчёты из events.csv / messages.csv / base_index.csv + сверки с
контрольными числами постановщика. Кода расчёта ответа работника в проверке нет.
"""
import csv
import hashlib
import io
import os
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
COV = PROJECT / "work" / "coverage"
TOOLS = PROJECT / "tools"

sys.path.insert(0, str(TOOLS))
sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "work/series/events.csv": "aa298ebe2a0cc40dbc2ec12f9389e245ec50915c4b7b24691c6af90cfd2dd147",
    "work/series/base_index.csv": "d65339791306694f82a2b8cdb176e37d7ca66a9ddae3146bc55d0a377001bd51",
    "work/series/base_week.csv": "de2f4af9c7d6e086ed283f4f8f58d215d53972f77241d95f2f1203fbce8c2217",
    "work/series/excluded_other.csv": "9ea5b5da7a944d4f0fe0597039b4b3e43965be33b79cd981072594ecf2e56a5a",
    "work/series/danger_week.csv": "e7d7945afda2b647cab02dbf585ee1fc0b9e3ad55b380a76a80e5356b66fde4b",
    "tools/tg_series.py": "d0923a5aa57ebcc7bcc86c7b1eb21aa4dacca766be5efd350a67f48adba84b88",
    "tools/tg_territory.py": "a4207936594d2e4fb9d509d1705c67b9fc80d41fa07f3842c8361da2dcf32556",
}

CHANNELS26 = ["RDFradar", "Radar_Moscow_99", "YakutiaOpershtab", "coronavirus_stavropol",
              "fedorishchev_official", "gubernator_46", "insurancenew", "mchs_mo",
              "mchs_official", "mchs_sevastopol", "mchs_sochi", "mchsdagestan", "mchskbr",
              "mchstomsk", "mos_sobyanin", "operativ_crimea", "operativno31", "opershtab23",
              "opershtab_murmansk", "radar_moscoww", "radar_russia_monitor", "radarrrussi",
              "radarrussiia", "ryazanoblast_official", "shtabkrsk", "tatar_opershtab"]
OFFICIAL = {"operativno31", "gubernator_46", "operativ_crimea", "opershtab23",
            "opershtab_murmansk", "tatar_opershtab", "YakutiaOpershtab",
            "coronavirus_stavropol", "shtabkrsk", "fedorishchev_official",
            "ryazanoblast_official", "mos_sobyanin", "mchs_official", "mchsdagestan",
            "mchskbr", "mchs_mo", "mchs_sevastopol", "mchstomsk", "mchs_sochi"}
CONTROL_BASE_FIRST = {"YakutiaOpershtab": 0, "mchs_official": 12, "coronavirus_stavropol": 177,
                      "operativno31": 2940, "gubernator_46": 2996}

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
    check(sha(PROJECT / rel) == want, "вход изменён: " + rel)

import tg_series as ts  # noqa: E402  (эталонная логика для сверки kind)

evrows = list(csv.DictReader(io.open(PROJECT / "work" / "series" / "events.csv",
                                     encoding="utf-8-sig"), delimiter=";"))
check(len(evrows) == 35709, "events.csv: строк %d, ожидалось 35709" % len(evrows))

base_rows = list(csv.DictReader(io.open(PROJECT / "work" / "series" / "base_index.csv",
                                        encoding="utf-8-sig"), delimiter=";"))

# --- channel_yield.csv: messages и events_first пересчитываем независимо ---
yield_rows = list(csv.DictReader(io.open(COV / "channel_yield.csv", encoding="utf-8-sig"),
                                 delimiter=";"))
check([r["channel"] for r in yield_rows] == CHANNELS26 or
      sorted(r["channel"] for r in yield_rows) == sorted(CHANNELS26),
      "channel_yield: не 26 каналов или состав не совпадает")
msgs_by_ch = {}
for ch in CHANNELS26:
    p = PROJECT / "data" / "tg" / ch / "messages.csv"
    with io.open(p, encoding="utf-8-sig") as f:
        msgs_by_ch[ch] = sum(1 for _ in csv.DictReader(f, delimiter=";"))
ev_first = Counter(r["channels"].split(",")[0] for r in evrows)
for r in yield_rows:
    ch = r["channel"]
    check(int(r["messages"]) == msgs_by_ch[ch], "channel_yield: messages %s = %s, ждали %d"
          % (ch, r["messages"], msgs_by_ch[ch]))
    check(int(r["events_first"]) == ev_first.get(ch, 0),
          "channel_yield: events_first %s = %s, ждали %d" % (ch, r["events_first"], ev_first.get(ch, 0)))
    want_cls = "official" if ch in OFFICIAL else ("radar" if "radar" in ch.lower() else "other")
    check(r["cls"] == want_cls, "channel_yield: cls %s = %s, ждали %s" % (ch, r["cls"], want_cls))
    if ch in CONTROL_BASE_FIRST:
        check(int(r["base_first"]) == CONTROL_BASE_FIRST[ch],
              "channel_yield: base_first %s = %s, ждали %d"
              % (ch, r["base_first"], CONTROL_BASE_FIRST[ch]))

# --- territory_chain.csv: S2 и S5 пересчитываем ---
chain_rows = list(csv.DictReader(io.open(COV / "territory_chain.csv", encoding="utf-8-sig"),
                                 delimiter=";"))
s2 = Counter(r["territory"] for r in evrows)
s5 = Counter()
for r in base_rows:
    s5[r["territory"]] += int(r["events"])
check(sum(int(r["s2_all"]) for r in chain_rows) == 35709,
      "territory_chain: сумма s2_all = %s, ждали 35709" % sum(int(r["s2_all"]) for r in chain_rows))
check(sum(int(r["s5_base"]) for r in chain_rows) == 6763,
      "territory_chain: сумма s5_base = %s, ждали 6763" % sum(int(r["s5_base"]) for r in chain_rows))
for r in chain_rows:
    t = r["territory"]
    check(int(r["s2_all"]) == s2.get(t, 0), "territory_chain: s2 %s = %s, ждали %d"
          % (t, r["s2_all"], s2.get(t, 0)))
    check(int(r["s5_base"]) == s5.get(t, 0), "territory_chain: s5 %s = %s, ждали %d"
          % (t, r["s5_base"], s5.get(t, 0)))

# --- federal_bucket.csv ---
buck_rows = list(csv.DictReader(io.open(COV / "federal_bucket.csv", encoding="utf-8-sig"),
                                delimiter=";"))
buckets = {"РФ (федеральный)": Counter(), "не определено": Counter(),
           "РФ (страховой контур)": Counter()}
for r in evrows:
    if r["territory"] not in buckets:
        continue
    ch0 = r["channels"].split(",")[0]
    cls = "official" if ch0 in OFFICIAL else ("radar" if "radar" in ch0.lower() else "other")
    buckets[r["territory"]][cls] += 1
for r in buck_rows:
    b = buckets.get(r["bucket"])
    check(b is not None, "federal_bucket: неожиданный bucket " + r["bucket"])
    if b is None:
        continue
    check(int(r["radar"]) == b.get("radar", 0), "federal_bucket: radar %s = %s, ждали %d"
          % (r["bucket"], r["radar"], b.get("radar", 0)))
    check(int(r["official"]) == b.get("official", 0), "federal_bucket: official %s = %s, ждали %d"
          % (r["bucket"], r["official"], b.get("official", 0)))
    check(int(r["total"]) == sum(b.values()), "federal_bucket: total %s = %s, ждали %d"
          % (r["bucket"], r["total"], sum(b.values())))

# --- yakutia_events.csv ---
yak_rows = list(csv.DictReader(io.open(COV / "yakutia_events.csv", encoding="utf-8-sig"),
                               delimiter=";"))
yak_ref = [r for r in evrows if r["channels"].split(",")[0] == "YakutiaOpershtab"]
check(len(yak_rows) == len(yak_ref) == 9, "yakutia_events: строк %d, ждали 9" % len(yak_rows))
check(all(r["type"] == "прочее" for r in yak_rows), "yakutia_events: не все типы прочее")

# --- lost_territories.csv ---
lost_rows = list(csv.DictReader(io.open(COV / "lost_territories.csv", encoding="utf-8-sig"),
                                delimiter=";"))
lost_ref = set(s2) - set(s5)
check(len(lost_rows) == len(lost_ref), "lost_territories: строк %d, ждали %d"
      % (len(lost_rows), len(lost_ref)))
check({r["territory"] for r in lost_rows} == lost_ref, "lost_territories: состав не совпал")

# --- mchs_missed.csv ---
miss_rows = list(csv.DictReader(io.open(COV / "mchs_missed.csv", encoding="utf-8-sig"),
                                delimiter=";"))
check(0 < len(miss_rows) <= 30, "mchs_missed: строк %d, ждали 1..30" % len(miss_rows))
for r in miss_rows:
    check(ts.kind(r["text"]) == "", "mchs_missed: текст детектируется как danger: " + r["msg_id"])
    check(r["matched_word"].strip() != "", "mchs_missed: пустой matched_word")

# --- отчёт ---
rep = PROJECT / "tasks" / "T02_coverage" / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 2000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

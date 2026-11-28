import csv
import io
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))

import tdlib.channels as tc
import tdlib.events as te
import tdlib.territories as tt

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
root = str(PROJECT / "data" / "tg")

with io.open(str(STEND / "tdlib" / "channels.csv"), encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f, delimiter=";"))
norm = {"astrapress": "РФ (федеральный)", "radar_plus_bpla": "РФ (федеральный)"}
add = {r["username"]: norm.get(r["username"], r["default_territory"])
       for r in rows[26:]}
tt.DEFAULT.update(add)

reg = tc.load()
msgs = te.load_messages(root)
events = te.cluster(msgs)


def st_of(ch):
    return reg[ch]["status"]


def any_status(e, statuses):
    return any(st_of(c) in statuses for c in e["ch"].split(","))


radar_concrete = [e for e in events if (not e["spec"]) and any_status(
    e, {"radar_private"})]
indep_concrete = [e for e in events if (not e["spec"]) and any_status(
    e, {"independent_media"})]
ins_any = [e for e in events if any_status(e, {"insurance"})]
print("radar_concrete", len(radar_concrete), "indep_concrete", len(indep_concrete))
print("insurance_any_events", len(ins_any))


def day_rows(evs):
    s = {(e["t"].date(), e["terr"]) for e in evs
         if e["terr"] != "РФ (федеральный)"}
    neop = sum(1 for d, t in s if t == "не определено")
    return len(s), neop


print("radar_day_rows", day_rows(radar_concrete))
print("indep_day_rows", day_rows(indep_concrete))

neop_channels = Counter()
for e in events:
    if e["terr"] == "не определено":
        for c in e["ch"].split(","):
            neop_channels[c] += 1
print("neopred_event_channels", neop_channels.most_common(10))

official = {"official_gov", "official_mchs"}
base_best = [e for e in events if (not e["spec"]) and e["ty"] != "прочее"
             and any_status(e, official)]
day = [e for e in base_best
       if e["terr"] not in ("РФ (федеральный)",)
       and "страховой" not in e["terr"]]
week_rows = Counter()
for e in day:
    iso = e["t"].isocalendar()
    week_rows[(e["terr"], "%d-W%02d" % (iso[0], iso[1]), e["ty"])] += 1
print("base_week_v2_rows", len(week_rows), "sum", sum(week_rows.values()))
print("base_week_v2_weeks", len({(w[0], w[1]) for w in week_rows}))
base_day_rows = Counter()
for e in day:
    base_day_rows[(e["t"].date().isoformat(), e["terr"])] += 1
print("base_day_rows", len(base_day_rows), "sum", sum(base_day_rows.values()))
print("layer_day_total_rows", len(base_day_rows) + day_rows(radar_concrete)[0]
      + day_rows(indep_concrete)[0])
radar_week = Counter()
for e in radar_concrete:
    if e["terr"] == "РФ (федеральный)":
        continue
    iso = e["t"].isocalendar()
    radar_week[(e["terr"], "%d-W%02d" % (iso[0], iso[1]))] += 1
print("radar_week_rows", len(radar_week))

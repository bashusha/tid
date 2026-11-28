import csv
import io
import sys
from collections import Counter
from datetime import date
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
add = {}
for r in rows[26:]:
    add[r["username"]] = norm.get(r["username"], r["default_territory"])
tt.DEFAULT.update(add)
print("DEFAULT_added", len(add))
print("SUBJ_MISS_after_norm", sorted(
    u for u, t in add.items() if t not in tt.SUBJ))

reg = tc.load()
msgs = te.load_messages(root)
events = te.cluster(msgs)


def st_of(ch):
    return reg[ch]["status"]


def best(evs, statuses):
    return [e for e in evs
            if (not e["spec"]) and e["ty"] != "прочее"
            and any(st_of(c) in statuses for c in e["ch"].split(","))]


official = {"official_gov", "official_mchs"}
base_best = best(events, official)
base_cls = te.base_events(events)

print("messages_v2", len(msgs))
print("events_v2", len(events), "territories_v2", len({e["terr"] for e in events}))
print("events_neopred", sum(1 for e in events if e["terr"] == "не определено"))
print("base_cls_v2", len(base_cls))
print("base_best_v2", len(base_best), "territories", len({e["terr"] for e in base_best}))
print("base_best_federal", sum(1 for e in base_best if e["terr"] == "РФ (федеральный)"))
print("base_best_strakh", sum(1 for e in base_best if "страховой" in e["terr"]))

day = [e for e in base_best if e["terr"] not in ("РФ (федеральный)",)
       and "страховой" not in e["terr"]]
print("base_day_events", len(day), "territories", len({e["terr"] for e in day}))
print("base_day_rows", len({(e["t"].date(), e["terr"]) for e in day}))
print("domain", min(e["t"] for e in day).date(), max(e["t"] for e in day).date())
print("neopred_in_day", sum(1 for e in day if e["terr"] == "не определено"))

for name in ("Саратовская область", "Курская область", "Белгородская область",
             "Воронежская область", "Тульская область", "Брянская область",
             "Орловская область", "Калужская область", "Ростовская область",
             "Нижегородская область", "Волгоградская область", "Тамбовская область",
             "Москва", "Московская область", "Республика Крым", "Севастополь"):
    print("terr", name, sum(1 for e in day if e["terr"] == name))

print("top", Counter(e["terr"] for e in day).most_common(15))

weeks = Counter(e["t"].isocalendar()[:2] for e in day)
print("iso_weeks", len(weeks), "W00", sum(1 for w in weeks if w[1] == 0))

radar_any = [e for e in events if any(st_of(c) == "radar_private"
                                      for c in e["ch"].split(","))]
indep_any = [e for e in events if any(st_of(c) == "independent_media"
                                      for c in e["ch"].split(","))]
print("radar_any_v2", len(radar_any), "independent_any_v2", len(indep_any))
radar_day = Counter(e["t"].date() for e in radar_any
                    if e["terr"] not in ("РФ (федеральный)",))
indep_day = Counter(e["t"].date() for e in indep_any
                    if e["terr"] not in ("РФ (федеральный)",))
print("radar_day_rows", len(radar_day), "indep_day_rows", len(indep_day))

months = Counter((e["t"].year, e["t"].month) for e in day)
print("months_top", months.most_common(6))

first26 = [r["username"] for r in rows[:26]]
msgs26 = te.load_messages(root, usernames=first26)
ev26 = te.cluster(msgs26)
b26 = te.base_events(ev26)
bb26 = best(ev26, official)
print("rebuild26_events", len(ev26), "base_cls26", len(b26), "base_best26", len(bb26))
print("rebuild26_territories", len({e["terr"] for e in ev26}))

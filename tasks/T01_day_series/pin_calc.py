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

print("messages", len(msgs))
print("events", len(events), "territories", len({e["terr"] for e in events}))
print("base_cls", len(base_cls), "territories", len({e["terr"] for e in base_cls}))
print("base_best", len(base_best), "territories", len({e["terr"] for e in base_best}))
print("best_minus_cls", len(base_best) - len(base_cls))
print("base_best_neopred", sum(1 for e in base_best if e["terr"] == "не определено"))
print("base_best_federal", sum(1 for e in base_best if "федеральный" in e["terr"]))
print("base_best_strakh", sum(1 for e in base_best if "страховой" in e["terr"]))
print("domain", min(e["t"] for e in base_best).date(), max(e["t"] for e in base_best).date())

for name in ("Саратовская область", "Курская область", "Белгородская область",
             "Воронежская область", "Тульская область", "Брянская область",
             "Орловская область", "Калужская область", "Ростовская область",
             "Нижегородская область", "Волгоградская область", "Тамбовская область",
             "Москва", "Московская область", "Республика Крым", "Севастополь"):
    print("terr", name, sum(1 for e in base_best if e["terr"] == name))

print("top", Counter(e["terr"] for e in base_best).most_common(12))

radar_best = [e for e in events if any(st_of(c) == "radar_private" for c in e["ch"].split(","))]
indep_best = [e for e in events if any(st_of(c) == "independent_media" for c in e["ch"].split(","))]
print("radar_any", len(radar_best), "independent_any", len(indep_best))

with io.open(str(STEND / "tdlib" / "channels.csv"), encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f, delimiter=";"))
first26 = [r["username"] for r in rows[:26]]
msgs26 = te.load_messages(root, usernames=first26)
ev26 = te.cluster(msgs26)
b26 = te.base_events(ev26)
bb26 = best(ev26, official)
print("rebuild26_events", len(ev26), "base_cls26", len(b26), "base_best26", len(bb26))

new = [u for u in reg if u not in tt.DEFAULT]
print("channels_without_DEFAULT", len(new))
for u in new:
    dt = reg[u]["default_territory"]
    print("new", u, reg[u]["status"], dt, "SUBJ_OK" if dt in tt.SUBJ else "SUBJ_MISS")

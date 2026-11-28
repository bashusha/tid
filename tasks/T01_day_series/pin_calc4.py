import csv
import io
import sys
from collections import Counter
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))

import tdlib.channels as tc
import tdlib.events as te

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"

with io.open(str(PROJECT / "work" / "series2" / "base_day.csv"),
             encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f, delimiter=";"))
calc = Counter()
for r in rows:
    calc[r["territory"]] += int(r["events"])
print("CSV total", sum(calc.values()), "terrs", len(calc), "rows", len(rows))
print("CSV top", calc.most_common(25))

NAMES = ("Республика Дагестан", "Республика Северная Осетия",
         "Краснодарский край", "Ростовская область", "Ставропольский край",
         "Орловская область", "Самарская область", "Саратовская область",
         "Республика Крым", "Севастополь")
for name in NAMES:
    print("CSV", name, calc.get(name, 0))

reg = tc.load()
msgs = te.load_messages(str(PROJECT / "data" / "tg"))
events = te.cluster(msgs)
official = {"official_gov", "official_mchs"}
day = [e for e in events
       if (not e["spec"]) and e["ty"] != "прочее"
       and any(reg[c]["status"] in official for c in e["ch"].split(","))
       and e["terr"] != "РФ (федеральный)"
       and "страховой" not in e["terr"]]
calc2 = Counter(e["terr"] for e in day)
print("CALC total", len(day), "terrs", len(calc2))
print("CALC top", calc2.most_common(25))
for name in NAMES:
    print("CALC", name, calc2.get(name, 0))

csv_map = {(r["date"], r["territory"]): int(r["events"]) for r in rows}
calc_map = {}
for e in day:
    k = (e["t"].date().isoformat(), e["terr"])
    calc_map[k] = calc_map.get(k, 0) + 1
print("CSV == CALC day map:", csv_map == calc_map, len(csv_map), len(calc_map))

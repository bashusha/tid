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
DATA_TG = PROJECT / "data" / "tg"

with io.open(str(PROJECT / "work" / "series2" / "layer_day.csv"),
             encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f, delimiter=";"))
file_layer = {}
for r in rows:
    k = (r["date"], r["territory"], r["layer"])
    file_layer[k] = file_layer.get(k, 0) + int(r["events"])
print("file rows", len(rows), "keys", len(file_layer))
print("file sums by layer",
      Counter({L: sum(int(r["events"]) for r in rows if r["layer"] == L)
               for L in ("official_base", "radar", "independent")}))
print("file federal rows",
      sum(1 for r in rows if "федеральный" in r["territory"]))
print("file neopred by layer",
      Counter({L: sum(1 for r in rows
                      if r["layer"] == L and r["territory"] == "не определено")
               for L in ("official_base", "radar", "independent")}))

reg = tc.load()
msgs = te.load_messages(str(DATA_TG))
events = te.cluster(msgs)


def st_of(ch):
    return reg[ch]["status"]


def any_status(e, statuses):
    return any(st_of(c) in statuses for c in e["ch"].split(","))


official = {"official_gov", "official_mchs"}
base_best = [e for e in events if (not e["spec"]) and e["ty"] != "прочее"
             and any_status(e, official)]
day = [e for e in base_best
       if e["terr"] != "РФ (федеральный)" and "страховой" not in e["terr"]]
calc_day = {}
for e in day:
    k = (e["t"].date().isoformat(), e["terr"])
    calc_day[k] = calc_day.get(k, 0) + 1

radar_concrete = [e for e in events if (not e["spec"])
                  and any_status(e, {"radar_private"})]
radar_noother = [e for e in radar_concrete if e["ty"] != "прочее"]
indep_concrete = [e for e in events if (not e["spec"])
                  and any_status(e, {"independent_media"})]

calc_layer = {}
for (dt, terr), n in calc_day.items():
    calc_layer[(dt, terr, "official_base")] = n
for e in radar_concrete:
    if e["terr"] == "РФ (федеральный)":
        continue
    k = (e["t"].date().isoformat(), e["terr"], "radar")
    calc_layer[k] = calc_layer.get(k, 0) + 1
for e in indep_concrete:
    if e["terr"] == "РФ (федеральный)":
        continue
    k = (e["t"].date().isoformat(), e["terr"], "independent")
    calc_layer[k] = calc_layer.get(k, 0) + 1

only_file = {k: v for k, v in file_layer.items() if k not in calc_layer}
only_calc = {k: v for k, v in calc_layer.items() if k not in file_layer}
diff_val = {k: (v, file_layer.get(k)) for k, v in calc_layer.items()
            if k in file_layer and file_layer[k] != v}
print("calc keys", len(calc_layer))
print("only_file", len(only_file), "only_calc", len(only_calc),
      "diff_val", len(diff_val))
print("only_file sample", list(only_file.items())[:8])
print("only_calc sample", list(only_calc.items())[:8])
print("diff_val sample", list(diff_val.items())[:8])
radar_file_sum = sum(int(r["events"]) for r in rows if r["layer"] == "radar")
indep_file_sum = sum(int(r["events"]) for r in rows
                     if r["layer"] == "independent")
print("radar events: file", radar_file_sum, "calc",
      sum(1 for e in radar_concrete if e["terr"] != "РФ (федеральный)"),
      "noother", sum(1 for e in radar_noother
                     if e["terr"] != "РФ (федеральный)"))
print("indep events: file", indep_file_sum, "calc",
      sum(1 for e in indep_concrete if e["terr"] != "РФ (федеральный)"))
print("radar other-ty events",
      sum(1 for e in radar_concrete if e["ty"] == "прочее"))

# s1.check1 v1
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, PIN, REGIME_DAY
from s1_load1 import base_day, base_week, layer_day
from s1_prep1 import (after, after26, before, before12, before26, daily,
                      days_after, days_after26, days_before, days_before12,
                      days_before26, monthly)

problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


check(sum(int(r["events"]) for r in base_day) == PIN["base_day_events"],
      "base_day сумма != 9 159")
check(len(base_day) == PIN["base_day_rows"], "base_day строк != 3 262")
check(len({r["territory"] for r in base_day}) == PIN["base_day_terr"],
      "территорий != 28")
check(min(r["date"] for r in base_day) == "2023-02-21", "домон min != 2023-02-21")
check(max(r["date"] for r in base_day) == "2026-11-27", "домон max != 2026-11-27")
check(all(r["territory"] != "не определено" for r in base_day),
      "«не определено» в base_day")
check(all("федеральный" not in r["territory"] and "страховой" not in r["territory"]
          for r in base_day), "федеральный/страховой в base_day")
weeks = {r["week"] for r in base_week}
check(len(weeks) == PIN["iso_weeks"], "ISO-недель != 157")
check(all(not w.endswith("W00") for w in weeks), "W00 в base_week_v2")
check(sum(int(r["events"]) for r in base_week) == PIN["base_day_events"],
      "base_week_v2 сумма != 9 159")
base_map = Counter()
for r in base_day:
    base_map[(r["date"], r["territory"])] += int(r["events"])
off_map = Counter()
for r in layer_day:
    if r["layer"] == "official_base":
        off_map[(r["date"], r["territory"])] += int(r["events"])
check(off_map == base_map, "слой official_base != base_day")
check(sum(int(r["events"]) for r in layer_day) == PIN["layer_day_events"],
      "layer_day сумма != 34 955")
check(len(layer_day) == PIN["layer_day_rows"], "layer_day строк != 11 914")
check({r["layer"] for r in layer_day} == set(LAYERS), "слои layer_day вне vocab")
radar_ev = sum(int(r["events"]) for r in layer_day if r["layer"] == "radar")
indep_ev = sum(int(r["events"]) for r in layer_day if r["layer"] == "independent")
check(radar_ev == PIN["radar_events"], "radar events != 25 593")
check(indep_ev == PIN["independent_events"], "independent events != 203")
check(len(monthly) > 40, "месяцев в monthly < 40")
check(before + after == PIN["base_day_events"], "режимный split не сходится")
check(before26 + after26 + sum(n for d, n in daily.items() if d < "2026-01-01")
      == PIN["base_day_events"], "split 2026 не сходится с домоном")
check((after / days_after) > 1.5 * (before / days_before),
      "режим к домону не подтверждён")
check(1.3 < (after26 / days_after26) / (before26 / days_before26) < 8,
      "режим внутри 2026 вне диапазона 1.3..8")
check((after / days_after) > 1.3 * (before12 / days_before12),
      "режим к 12 мес до не подтверждён")

if __name__ == "__main__":
    if problems:
        print("проверки s1.check1 НЕ ПРОЙДЕНЫ:")
        for m in problems:
            print(" -", m)
        raise SystemExit(1)
    print("проверки s1.check1: все пройдены (%d)" % n_checks[0])

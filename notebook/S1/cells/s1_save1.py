# s1.save1 v1
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, NB, PIN, REGIME_DAY, write_csv
from s1_prep1 import (after, after26, before, before12, before26, daily,
                      days_after, days_after26, days_before, days_before12,
                      days_before26, monthly, month_layer, terr_total, type_total)

if __name__ == "__main__":
    NB.mkdir(parents=True, exist_ok=True)
    write_csv(NB / "daily_total.csv", ["date", "events"],
              [[d, daily[d]] for d in sorted(daily)])
    write_csv(NB / "monthly_total.csv", ["month", "events"],
              [[m, monthly[m]] for m in sorted(monthly)])
    write_csv(NB / "monthly_by_layer.csv", ["month", "layer", "events"],
              sorted([[m, L, month_layer[(m, L)]] for (m, L) in month_layer]))
    write_csv(NB / "top_territories.csv", ["rank", "territory", "events"],
              [[i + 1, t, n] for i, (t, n) in enumerate(terr_total.most_common(15))])
    write_csv(NB / "types.csv", ["type", "events"],
              [[t, n] for t, n in type_total.most_common()])
    write_csv(NB / "regime_split.csv",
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
                  "top_territories": terr_total.most_common(15),
                  "types": dict(type_total.most_common()),
                  "layers": {L: sum(n for (m, L2), n in month_layer.items()
                                    if L2 == L) for L in LAYERS}}
    with open(NB / "aggregates.json", "w", encoding="utf-8") as f:
        json.dump(aggregates, f, ensure_ascii=False, indent=1)
    print("записано в", NB)
    for name in ("daily_total.csv", "monthly_total.csv", "monthly_by_layer.csv",
                 "top_territories.csv", "types.csv", "regime_split.csv",
                 "aggregates.json"):
        print(" ", name, (NB / name).stat().st_size, "байт")

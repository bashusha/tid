# s1.prep1 v1
import sys
from collections import Counter
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, REGIME_DAY
from s1_load1 import base_day, base_week, layer_day

daily = Counter()
for r in base_day:
    daily[r["date"]] += int(r["events"])

monthly = Counter()
for d, n in daily.items():
    monthly[d[:7]] += n

terr_total = Counter()
for r in base_day:
    terr_total[r["territory"]] += int(r["events"])

type_total = Counter()
for r in base_week:
    type_total[r["type"]] += int(r["events"])

month_layer = Counter()
for r in layer_day:
    month_layer[(r["date"][:7], r["layer"])] += int(r["events"])

d0 = date.fromisoformat(min(daily))
d1 = date.fromisoformat(max(daily))
before = sum(n for d, n in daily.items() if d < REGIME_DAY.isoformat())
after = sum(n for d, n in daily.items() if d >= REGIME_DAY.isoformat())
days_before = (REGIME_DAY - d0).days
days_after = (d1 - REGIME_DAY).days + 1
y26 = date(2026, 1, 1)
before26 = sum(n for d, n in daily.items()
               if y26.isoformat() <= d < REGIME_DAY.isoformat())
after26 = sum(n for d, n in daily.items()
              if d >= REGIME_DAY.isoformat() and d < "2027-01-01")
days_before26 = (REGIME_DAY - y26).days
days_after26 = (d1 - REGIME_DAY).days + 1
m12 = date(2025, 6, 1)
before12 = sum(n for d, n in daily.items()
               if m12.isoformat() <= d < REGIME_DAY.isoformat())
days_before12 = (REGIME_DAY - m12).days

if __name__ == "__main__":
    print("месяцев в ряду:", len(monthly), "домон:", min(monthly), "...",
          max(monthly))
    print("[весь период] до режима:", before, "событий /", days_before,
          "дней ->", round(before / days_before, 2), "событий/день")
    print("[весь период] с режима:", after, "событий /", days_after,
          "дней ->", round(after / days_after, 2), "событий/день")
    print("[2026] до режима (01-01..05-29):", before26, "/", days_before26,
          "дней ->", round(before26 / days_before26, 2), "событий/день")
    print("[2026] с режима (05-30..11-27):", after26, "/", days_after26,
          "дней ->", round(after26 / days_after26, 2), "событий/день")
    print("[2026] отношение средних:",
          round((after26 / days_after26) / (before26 / days_before26), 2))
    print("[12 мес до] 2025-06-01..2026-05-29:", before12, "/", days_before12,
          "дней ->", round(before12 / days_before12, 2), "событий/день")
    print("[12 мес] отношение к режиму:",
          round((after / days_after) / (before12 / days_before12), 2))
    print("типы:", dict(type_total.most_common()))
    print("топ территорий:", terr_total.most_common(8))
    for m in sorted({k[0] for k in month_layer})[-6:]:
        print("  месяц", m, {L: month_layer.get((m, L), 0) for L in LAYERS})

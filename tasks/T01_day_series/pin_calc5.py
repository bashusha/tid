import csv
import io
from collections import Counter
from pathlib import Path

PROJECT = Path(__file__).resolve().parents[2]
calc = Counter()
rows = 0
with io.open(str(PROJECT / "work" / "series2" / "base_day.csv"),
             encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        calc[r["territory"]] += int(r["events"])
        rows += 1
out = ["rows %d territories %d total %d" % (rows, len(calc), sum(calc.values()))]
for terr, n in calc.most_common():
    out.append("%s;%d" % (terr, n))
with io.open(str(PROJECT / "tasks" / "T01_day_series" / "pin_calc5_out.txt"),
             "w", encoding="utf-8-sig") as f:
    f.write("\n".join(out) + "\n")
print("written", len(out))

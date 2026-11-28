# s1.load1 v1
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import SERIES2, read_csv

base_day = read_csv(SERIES2 / "base_day.csv")
base_week = read_csv(SERIES2 / "base_week_v2.csv")
layer_day = read_csv(SERIES2 / "layer_day.csv")

if __name__ == "__main__":
    print("base_day: строк %d, событий %d, территорий %d"
          % (len(base_day), sum(int(r["events"]) for r in base_day),
             len({r["territory"] for r in base_day})))
    print("base_week_v2: строк %d, событий %d, ISO-недель %d"
          % (len(base_week), sum(int(r["events"]) for r in base_week),
             len({r["week"] for r in base_week})))
    print("layer_day: строк %d, событий %d, слоёв %d"
          % (len(layer_day), sum(int(r["events"]) for r in layer_day),
             len({r["layer"] for r in layer_day})))
    print("слои:", sorted({r["layer"] for r in layer_day}))
    print("домон base_day:", min(r["date"] for r in base_day),
          "...", max(r["date"] for r in base_day))
    print("артефакты на диске:", SERIES2)

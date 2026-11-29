# dmo.struct v1
# Сравнение структур (line / hinge / two_lines) по всем частным рядам.
import csv
import io
import numpy as np
import pandas as pd
from wxlib import breaks as B


def rd(p):
    with io.open(p, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


series = {}
rows = rd(PROJECT / "work/index2/sync_weekly.csv")
series["индекс"] = (np.array([float(r["events"]) for r in rows]), [r["week"] for r in rows], 6)
rows = rd(PROJECT / "work/compare/msg_weekly.csv")
series["сообщения"] = (np.array([float(r["messages"]) for r in rows]), [r["week"] for r in rows], 6)
rows = rd(PROJECT / "work/compare/events_weekly.csv")
series["события"] = (np.array([float(r["events"]) for r in rows]), [r["week"] for r in rows], 6)
rows = rd(PROJECT / "tasks/T37_airports_real/airports_episode_rate_real.csv")
series["аэропорты"] = (np.array([float(r["starts"]) for r in rows]), [r["week"] for r in rows], 6)
rows = rd(PROJECT / "work/sources/ukr_objects_weekly.csv")
series["объекты"] = (np.array([float(r["messages"]) for r in rows]), [r["week"] for r in rows], 6)
rows = rd(PROJECT / "work/sources/energy_monthly.csv")
series["энергетика"] = (np.array([float(r["events"]) for r in rows]), [r["month"] for r in rows], 3)

out = []
for name, (y, labels, margin) in series.items():
    c = B.fit(np.arange(len(y), dtype=float), y, margin=margin)
    by = {}
    for x in c:
        by.setdefault(x["kind"], []).append(x)
    best = max(c, key=lambda x: x["logml"])
    tau = None if best["tau"] is None else labels[int(round(best["tau"]))]
    lm = {k: round(max(v, key=lambda x: x["logml"])["logml"], 1) for k, v in by.items()}
    out.append({"ряд": name, "лучшая": best["kind"], "tau": tau or "—",
                "logml_line": lm.get("line"), "logml_hinge": lm.get("hinge"),
                "logml_two": lm.get("two_lines")})
struct = pd.DataFrame(out)
print(struct.to_string(index=False))
struct.head()

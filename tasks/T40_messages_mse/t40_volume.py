# -*- coding: utf-8 -*-
"""T40 corpus composition: dated messages per year x channel status (read-only scan)."""
import csv, io, json, os
from collections import Counter

STEND = r"D:\misc\bench9_zcode"
PROJ = os.path.join(STEND, "projects", "2026-11_ru-terrorism")
TG = os.path.join(PROJ, "data", "tg")
OUT = os.path.dirname(os.path.abspath(__file__))

reg = {}
with open(os.path.join(STEND, "tdlib", "channels.csv"), encoding="utf-8-sig", newline="") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        reg[r["username"]] = r["status"]

tot = Counter()
for ch in sorted(os.listdir(TG)):
    p = os.path.join(TG, ch, "messages.csv")
    if not os.path.exists(p):
        continue
    st = reg.get(ch, "")
    with io.open(p, encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            dt = (r.get("datetime") or "").strip()
            if len(dt) >= 10 and (r.get("text") or "").strip():
                tot[(st, dt[:4])] += 1

years = ("2023", "2024", "2025", "2026")
out = {}
for st in sorted({k[0] for k in tot}):
    out[st] = {y: tot[(st, y)] for y in years}
with io.open(os.path.join(OUT, "corpus_volume.csv"), "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["status"] + list(years) + ["total"])
    for st, d in out.items():
        w.writerow([st] + [d[y] for y in years] + [sum(d.values())])
tot_y = {y: sum(d[y] for d in out.values()) for y in years}
with io.open(os.path.join(OUT, "corpus_volume.csv"), "a", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["ALL"] + [tot_y[y] for y in years] + [sum(tot_y.values())])
print(json.dumps({"by_status": out, "totals": tot_y}, ensure_ascii=False, indent=1))

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T37 probe2: parse classes, dedup variants, history control, coverage. ASCII out."""
import csv
import io
import sys
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
RAW = STEND / "projects" / "2026-11_ru-airspace" / "survey" / "raw_2026-11-14"


def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def pdt(s):
    s = (s or "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


rows = read_csv(RAW / "favt_telegram_restrictions.csv")

# 1) parse class x start-validity x ongoing
tab = defaultdict(Counter)
for r in rows:
    ok = pdt(r["start_msk"]) is not None
    tab[r["parse"]]["total"] += 1
    tab[r["parse"]]["start_ok" if ok else "start_bad"] += 1
    tab[r["parse"]]["ongoing" if r["ongoing"].strip() == "1" else "closed"] += 1
    if not ok:
        tab[r["parse"]]["end_ok" if pdt(r["end_msk"]) else "end_bad"] += 1
for k in sorted(tab):
    print("parse=%r total=%d start_ok=%d start_bad=%d ongoing=%d closed=%d end_ok=%d end_bad=%d"
          % (k.encode("utf-8"), tab[k]["total"], tab[k]["start_ok"], tab[k]["start_bad"],
             tab[k]["ongoing"], tab[k]["closed"], tab[k]["end_ok"], tab[k]["end_bad"]))

# 2) raw start_msk samples of bad rows
bad = [r for r in rows if pdt(r["start_msk"]) is None]
print("bad-start raw values sample:", Counter(r["start_msk"] for r in bad).most_common(6))

# 3) dedup variants on valid-start rows
valid = [r for r in rows if pdt(r["start_msk"])]
k4 = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"]) for r in valid)
k3 = Counter((r["airport"], r["iata"], r["start_msk"]) for r in valid)
print("valid-start rows:", len(valid), "keys4:", len(k4), "keys3:", len(k3),
      "dup_extra4:", sum(v - 1 for v in k4.values() if v > 1),
      "dup_extra3:", sum(v - 1 for v in k3.values() if v > 1))
same_start_diff_min = sum(v - 1 for v in k3.values() if v > 1) - sum(
    v - 1 for v in k4.values() if v > 1)
print("rows collapsing only when minutes dropped from key:", same_start_diff_min)

# 4) 'mode change' rows: check temporal clustering with intro rows per airport
chg = [r for r in valid if r["parse"].encode("utf-8") ==
       b'\xd1\x81\xd0\xbc\xd0\xb5\xd0\xbd\xd0\xb0 \xd1\x80\xd0\xb5\xd0\xb6\xd0\xb8\xd0\xbc\xd0\xb0']
print("mode-change rows with valid start:", len(chg))
byap = defaultdict(list)
for r in valid:
    byap[(r["airport"], r["iata"])].append(pdt(r["start_msk"]))
close_pairs = 0
for k in chg[:200]:
    ap = (k["airport"], k["iata"])
    t0 = pdt(k["start_msk"])
    others = [t for t in byap[ap] if t != t0 and abs((t - t0).total_seconds()) < 3 * 3600]
    if others:
        close_pairs += 1
print("mode-change rows with another start +-3h same airport (first 200):", close_pairs)

# 5) weekly starts (valid, dedup key4) — contiguous grid
starts = {}
for r in valid:
    k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
    if k not in starts:
        starts[k] = pdt(r["start_msk"])
wk = Counter(iso_week(t.date()) for t in starts.values())
d0 = date(2023, 12, 18)  # Monday of 2023W51
d1 = date.fromisocalendar(2026, 46, 1)
grid, d = [], d0
while d <= d1:
    grid.append(iso_week(d))
    d += timedelta(days=7)
print("contiguous grid:", grid[0], "..", grid[-1], "n=", len(grid),
      "nonzero weeks:", len(wk))
print("weekly starts (contiguous):")
print(";".join(grid))
print(";".join(str(wk.get(w, 0)) for w in grid))
# per-parse starts after dedup
pp = Counter()
seen = set()
for r in valid:
    k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
    if k in seen:
        continue
    seen.add(k)
    pp[r["parse"]] += 1
print("deduped starts by parse:", {k.encode("utf-8"): v for k, v in pp.items()})
print("deduped total:", len(seen))

# 6) history union + coverage vs telegram
hfiles = ["airports_history.csv", "airports_history_p7.csv", "airports_history_p90.csv"]
hrows = []
for fn in hfiles:
    hrows.extend(read_csv(RAW / fn))
print("history union rows:", len(hrows))
hk = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"]) for r in hrows)
print("history distinct keys:", len(hk), "dup extras:", sum(v - 1 for v in hk.values() if v > 1))
hstarts = {}
for r in hrows:
    k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
    if k not in hstarts:
        hstarts[k] = pdt(r["start_msk"])
hwk = Counter(iso_week(t.date()) for t in hstarts.values())
print("history weeks:", min(hwk), "..", max(hwk), "n_weeks:", len(hwk),
      "total:", sum(hwk.values()))
# coverage: telegram starts in p90 window matched by (iata, start_msk)
tset = set((r["iata"], r["start_msk"]) for r in valid)
hset = set((r["iata"], r["start_msk"]) for r in hrows)
win = [t for t in starts.values() if date(2026, 8, 31) <= t.date() <= date(2026, 11, 14)]
win_keys = set()
for k, t in starts.items():
    if date(2026, 8, 31) <= t.date() <= date(2026, 11, 14):
        win_keys.add(k)
matched = sum(1 for k in win_keys if (k[1], k[2]) in hset)
print("telegram deduped starts in p90 window:", len(win_keys), "matched in history:", matched,
      "coverage: %.3f" % (matched / max(1, len(win_keys))))
# by week coverage
for w in sorted(grid[-12:]):
    tw = sum(1 for k, t in starts.items() if iso_week(t.date()) == w)
    mw = sum(1 for k, t in starts.items()
             if iso_week(t.date()) == w and (k[1], k[2]) in hset)
    hw = hwk.get(w, 0)
    print("week %s telegram=%d matched=%d history_total=%d" % (w, tw, mw, hw))

# 7) telegram 'active on 2026-11-14 12:54' count (for caica cross-check)
snap = datetime(2026, 11, 14, 12, 54)
active = 0
for k, t in starts.items():
    pass
# need end times: rebuild from rows
endmap = {}
for r in rows:
    e = pdt(r["end_msk"])
    endmap[(r["airport"], r["iata"], r["start_msk"], r["minutes"])] = e
act = 0
for k, t in starts.items():
    e = endmap.get(k)
    if e is None or e > snap:
        if t <= snap:
            act += 1
print("telegram restrictions active at 2026-11-14 12:54 (ongoing or end>snap):", act)

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T37 probe: read-only inspection of favt inputs. ASCII output only (cp1251 console).

Run: .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T37_airports_real/probe_inputs.py
"""
import csv
import io
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
RAW = STEND / "projects" / "2026-11_ru-airspace" / "survey" / "raw_2026-11-14"


def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def main():
    rows = read_csv(RAW / "favt_telegram_restrictions.csv")
    print("favt rows:", len(rows))
    print("fields:", list(rows[0].keys()))
    kinds = Counter(r["kind"] for r in rows)
    print("kinds:", dict(kinds))
    ongoing = [r for r in rows if r["ongoing"].strip() == "1"]
    print("ongoing==1:", len(ongoing))
    empty_end = [r for r in rows if not r["end_msk"].strip()]
    print("empty end_msk:", len(empty_end))
    inc = [r for r in rows if r["ongoing"].strip() == "1" and r["end_msk"].strip()]
    print("ongoing=1 but end_msk non-empty:", len(inc))
    inc2 = [r for r in rows if r["ongoing"].strip() == "0" and not r["end_msk"].strip()]
    print("ongoing=0 but end_msk empty:", len(inc2))
    # minutes on ongoing rows
    mins_ong = Counter(r["minutes"] for r in ongoing)
    print("ongoing minutes top:", mins_ong.most_common(5))
    # parse values
    parses = Counter(r["parse"] for r in rows)
    print("parse values (count):", len(parses))
    for k, v in parses.most_common(10):
        print("  parse[%d] = %r" % (v, k.encode("utf-8")[:60]))
    # date range
    starts = []
    bad_start = 0
    for r in rows:
        s = r["start_msk"].strip()
        try:
            starts.append(datetime.strptime(s, "%Y-%m-%d %H:%M"))
        except ValueError:
            bad_start += 1
    print("bad start_msk:", bad_start)
    starts.sort()
    print("start range:", starts[0], "->", starts[-1])
    # end < start ?
    bad_order = 0
    for r in rows:
        s, e = r["start_msk"].strip(), r["end_msk"].strip()
        if s and e:
            try:
                if datetime.strptime(e, "%Y-%m-%d %H:%M") < datetime.strptime(s, "%Y-%m-%d %H:%M"):
                    bad_order += 1
            except ValueError:
                pass
    print("end<start rows:", bad_order)
    # minutes anomalies
    bad_min = 0
    for r in rows:
        try:
            if int(r["minutes"]) < 0:
                bad_min += 1
        except ValueError:
            bad_min += 1
    print("bad minutes:", bad_min)
    # dedup key
    key = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"]) for r in rows)
    dups = {k: v for k, v in key.items() if v > 1}
    print("distinct dedup keys:", len(key), "keys with dup:", len(dups),
          "extra rows dropped:", sum(v - 1 for v in dups.values()))
    ex = [k for k, v in sorted(dups.items(), key=lambda kv: -kv[1])[:5]]
    for k in ex:
        print("  dup example:", k[0], k[1], k[2], k[3], "x", dups[k])
    # full-row duplicates
    full = Counter(tuple(r[h] for h in rows[0].keys()) for r in rows)
    full_dups = sum(v - 1 for v in full.values() if v > 1)
    print("full-row duplicate extras:", full_dups)
    # message_id duplicates
    mids = Counter(r["message_id"] for r in rows)
    print("distinct message_id:", len(mids), "max rows per msg:", max(mids.values()))
    # weeks
    wk = Counter(iso_week(s.date()) for s in starts)
    weeks = sorted(wk)
    print("distinct weeks with starts:", len(weeks), "first:", weeks[0], "last:", weeks[-1])
    # contiguous grid check
    from datetime import date, timedelta
    d0 = date.fromisocalendar(int(weeks[0][:4]), int(weeks[0][5:]), 1)
    d1 = date.fromisocalendar(int(weeks[-1][:4]), int(weeks[-1][5:]), 1)
    expect = []
    d = d0
    while d <= d1:
        expect.append(iso_week(d))
        d += timedelta(days=7)
    missing = [w for w in expect if w not in wk]
    print("grid weeks (contiguous):", len(expect), "zero-weeks:", len(missing), missing[:10])
    print("total starts (all rows):", len(starts))
    # per-year starts
    yr = Counter(s.year for s in starts)
    print("starts by year:", dict(sorted(yr.items())))
    # ongoing by month (capture-artifact check)
    om = Counter(iso_week(s.date())[:4] + "-W" + iso_week(s.date())[5:] for s in
                 [datetime.strptime(r["start_msk"], "%Y-%m-%d %H:%M") for r in ongoing])
    om2 = Counter(s.strftime("%Y-%m") for s in
                  [datetime.strptime(r["start_msk"], "%Y-%m-%d %H:%M") for r in ongoing])
    print("ongoing by month:", dict(sorted(om2.items())))
    # airports count
    ap = Counter(r["iata"] for r in rows)
    print("distinct iata:", len(ap), "top:", ap.most_common(5))
    # history files
    for name in ("airports_history.csv", "airports_history_p7.csv", "airports_history_p90.csv"):
        h = read_csv(RAW / name)
        hs = [datetime.strptime(r["start_msk"], "%Y-%m-%d %H:%M") for r in h if r["start_msk"].strip()]
        hs.sort()
        hk = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"]) for r in h)
        hdups = sum(v - 1 for v in hk.values() if v > 1)
        print("%s: rows=%d range=%s..%s dup_extra=%d ongoing=%d kinds=%s"
              % (name, len(h), hs[0].date(), hs[-1].date(), hdups,
                 sum(1 for r in h if r["ongoing"].strip() == "1"),
                 dict(Counter(r["kind"] for r in h))))


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()

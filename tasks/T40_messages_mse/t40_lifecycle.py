# -*- coding: utf-8 -*-
"""T40 channel lifecycle + break capture.

Reads scan.json (per-channel first/last), clusters_base2.csv, weekly_base2.csv,
base2_week.csv (cross-check only). Writes channel_lifecycle.csv, break_capture.json.
"""
import csv, io, json, os
from collections import Counter, defaultdict
from datetime import datetime, timedelta

PROJ = os.path.join(r"D:\misc\bench9_zcode", "projects", "2026-11_ru-terrorism")
OUT = os.path.dirname(os.path.abspath(__file__))

BREAKS = [
    ("2024-08", datetime(2024, 8, 12)),   # Monday of ISO 2024-W33
    ("2026-W23", datetime(2026, 6, 1)),   # Monday of ISO 2026-W23
]
HALF = 8  # weeks each side


def wk(dt):
    y, w, _ = dt.isocalendar()
    return "%04d-W%02d" % (y, w)


def week_monday(dt):
    return dt - timedelta(days=dt.weekday())


def main():
    scan = json.load(io.open(os.path.join(OUT, "scan.json"), encoding="utf-8"))
    chans = scan["channels"]
    reg = {}
    with open(os.path.join(r"D:\misc\bench9_zcode", "tdlib", "channels.csv"), encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            reg[r["username"]] = r

    first = {}
    last = {}
    for ch, d in chans.items():
        first[ch] = datetime.strptime(d["min"][:19], "%Y-%m-%d %H:%M:%S") if d["min"] else None
        last[ch] = datetime.strptime(d["max"][:19], "%Y-%m-%d %H:%M:%S") if d["max"] else None
    data_end = max(x for x in last.values() if x)

    rows = []
    for ch in sorted(chans):
        d = chans[ch]
        f, l = first[ch], last[ch]
        rows.append({
            "channel": ch,
            "status": reg.get(ch, {}).get("status", ""),
            "default_territory": reg.get(ch, {}).get("default_territory", ""),
            "first_dt": f.strftime("%Y-%m-%d %H:%M:%S") if f else "",
            "last_dt": l.strftime("%Y-%m-%d %H:%M:%S") if l else "",
            "n_messages": d["n"], "n_undated": d["undated"],
            "span_days": (l - f).days if f and l else "",
            "first_week": wk(f) if f else "", "last_week": wk(l) if l else "",
            "dead": int(bool(l and (data_end - l).days > 21)),
        })
    with io.open(os.path.join(OUT, "channel_lifecycle.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), delimiter=";")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    # clusters
    clusters = []
    with io.open(os.path.join(OUT, "clusters_base2.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            r["chset"] = set(r["channels"].split(","))
            r["t"] = datetime.strptime(r["t"], "%Y-%m-%d %H:%M:%S")
            r["week"] = wk(r["t"])
            clusters.append(r)

    weekly = Counter()
    for c in clusters:
        weekly[c["week"]] += 1

    out = {"data_end": data_end.strftime("%Y-%m-%d"), "breaks": {}}
    for label, bmon in BREAKS:
        w0 = bmon - timedelta(weeks=HALF)
        w1 = bmon + timedelta(weeks=HALF)
        pre_weeks = [wk(bmon - timedelta(weeks=k)) for k in range(HALF, 0, -1)]
        post_weeks = [wk(bmon + timedelta(weeks=k)) for k in range(1, HALF + 1)]
        born = [ch for ch in chans if first[ch] and w0 <= first[ch] <= w1]
        died = [ch for ch in chans if last[ch] and w0 <= last[ch] <= w1
                and (data_end - last[ch]).days > 21]
        old = [ch for ch in chans if first[ch] and first[ch] < w0]
        active_pre = [ch for ch in chans if first[ch] and first[ch] <= bmon
                      and last[ch] and last[ch] > bmon - timedelta(weeks=HALF)]
        active_post = [ch for ch in chans if first[ch] and first[ch] <= bmon + timedelta(weeks=HALF)
                       and last[ch] and last[ch] > bmon]

        pre_n = [weekly.get(w, 0) for w in pre_weeks]
        post_n = [weekly.get(w, 0) for w in post_weeks]
        pre_m = sum(pre_n) / len(pre_n)
        post_m = sum(post_n) / len(post_n)
        # clusters not involving channels born in the window
        post_old = [c for c in clusters if c["week"] in post_weeks and c["chset"] & set(old)
                    and not (c["chset"] & set(born))]
        pre_old = [c for c in clusters if c["week"] in pre_weeks and c["chset"] & set(old)
                   and not (c["chset"] & set(born))]
        post_new = [c for c in clusters if c["week"] in post_weeks and c["chset"] & set(born)]
        pre_old_m = len(pre_old) / len(pre_weeks)
        post_old_m = len(post_old) / len(post_weeks)
        out["breaks"][label] = {
            "break_monday": bmon.strftime("%Y-%m-%d"),
            "week": wk(bmon),
            "window": [w0.strftime("%Y-%m-%d"), w1.strftime("%Y-%m-%d")],
            "born": sorted(born), "born_n": len(born),
            "died": sorted(died), "died_n": len(died),
            "active_channels_pre": len(active_pre), "active_channels_post": len(active_post),
            "weekly_base2_pre_mean": pre_m, "weekly_base2_post_mean": post_m,
            "ratio_total": post_m / pre_m if pre_m else None,
            "weekly_base2_oldonly_pre_mean": pre_old_m, "weekly_base2_oldonly_post_mean": post_old_m,
            "ratio_oldonly": post_old_m / pre_old_m if pre_old_m else None,
            "clusters_post_involving_new": len(post_new),
            "share_post_involving_new": len(post_new) / sum(post_n) if sum(post_n) else None,
            "pre_weeks": pre_n, "post_weeks": post_n,
        }
    # cross-check vs pinned base2_week.csv (format YYYYWnnn)
    pin = {}
    p = os.path.join(PROJ, "work", "index2", "base2_week.csv")
    if os.path.exists(p):
        with io.open(p, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                w = r["week"]
                if "W" in w:
                    y, ww = w.split("W")
                    pin["%s-W%02d" % (y, int(ww))] = pin.get("%s-W%02d" % (y, int(ww)), 0) + int(r["events"])
    common = sorted(set(pin) & set(weekly))
    out["crosscheck_base2_week"] = {
        "pin_total": sum(pin.values()), "computed_total": sum(weekly.values()),
        "pin_weeks": len(pin), "computed_weeks": len(weekly), "common_weeks": len(common),
        "only_pin": sorted(set(pin) - set(weekly))[:10],
        "only_computed": sorted(set(weekly) - set(pin))[:10],
        "sum_common_pin": sum(pin[w] for w in common),
        "sum_common_computed": sum(weekly[w] for w in common),
    }
    with io.open(os.path.join(OUT, "break_capture.json"), "w", encoding="utf-8") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

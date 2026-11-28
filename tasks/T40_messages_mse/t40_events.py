# -*- coding: utf-8 -*-
"""T40 events: detector pass over data/tg (read-only), cluster logic of tdlib.events2,
per-channel weekly tables for lifecycle and capture-recapture.

Outputs (task dir):
  channel_week_events.csv  channel;territory;week;n_msgs   (all detected msgs, terr defined)
  channel_week_base2.csv   channel;week;n_base2            (cluster-level, official base2-like)
  weekly_base2.csv         week;n_base2                    (clusters, for break comparison)
  events_meta.json
"""
import csv, io, json, os, sys
from collections import Counter, defaultdict
from datetime import datetime, timedelta

STEND = r"D:\misc\bench9_zcode"
PROJ = os.path.join(STEND, "projects", "2026-11_ru-terrorism")
TG = os.path.join(PROJ, "data", "tg")
OUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, STEND)
from tdlib.detector import CLUSTER_MIN, kind, speculative, ttype, when
from tdlib.events2 import KIND_ITAL, kind2
from tdlib.territories import territory

FEDERAL = "РФ (федеральный)"
OFFICIAL = ("official_gov", "official_mchs")


def load_reg():
    reg = {}
    with open(os.path.join(STEND, "tdlib", "channels.csv"), encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            reg[r["username"]] = r
    return reg


def wk(dt):
    y, w, _ = dt.isocalendar()
    return "%04d-W%02d" % (y, w)


def main():
    reg = load_reg()
    msgs = []           # danger + итоg detected, terr defined
    n_total = 0
    n_empty = 0
    seen_d = set()
    seen_i = set()
    for ch in sorted(os.listdir(TG)):
        p = os.path.join(TG, ch, "messages.csv")
        if not os.path.exists(p):
            continue
        st = reg.get(ch, {}).get("status", "")
        with io.open(p, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                n_total += 1
                txt = (r.get("text") or "").strip()
                dt_s = (r.get("datetime") or "").strip()
                if not txt or len(dt_s) < 10:
                    n_empty += 1
                    continue
                k = kind(txt)
                ital = (k != "danger") and kind2(txt)
                if k != "danger" and not ital:
                    continue
                terr, how = territory(ch, txt)
                if terr == "не определено":
                    continue
                t = when(dt_s, txt)
                ty = ttype(txt)
                key = (terr, ty, t.strftime("%Y-%m-%d %H:%M"), txt[:60])
                if k == "danger":
                    if key in seen_d:
                        continue
                    seen_d.add(key)
                else:
                    if key in seen_i:
                        continue
                    seen_i.add(key)
                msgs.append({"ch": ch, "status": st, "t": t, "terr": terr, "ty": ty,
                             "k": "danger" if k == "danger" else KIND_ITAL,
                             "spec": speculative(txt), "text": txt,
                             "week": wk(t)})
    msgs.sort(key=lambda m: m["t"])
    n_danger = sum(1 for m in msgs if m["k"] == "danger")
    n_ital = len(msgs) - n_danger

    # clusters as tdlib.events2.cluster2
    groups = []
    cur = []
    for m in msgs:
        if cur and (m["t"] - cur[-1]["t"]) <= timedelta(minutes=CLUSTER_MIN) \
                and m["terr"] == cur[-1]["terr"] and m["ty"] == cur[-1]["ty"]:
            cur.append(m)
        else:
            if cur:
                groups.append(cur)
            cur = [m]
    if cur:
        groups.append(cur)

    weekly = Counter()
    chw = Counter()
    n_clusters = 0
    n_base2 = 0
    cl_rows = []
    for g in groups:
        n_clusters += 1
        terr = g[0]["terr"]
        week = g[0]["week"]
        chans = {x["ch"] for x in g}
        base2 = (not any(x["spec"] for x in g)) and g[0]["ty"] != "прочее" \
            and terr != FEDERAL and "страховой" not in terr \
            and any(reg.get(c, {}).get("status") in OFFICIAL for c in chans)
        weekly[week] += 1 if base2 else 0
        if base2:
            n_base2 += 1
            for c in chans:
                chw[(c, week)] += 1
            cl_rows.append((week, terr, g[0]["ty"], ",".join(sorted(chans)), g[0]["t"]))

    with io.open(os.path.join(OUT, "clusters_base2.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["week", "territory", "type", "channels", "t"])
        for week, terr, ty, chs, t in cl_rows:
            w.writerow([week, terr, ty, chs, t.strftime("%Y-%m-%d %H:%M:%S")])

    # per-channel weekly (territory, week) units from detected messages
    units = Counter()
    for m in msgs:
        units[(m["ch"], m["terr"], m["week"])] += 1

    with io.open(os.path.join(OUT, "channel_week_events.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["channel", "territory", "week", "n_msgs"])
        for (c, t, wk_), n in sorted(units.items()):
            w.writerow([c, t, wk_, n])

    with io.open(os.path.join(OUT, "channel_week_base2.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["channel", "week", "n_base2"])
        for (c, wk_), n in sorted(chw.items()):
            w.writerow([c, wk_, n])

    with io.open(os.path.join(OUT, "weekly_base2.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["week", "n_base2"])
        for wk_, n in sorted(weekly.items()):
            w.writerow([wk_, n])

    meta = {"messages_total": n_total, "skipped_empty": n_empty,
            "detected_msgs": len(msgs), "danger": n_danger, "ital": n_ital,
            "clusters": n_clusters, "clusters_base2": n_base2,
            "weeks": len(weekly), "channel_week_units": len(units),
            "min_t": msgs[0]["t"].isoformat() if msgs else None,
            "max_t": msgs[-1]["t"].isoformat() if msgs else None}
    with io.open(os.path.join(OUT, "events_meta.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, ensure_ascii=False, indent=1)
    print(json.dumps(meta, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()

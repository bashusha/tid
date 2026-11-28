#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Ряды из выгруженных каналов: пары «опасность → отбой» + агрегаты.

Улучшения против первой версии:
- один «отбой» закрывает все опасности в окне;
- «отбой» без типа закрывает любой тип;
- пары ищутся между каналами (в пределах одной территории);
- дедуп одинаковых сообщений;
- окно 72 ч.

Запуск:  python -I tools/tg_series.py data/tg work/series
"""
import csv
import io
import os
import re
import sys
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from tg_territory import territory  # noqa: E402

DANGER = ("ОПАСНОСТЬ", "УГРОЗА", "АТАКА БПЛА")
LIFT = "ОТБОЙ"
TYPES = [("ракетная", "РАКЕТ"), ("бпла", "БПЛА"), ("бпла", "БЕСПИЛОТ"),
         ("минирование", "МИНИРОВАН"), ("эвакуация", "ЭВАКУАЦ"),
         ("перекрытие", "ПЕРЕКРЫТ")]
CLOCK = re.compile(r'(\d{1,2}):(\d{2})')
WINDOW = timedelta(hours=72)

# официальные каналы (база индекса)
OFFICIAL = {"operativno31", "gubernator_46", "operativ_crimea", "opershtab23",
            "opershtab_murmansk", "tatar_opershtab", "YakutiaOpershtab",
            "coronavirus_stavropol", "shtabkrsk", "fedorishchev_official",
            "ryazanoblast_official", "mos_sobyanin", "mchs_official",
            "mchsdagestan", "mchskbr", "mchs_mo", "mchs_sevastopol",
            "mchstomsk", "mchs_sochi"}
# спекулятивные формулировки — не введение опасности
SPEC = ("СОХРАНЯЕТСЯ", "ОЖИДАЕТСЯ", "ПРОГНОЗ", "НА НОЧЬ", "В БЛИЖАЙШИЕ ДНИ",
        "МОЖЕТ", "ВЕРОЯТН")


ALERT = re.compile(r'(?<!БЕЗ)ОПАСНОСТЬ')
THREAT = ("УГРОЗА АТАКИ", "УГРОЗА ПОВТОРНОЙ", "УГРОЗА БПЛА", "УГРОЗА РАКЕТНОЙ")
NOT_ALERT = ("ОПАСНОСТЬ ДЛЯ ЖИЗНИ", "ОПАСНОСТЬ ДЛЯ ЗДОРОВЬЯ", "ОПАСНОСТЬ ВОЗНИКНОВЕНИЯ")


def kind(t):
    u = t.upper()
    if LIFT in u:
        return "lift"
    if any(k in u for k in NOT_ALERT):
        return ""
    if ALERT.search(u) or any(k in u for k in THREAT):
        return "danger"
    return ""


def ttype(t):
    u = t.upper()
    for name, key in TYPES:
        if key in u:
            return name
    return "прочее"


def when(dt, text):
    try:
        base = datetime.strptime(dt[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        base = datetime.strptime(dt[:10], "%Y-%m-%d")
    m = CLOCK.search(text)
    if m:
        h, mi = int(m.group(1)), int(m.group(2))
        if h <= 23 and mi <= 59:
            return base.replace(hour=h, minute=mi, second=0)
    return base


def load(root):
    msgs, seen = [], set()
    for ch in sorted(os.listdir(root)):
        p = os.path.join(root, ch, "messages.csv")
        if not os.path.exists(p):
            continue
        for r in csv.DictReader(io.open(p, encoding="utf-8-sig"), delimiter=";"):
            text = (r.get("text") or "").strip()
            dt = (r.get("datetime") or "").strip()
            if not text or not dt:
                continue
            k = kind(text)
            if not k:
                continue
            t = when(dt, text)
            terr, _ = territory(ch, text)
            key = (terr, ttype(text), t.strftime("%Y-%m-%d %H:%M"), text[:60])
            if key in seen:
                continue
            seen.add(key)
            cls = "official" if ch in OFFICIAL else ("radar" if "radar" in ch.lower() else "other")
            spec = any(w in text.upper() for w in SPEC)
            msgs.append({"ch": ch, "id": r["msg_id"], "t": t, "k": k,
                         "ty": ttype(text), "terr": terr, "text": text,
                         "cls": cls, "spec": spec})
    msgs.sort(key=lambda x: x["t"])
    return msgs


def cluster(msgs):
    """Опасности -> события: территория + тип + окно 30 мин."""
    dangers = [m for m in msgs if m["k"] == "danger"]
    dangers.sort(key=lambda x: x["t"])
    events, cur = [], []
    for m in dangers:
        if cur and (m["t"] - cur[-1]["t"]) <= timedelta(minutes=30) \
                and m["terr"] == cur[-1]["terr"] and m["ty"] == cur[-1]["ty"]:
            cur.append(m)
        else:
            if cur:
                events.append(cur)
            cur = [m]
    if cur:
        events.append(cur)
    out = []
    for grp in events:
        out.append({"t": grp[0]["t"], "ty": grp[0]["ty"], "terr": grp[0]["terr"],
                    "ch": ",".join(sorted({g["ch"] for g in grp})),
                    "n": len(grp), "text": grp[0]["text"],
                    "cls": grp[0]["cls"], "spec": any(g["spec"] for g in grp)})
    return out


def pair(msgs):
    by_terr = {}
    for m in msgs:
        by_terr.setdefault(m["terr"], []).append(m)
    used = set()
    pairs = []
    for terr, lst in by_terr.items():
        for i, m in enumerate(lst):
            if m["k"] != "lift" or m["id"] in used:
                continue
            group = []
            j = i - 1
            while j >= 0 and (m["t"] - lst[j]["t"]) <= WINDOW:
                d = lst[j]
                if d["k"] == "danger" and d["id"] not in used:
                    if d["ty"] == m["ty"] or m["ty"] == "прочее":
                        group.append(d)
                j -= 1
            for d in group:
                used.add(d["id"])
                pairs.append((terr, d, m))
    return pairs


def pair_events(events, msgs):
    lifts = [m for m in msgs if m["k"] == "lift"]
    lifts.sort(key=lambda x: x["t"])
    used, pairs = set(), []
    for lf in lifts:
        group = []
        for ev in events:
            if ev["t"] in used or ev["terr"] != lf["terr"]:
                continue
            if ev["ty"] != lf["ty"] and lf["ty"] != "прочее":
                continue
            if ev["t"] > lf["t"] or (lf["t"] - ev["t"]) > WINDOW:
                continue
            group.append(ev)
        for ev in group:
            used.add(ev["t"])
            pairs.append((ev, lf))
    return pairs, used


def main():
    root, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    msgs = load(root)
    events = cluster(msgs)
    pairs, closed = pair_events(events, msgs)
    with io.open(os.path.join(out, "pairs.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "type", "event_time", "channels", "n_messages",
                    "lift_time", "lift_channel", "duration_min", "text"])
        for ev, lf in pairs:
            w.writerow([ev["terr"], ev["ty"], ev["t"].strftime("%Y-%m-%d %H:%M"),
                        ev["ch"], ev["n"], lf["t"].strftime("%Y-%m-%d %H:%M"),
                        lf["ch"], int((lf["t"] - ev["t"]).total_seconds() // 60),
                        ev["text"][:150]])
    with io.open(os.path.join(out, "open.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "type", "time", "channels", "n_messages", "text"])
        for ev in events:
            if ev["t"] not in closed:
                w.writerow([ev["terr"], ev["ty"], ev["t"].strftime("%Y-%m-%d %H:%M"),
                            ev["ch"], ev["n"], ev["text"][:150]])
    agg = {}
    for ev in events:
        wk = ev["t"].strftime("%Y-W%W")
        a = agg.setdefault((ev["terr"], wk), {"events": 0, "closed": 0, "dur": 0})
        a["events"] += 1
    for ev, lf in pairs:
        wk = ev["t"].strftime("%Y-W%W")
        a = agg[(ev["terr"], wk)]
        a["closed"] += 1
        a["dur"] += int((lf["t"] - ev["t"]).total_seconds() // 60)
    with io.open(os.path.join(out, "region_week.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "week", "events", "closed", "open",
                    "total_duration_min", "mean_duration_min"])
        for (terr, wk), a in sorted(agg.items()):
            w.writerow([terr, wk, a["events"], a["closed"], a["events"] - a["closed"],
                        a["dur"], round(a["dur"] / a["closed"], 1) if a["closed"] else ""])
    # все события (безотносительно пар) — для рядов введения опасности
    with io.open(os.path.join(out, "events.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "type", "event_time", "channels", "n_messages", "text"])
        for ev in events:
            w.writerow([ev["terr"], ev["ty"], ev["t"].strftime("%Y-%m-%d %H:%M"),
                        ev["ch"], ev["n"], ev["text"][:150]])
    agg2 = {}
    for ev in events:
        wk = ev["t"].strftime("%Y-W%W")
        a = agg2.setdefault((ev["terr"], wk, ev["ty"]), 0)
        agg2[(ev["terr"], wk, ev["ty"])] += 1
    with io.open(os.path.join(out, "danger_week.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["territory", "week", "type", "events"])
        for (terr, wk, ty), n in sorted(agg2.items()):
            w.writerow([terr, wk, ty, n])
    base = [e for e in events if e["cls"] == "official" and not e["spec"]]
    radar = [e for e in events if e["cls"] == "radar" and not e["spec"]]
    for name, subset in (("base_week.csv", base), ("radar_week.csv", radar)):
        agg3 = {}
        for ev in subset:
            k = (ev["terr"], ev["t"].strftime("%Y-W%W"), ev["ty"])
            agg3[k] = agg3.get(k, 0) + 1
        with io.open(os.path.join(out, name), "w", encoding="utf-8-sig", newline="") as fh:
            w = csv.writer(fh, delimiter=";")
            w.writerow(["territory", "week", "type", "events"])
            for (terr, wk, ty), v in sorted(agg3.items()):
                w.writerow([terr, wk, ty, v])
    print("база (официальные, без спекуляций) %d, радар конкретных %d" % (len(base), len(radar)))
    print("сообщений %d, событий %d, пар %d, открытых %d"
          % (len(msgs), len(events), len(pairs), len(events) - len(closed)))


if __name__ == "__main__":
    main()
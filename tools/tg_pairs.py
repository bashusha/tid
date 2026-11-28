#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Пары «опасность → отбой» из выгруженных каналов.

Запуск:  python -I tools/tg_pairs.py data/tg <выходной.csv>
"""
import csv
import io
import os
import re
import sys
from datetime import datetime, timedelta

DANGER = ("ОПАСНОСТЬ", "УГРОЗА", "АТАКА БПЛА")
LIFT = "ОТБОЙ"
TYPES = [("ракетная", "РАКЕТ"), ("бпла", "БПЛА"), ("бпла", "БЕСПИЛОТ"),
         ("минирование", "МИНИРОВАН"), ("эвакуация", "ЭВАКУАЦ"),
         ("перекрытие", "ПЕРЕКРЫТ")]
CLOCK = re.compile(r'(\d{1,2}):(\d{2})')


def kind(text):
    u = text.upper()
    if LIFT in u:
        return "lift"
    if any(k in u for k in DANGER):
        return "danger"
    return ""


def ttype(text):
    u = text.upper()
    for name, key in TYPES:
        if key in u:
            return name
    return "прочее"


def when(dt, text):
    """Время события: сначала время из текста, иначе дата сообщения."""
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


def main():
    root, dst = sys.argv[1], sys.argv[2]
    pairs, open_d = [], []
    for ch in sorted(os.listdir(root)):
        p = os.path.join(root, ch, "messages.csv")
        if not os.path.exists(p):
            continue
        rows = list(csv.DictReader(io.open(p, encoding="utf-8-sig"), delimiter=";"))
        msgs = []
        for r in rows:
            if not (r["text"] or "").strip() or not (r.get("datetime") or r.get("date") or "").strip():
                continue
            k = kind(r["text"] or "")
            if k:
                msgs.append((when(r.get("datetime") or r.get("date"), r["text"]), int(r["msg_id"]), k,
                             ttype(r["text"]), r["text"]))
        msgs.sort()
        used = set()
        for t, mid, k, ty, text in msgs:
            if k != "lift":
                continue
            # один «отбой» закрывает все опасности того же типа в окне 72 ч
            group = []
            for t2, mid2, k2, ty2, text2 in msgs:
                if k2 != "danger" or mid2 in used:
                    continue
                if ty2 != ty and ty != "прочее":
                    continue
                if t2 > t or (t - t2) > timedelta(hours=72):
                    continue
                group.append((t2, mid2, text2))
            if not group:
                continue
            group.sort()
            for t2, mid2, text2 in group:
                used.add(mid2)
                pairs.append([ch, ty, mid2, t2.strftime("%Y-%m-%d %H:%M"),
                              mid, t.strftime("%Y-%m-%d %H:%M"),
                              int((t - t2).total_seconds() // 60), text2[:150],
                              text[:150]])
        for t, mid, k, ty, text in msgs:
            if k == "danger" and mid not in used:
                open_d.append([ch, ty, mid, t.strftime("%Y-%m-%d %H:%M"), text[:150]])
    with io.open(dst, "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["channel", "type", "danger_id", "danger_time", "lift_id",
                    "lift_time", "duration_min", "danger_text", "lift_text"])
        w.writerows(pairs)
    with io.open(dst.replace(".csv", "_open.csv"), "w", encoding="utf-8-sig", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["channel", "type", "msg_id", "time", "text"])
        w.writerows(open_d)
    print("пар %d, открытых опасностей %d" % (len(pairs), len(open_d)))


if __name__ == "__main__":
    main()
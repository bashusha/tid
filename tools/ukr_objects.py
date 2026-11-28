#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""K5: парсер укр. каналов (exilenova_plus, oko_gora) — объектный контур.
Алерт и факт не различаем (решение 71): считаем сообщения с упоминанием объектов.
Вход read-only: data/ukr/<ch>/messages.csv (msg_id;datetime;text).
Выход: work/sources/{ukr_objects_weekly.csv, ukr_objects_list.csv, ukr_results.json}."""
import csv
import io
import json
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[3]
PROJ = STEND / "projects" / "2026-11_ru-terrorism"
SRC = PROJ / "work" / "sources"
sys.path.insert(0, str(STEND))
from wxlib import breaks as B  # noqa: E402

KW = {
    "нпз": r"НПЗ|нафтоперероб|нефтеперераб",
    "энергетика": r"ТЕЦ|ТЭЦ|підстанц|подстанц|енерг|энерг",
    "склад_база": r"нафтобаз|нефтебаз|склад|база",
    "аэродром": r"аеродром|аэродром|аеропорт|аэропорт",
    "завод": r"завод|заводу|заводі",
}
COORD = re.compile(r"(\d{2}[.,]\d{2,5})\s*[,;]\s*(\d{2}[.,]\d{2,5})")


def week_of(dt):
    d = date.fromisoformat(dt[:10])
    y, w, _ = d.isocalendar()
    return "%dW%03d" % (y, w), d


def main():
    rows, cnt = [], Counter()
    dates = []
    for ch in ("exilenova_plus", "oko_gora"):
        with io.open(PROJ / "data" / "ukr" / ch / "messages.csv", encoding="utf-8-sig") as f:
            msgs = list(csv.DictReader(f, delimiter=";"))
        for m in msgs:
            t = m.get("text") or ""
            hits = [k for k, pat in KW.items() if re.search(pat, t, re.I)]
            if not hits:
                continue
            wk, d = week_of(m["datetime"])
            cnt[wk] += 1
            dates.append(d)
            cm = COORD.search(t)
            rows.append({"date": m["datetime"][:10], "week": wk, "channel": ch,
                         "objects": "/".join(hits),
                         "lat": cm.group(1).replace(",", ".") if cm else "",
                         "lon": cm.group(2).replace(",", ".") if cm else "",
                         "text": re.sub(r"\s+", " ", t)[:120]})
    wk = sorted(cnt)
    y = np.array([cnt[w] for w in wk], dtype=float)
    with io.open(SRC / "ukr_objects_weekly.csv", "w", encoding="utf-8", newline="") as f:
        f.write("week;messages\n")
        for w, v in zip(wk, y):
            f.write("%s;%d\n" % (w, int(v)))
    with io.open(SRC / "ukr_objects_list.csv", "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, delimiter=";", fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    top = Counter()
    for r in rows:
        top[r["objects"]] += 1
    ncoord = sum(1 for r in rows if r["lat"])
    c = B.fit(np.arange(len(y), dtype=float), y, margin=6)
    by = {}
    for x in c:
        by.setdefault(x["kind"], []).append(x)
    best = max(c, key=lambda x: x["logml"])
    res = {"window": [wk[0], wk[-1]], "n_weeks": len(y), "messages": int(y.sum()),
           "with_coords": ncoord, "top_object_mix": top.most_common(5),
           "verdict": best["kind"], "tau": wk[int(round(best["tau"]))] if best["tau"] is not None else None,
           "sum_object_mix": dict(top)}
    with io.open(SRC / "ukr_results.json", "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    print("укр: %d недель (%s…%s), %d сообщений с объектами, с координатами %d"
          % (len(y), wk[0], wk[-1], y.sum(), ncoord))
    print("  микс:", top.most_common(4))
    print("  детектор: %s tau %s" % (res["verdict"], res["tau"]))


if __name__ == "__main__":
    main()

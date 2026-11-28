#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T30. Сборка артефактов блока S2 «Индекс частоты» (контур events2).

Запуск (из корня стенда, интерпретатор .venv):

    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T30_s2_index/build_s2.py
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T30_s2_index/build_s2.py --nb

Без аргументов: только CSV в work/index2/ (идемпотентно, бит-в-бит).
С --nb: дополнительно собирает и исполняет notebook/S2/S2_index.ipynb
(nbformat + nbclient, ядро .venv).

Что делает:
  1. events2 (tdlib.events2): load_messages2 -> cluster2 -> base_events2;
     пины T29 (17 432 / 36; Москва 1 215; МО 6; Крым 529 + Сев 334).
  2. base2_day   (date;territory;events) — все события базы, 36 территорий,
     «Крым и Севастополь» = 529+334 = 863 (наше решение, не адм. деление).
  3. base2_week  (territory;week;type;events) — ISO-недели, все типы.
  4. index_types (type;events) — индекс = бпла + ракетная.
  5. sync_weekly (week;events) — суммарный недельный ряд индекса (все
     территории, MSK, понедельник).
  6. fragments   (territory;start;end;...) — фрагментный слой H6 (структура).
  7. Тест синхронизации: формальный детектор break'ов (одинаковый алгоритм
     для алертов / radar / аэропортов) + глаз-приор 2024-08, 2026-05-30.

Входы (только чтение): tdlib/*, work/series2/*, data/tg,
projects/2026-11_ru-airspace/work/synthetic/{airport_closures.csv,entities.csv}.
Выходы: work/index2/*.csv, notebook/S2/S2_index.ipynb (только с --nb).
"""
import argparse
import csv
import io
import json
import math
import os
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

try:  # читаемый stdout в логах (стенд: cp1251)
    sys.stdout.reconfigure(encoding="utf-8")
except AttributeError:
    pass

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))

import tdlib.events2 as e2  # noqa: E402

DATA_TG = PROJECT / "data" / "tg"
SERIES2 = PROJECT / "work" / "series2"
IDX = PROJECT / "work" / "index2"
AIRFIELD = STEND / "projects" / "2026-11_ru-airspace" / "work" / "synthetic"
AIRPORT_CLOSURES = AIRFIELD / "airport_closures.csv"
ENTITIES = AIRFIELD / "entities.csv"

INDEX_TYPES = ("бпла", "ракетная")
CRIMEA_PARTS = ("Республика Крым", "Севастополь")
CRIMEA_AGG = "Крым и Севастополь"
EYE_PRIOR = (date(2024, 8, 1), date(2026, 5, 30))   # «глаз» заказчика
SYNC_TOL_DAYS = 7                                    # допуск ±1 неделя
EYE_TOL_DAYS = 31                                    # допуск ±1 месяц (реш. 72а)
FRAG_GAP_DAYS = 3                                    # «малые промежутки»

PIN = {
    "base2_events": 17432,
    "base2_terr": 36,
    "moscow": 1215,
    "mo": 6,
    "crimea": 529,
    "sevastopol": 334,
    "crimea_agg": 863,
    "months_2026": {"2026-08": 1307, "2026-07": 1290, "2026-10": 1139,
                    "2026-06": 1129, "2026-09": 977, "2026-05": 788,
                    "2026-11": 767, "2026-03": 640},
}


# --------------------------------------------------------------------- csv

def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


# ------------------------------------------------------------------- время

def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def week_of(dt):
    return iso_week(dt.date() if isinstance(dt, datetime) else dt)


def week_monday(w):
    """'YYYY-Www' -> дата понедельника этой ISO-недели."""
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def all_weeks(d0, d1):
    """Все ISO-недели (строки 'YYYYWww') от d0 до d1 включительно."""
    out, cur = [], d0
    while cur <= d1:
        w = iso_week(cur)
        if w not in out:
            out.append(w)
        cur += timedelta(days=1)
    return out


def parse_dt(s):
    s = (s or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 2], fmt)
        except ValueError:
            pass
    raise ValueError("не разобрано время: %r" % s)


# ------------------------------------------------------------------- база

def load_base2():
    """events2 -> base2 (список событий) + число сообщений msgs2."""
    msgs = e2.load_messages2(str(DATA_TG))
    events = e2.cluster2(msgs)
    base2 = e2.base_events2(events)
    return base2, len(msgs), len(events)


def map_terr(t):
    """Агрегация «Крым и Севастополь» (наше решение, не адм. деление)."""
    return CRIMEA_AGG if t in CRIMEA_PARTS else t


def check_pins(base2):
    """Стоп-условие: пины T29/74 не сошлись."""
    bad = []
    if len(base2) != PIN["base2_events"]:
        bad.append("base2 %d != %d" % (len(base2), PIN["base2_events"]))
    terr = Counter(map_terr(e["terr"]) for e in base2)
    if len({e["terr"] for e in base2}) != PIN["base2_terr"]:
        bad.append("территорий base2 %d != %d"
                   % (len({e["terr"] for e in base2}), PIN["base2_terr"]))
    raw = Counter(e["terr"] for e in base2)
    if raw.get("Москва") != PIN["moscow"]:
        bad.append("Москва %d != %d" % (raw.get("Москва"), PIN["moscow"]))
    if raw.get("Московская область") != PIN["mo"]:
        bad.append("МО %d != %d" % (raw.get("Московская область"), PIN["mo"]))
    if raw.get("Республика Крым") != PIN["crimea"]:
        bad.append("Крым %d != %d" % (raw.get("Республика Крым"), PIN["crimea"]))
    if raw.get("Севастополь") != PIN["sevastopol"]:
        bad.append("Севастополь %d != %d"
                   % (raw.get("Севастополь"), PIN["sevastopol"]))
    if terr.get(CRIMEA_AGG) != PIN["crimea_agg"]:
        bad.append("Крым+Сев %d != %d" % (terr.get(CRIMEA_AGG),
                                          PIN["crimea_agg"]))
    months = Counter(week_month(e["t"]) for e in base2)
    for m, want in PIN["months_2026"].items():
        if months.get(m) != want:
            bad.append("месяц %s %d != %d" % (m, months.get(m), want))
    if bad:
        raise SystemExit("СТОП: пины не сошлись:\n  - " + "\n  - ".join(bad))


def week_month(dt):
    return "%04d-%02d" % (dt.year, dt.month)


# --------------------------------------------------- таблицы блока S2 (CSV)

def build_day(base2):
    """base2_day: (date, territory, events); 36 территорий, агрегат 863."""
    c = Counter((e["t"].date().isoformat(), map_terr(e["terr"])) for e in base2)
    rows = [[d, t, n] for (d, t), n in sorted(c.items())]
    names = {t for _, t, _ in rows}
    if "Севастополь" not in names:
        # реверсивность: сырой компонент остаётся в словаре (0 событий,
        # события 334 входят в агрегат); нужно для 36 территорий словаря
        rows.append([min(d for d, _, _ in rows), "Севастополь", 0])
        rows.sort(key=lambda r: (r[0], r[1]))
    return rows


def build_week(base2):
    """base2_week: (territory, week, type, events), ISO-недели, все типы."""
    c = Counter((map_terr(e["terr"]), week_of(e["t"]), e["ty"])
                for e in base2)
    return [[t, w, ty, n] for (t, w, ty), n in sorted(c.items())]


def build_index_types(base2):
    """index_types: (type, events) — только индексные типы."""
    c = Counter(e["ty"] for e in base2 if e["ty"] in INDEX_TYPES)
    return [[ty, c.get(ty, 0)] for ty in INDEX_TYPES]


def build_sync_weekly(base2):
    """sync_weekly: (week, events) — суммарный недельный ряд индекса."""
    c = Counter(week_of(e["t"]) for e in base2 if e["ty"] in INDEX_TYPES)
    ds = [e["t"].date() for e in base2]
    weeks = all_weeks(min(ds), max(ds))
    return [[w, c.get(w, 0)] for w in weeks]


def build_fragments_full(base2):
    """Фрагментный слой H6: кластеры дней с малыми промежутками + gaps.

    Колонки: territory;start;end;duration_days;events;n_types;type_mix;
    n_active_days;gap_after_days. Модели не строятся (структура для S3).
    """
    by_terr = defaultdict(list)
    for e in base2:
        by_terr[map_terr(e["terr"])].append((e["t"].date(), e["ty"]))
    out = []
    for t in sorted(by_terr):
        days = sorted(by_terr[t])
        by_date = defaultdict(list)
        for d, ty in days:
            by_date[d].append(ty)
        frags, cur = [], [min(by_date)]
        for d in sorted(by_date)[1:]:
            if (d - cur[-1]).days <= FRAG_GAP_DAYS:
                cur.append(d)
            else:
                frags.append(cur)
                cur = [d]
        frags.append(cur)
        for i, fr in enumerate(frags):
            start, end = fr[0], fr[-1]
            types = Counter()
            for d in fr:
                types.update(by_date[d])
            ev = sum(types.values())
            mix = "/".join("%s:%d" % (k, v) for k, v in types.most_common())
            gap_after = ""
            if i + 1 < len(frags):
                gap_after = (frags[i + 1][0] - end).days - 1
            out.append([t, start.isoformat(), end.isoformat(),
                        (end - start).days + 1, ev, len(types), mix,
                        len(fr), gap_after])
    return out

# ------------------------------------------------- ряды для теста синхронизации

def radar_weekly():
    """radar-слой (layer_day, layer == radar) -> {week: events}."""
    c = Counter()
    for r in read_csv(SERIES2 / "layer_day.csv"):
        if r["layer"] == "radar":
            c[week_of(date.fromisoformat(r["date"]))] += int(r["events"])
    return c


def airports_weekly():
    """airport_closures -> {week: episodes}; дубликаты (is_duplicate) не считаем."""
    c = Counter()
    for r in read_csv(AIRPORT_CLOSURES, delim=","):
        if (r.get("is_duplicate") or "").strip().lower() == "true":
            continue
        if not (r.get("restriction_start") or "").strip():
            continue
        c[week_of(parse_dt(r["restriction_start"]))] += 1
    return c


def airports_region_week():
    """Слот «аэропорты»: episode -> (регион, неделя); регион из entities.csv."""
    reg = {r["airport_icao"]: r["region_id"]
           for r in read_csv(ENTITIES, delim=",")}
    c = Counter()
    for r in read_csv(AIRPORT_CLOSURES, delim=","):
        if (r.get("is_duplicate") or "").strip().lower() == "true":
            continue
        if not (r.get("restriction_start") or "").strip():
            continue
        c[(reg.get(r["airport_icao"], "не определён"),
           week_of(parse_dt(r["restriction_start"])))] += 1
    return c


# ------------------------------------------------------- формальный детектор

def _rss(v):
    m = sum(v) / len(v)
    return sum((x - m) ** 2 for x in v)


def _best_split(v):
    best = None
    for i in range(1, len(v)):
        r = _rss(v[:i]) + _rss(v[i:])
        if best is None or r < best[0]:
            best = (r, i)
    return best


def detect_breaks(weeks, vals, max_breaks=8, min_seg=8):
    """Бинарная сегментация (Гаусс, mean-shift) с BIC-порогом.

    Один и тот же алгоритм для всех рядов (решение 72а). Возвращает список
    словарь: week, i, bic, mean_before, mean_after, n_before, n_after.
    """
    n = len(vals)
    if n < 2 * min_seg:
        return []
    segs = [(0, n)]
    out = []
    thr = 2.0 * math.log(n)
    for _ in range(max_breaks):
        best = None
        for a, b in segs:
            if b - a < 2 * min_seg:
                continue
            r_full = _rss(vals[a:b])
            if r_full <= 0:
                continue
            r, i = _best_split(vals[a:b])
            if r <= 0:
                continue
            bic = (b - a) * math.log(r_full / r)
            if best is None or bic > best[0]:
                best = (bic, a, a + i, b, r_full)
        if best is None or best[0] <= thr:
            break
        bic, a, i, b, _ = best
        out.append({"week": weeks[i], "i": i, "bic": round(bic, 2),
                    "mean_before": round(sum(vals[a:i]) / (i - a), 2),
                    "mean_after": round(sum(vals[i:b]) / (b - i), 2),
                    "n_before": i - a, "n_after": b - i})
        segs.remove((a, b))
        segs.extend([(a, i), (i, b)])
    return sorted(out, key=lambda x: x["i"])


def match_break(br, other, wpos):
    """Ближайший break другого ряда в пределах ±SYNC_TOL_DAYS (общая ось)."""
    best = None
    for ob in other:
        d = abs(wpos[br["week"]] - wpos[ob["week"]])
        if d <= SYNC_TOL_DAYS // 7 and (best is None or d < best[0]):
            best = (d, ob)
    return best


def sync_analysis(alerts, radar, airports):
    """Тест синхронизации: 4 исхода (решение 72в) + глаз-приор."""
    aw = [w for w, _ in alerts]
    rw = [w for w, _ in radar]
    pw = [w for w, _ in airports]
    av = [v for _, v in alerts]
    rv = [v for _, v in radar]
    pv = [v for _, v in airports]
    ba = detect_breaks(aw, av)
    brd = detect_breaks(rw, rv)
    bap = detect_breaks(pw, pv)
    wpos = {w: i for i, w in enumerate(sorted(set(aw) | set(rw) | set(pw)))}

    rows = []
    for b in ba:
        mr = match_break(b, brd, wpos)
        mp = match_break(b, bap, wpos)
        if mr or mp:
            outcome = "внешнее"
        else:
            outcome = "внутреннее"
        rows.append({"series": "алерты", "week": b["week"],
                     "mean_before": b["mean_before"],
                     "mean_after": b["mean_after"],
                     "radar": mr[1]["week"] if mr else "",
                     "аэропорты": mp[1]["week"] if mp else "",
                     "исход": outcome})
    for b in brd:
        ma = match_break(b, ba, wpos)
        mp = match_break(b, bap, wpos)
        if not ma:
            rows.append({"series": "radar", "week": b["week"],
                         "mean_before": b["mean_before"],
                         "mean_after": b["mean_after"],
                         "radar": "", "аэропорты": mp[1]["week"] if mp else "",
                         "исход": "их артефакт" if not mp else "внешнее"})
    for b in bap:
        ma = match_break(b, ba, wpos)
        mr = match_break(b, brd, wpos)
        if not ma and not mr:
            rows.append({"series": "аэропорты", "week": b["week"],
                         "mean_before": b["mean_before"],
                         "mean_after": b["mean_after"],
                         "radar": "", "аэропорты": "",
                         "исход": "их артефакт"})
    rows.sort(key=lambda r: (r["week"], r["series"]))

    eye = []
    for d in EYE_PRIOR:
        near = []
        for name, brs in (("алерты", ba), ("radar", brd), ("аэропорты", bap)):
            best = None
            for b in brs:
                dist = abs((week_monday(b["week"]) - d).days)
                if dist <= EYE_TOL_DAYS and (best is None or dist < best[0]):
                    best = (dist, b)
            if best:
                near.append("%s %s (±%d дн)" % (name, best[1]["week"], best[0]))
        eye.append({"prior": d.isoformat(), "breaks": near,
                    "итог": "подтверждён" if near else "не подтверждён"})

    power = {"недель_алерты": len(aw), "недель_radar": len(rw),
             "недель_аэропорты": len(pw),
             "событий_алерты": sum(av), "событий_radar": sum(rv),
             "эпизодов_аэропорты": sum(pv)}
    if not ba and not brd and not bap:
        outcome = "не определено"
    elif any(r["исход"] == "внешнее" for r in rows):
        outcome = "внешнее"
    else:
        outcome = "внутреннее"
    return {"breaks": {"алерты": ba, "radar": brd, "аэропорты": bap},
            "rows": rows, "eye": eye, "power": power, "outcome": outcome}


# ------------------------------------------------------------------- сборка

def build_csv():
    base2, n_msgs, n_events = load_base2()
    check_pins(base2)

    day = build_day(base2)
    week = build_week(base2)
    itypes = build_index_types(base2)
    sync = build_sync_weekly(base2)
    frags = build_fragments_full(base2)

    idx_sum = sum(n for _, n in itypes)
    write_csv(IDX / "base2_day.csv", ["date", "territory", "events"], day)
    write_csv(IDX / "base2_week.csv",
              ["territory", "week", "type", "events"], week)
    write_csv(IDX / "index_types.csv", ["type", "events"], itypes)
    write_csv(IDX / "sync_weekly.csv", ["week", "events"], sync)
    write_csv(IDX / "fragments.csv",
              ["territory", "start", "end", "duration_days", "events",
               "n_types", "type_mix", "n_active_days", "gap_after_days"],
              frags)

    alerts = [(w, n) for w, n in sync]
    radar = sorted(radar_weekly().items())
    airports = sorted(airports_weekly().items())
    sync_res = sync_analysis(alerts, radar, airports)

    summary = {
        "msgs2": n_msgs, "events2": n_events, "base2": len(base2),
        "base2_terr": len({e["terr"] for e in base2}),
        "day_rows": len(day), "week_rows": len(week),
        "index_events": idx_sum, "sync_weeks": len(sync),
        "fragments": len(frags),
        "types": dict(Counter(e["ty"] for e in base2).most_common()),
        "sync": sync_res,
    }
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nb", action="store_true",
                    help="собрать и исполнить notebook/S2/S2_index.ipynb")
    args = ap.parse_args()
    s = build_csv()
    print(json.dumps({k: v for k, v in s.items() if k != "sync"},
                     ensure_ascii=False, indent=1))
    print("sync outcome:", s["sync"]["outcome"])
    for r in s["sync"]["rows"]:
        print("  break", r["series"], r["week"], r["mean_before"], "->",
              r["mean_after"], "| radar", r["radar"] or "-",
              "| аэропорты", r["аэропорты"] or "-", "|", r["исход"])
    for e in s["sync"]["eye"]:
        print("  глаз", e["prior"], e["итог"], e["breaks"])
    if args.nb:
        import build_nb_s2
        build_nb_s2.build_and_execute()


if __name__ == "__main__":
    main()

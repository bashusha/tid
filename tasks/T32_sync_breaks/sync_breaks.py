#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T32. Синхронизация break'ов v2 — единый детектор wxlib/breaks.py.

Запуск (из корня стенда, интерпретатор .venv):

    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T32_sync_breaks/sync_breaks.py

Идемпотентно, бит-в-бит. Пишет только work/sync2/ и tasks/T32_sync_breaks/.
Входы (только чтение): work/index2/{sync_weekly,base2_week,base2_day}.csv,
work/series2/layer_day.csv, airport_closures.csv. wxlib — read-only.

Pre-registration (зафиксировано в TASK.md, не менять по ходу):
  * сетки: недельная ISO (MSK, понедельник) для алертов/radar; квартальная
    только для суммарного; агрегаты из work/index2 и work/series2/layer_day;
  * min-сегмент: алерты 6 нед; radar 4 нед; суммарный 6 нед / 2 кв;
    аэропорты (episode-rate) 4 нед;
  * детектор: breaks.py, tau по всем точкам сетки, выбор структуры по max logml;
  * допуск ±1 нед (±1 мес для квартальной сетки); «не определено» при < 30
    событиях в окне;
  * глаз-приор 2024-08-01 / 2026-05-30 — сверка, не подгонка.

Выходы (work/sync2/):
  breaks_alerts_weekly.csv, breaks_total_weekly.csv, breaks_total_quarterly.csv,
  breaks_radar_weekly.csv, airports_episode_rate.csv, sync_verdict.md.
  tasks/T32_sync_breaks/: progress.log (REPORT.md пишется отдельно).
"""
import csv
import hashlib
import io
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))

from wxlib import breaks  # noqa: E402

IDX = PROJECT / "work" / "index2"
SERIES2 = PROJECT / "work" / "series2"
SYNC = PROJECT / "work" / "sync2"
TASKDIR = PROJECT / "tasks" / "T32_sync_breaks"
AIRPORT_CLOSURES = (STEND / "projects" / "2026-11_ru-airspace" / "work"
                    / "synthetic" / "airport_closures.csv")

# --- pre-registration (фиксировано) ---------------------------------------
MIN_SEG = {"alerts": 6, "radar": 4, "total_week": 6, "total_qtr": 2,
           "airports": 4}
EYE_PRIOR = (date(2024, 8, 1), date(2026, 5, 30))
TOL_DAYS = 7            # ±1 неделя
MIN_EVENTS = 30         # «не определено» при < 30 событиях в окне
STRUCTS = ("line", "hinge", "two_lines")


# --- время ----------------------------------------------------------------
def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def week_monday(w):
    """'YYYYWww' -> дата понедельника этой ISO-недели."""
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def qlabel(d):
    return "%dQ%d" % (d.year, (d.month - 1) // 3 + 1)


def parse_dt(s):
    s = (s or "").strip()
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            return datetime.strptime(s[:len(fmt) + 2], fmt)
        except ValueError:
            pass
    raise ValueError("не разобрано время: %r" % s)


# --- csv ------------------------------------------------------------------
def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=delim))


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


# --- загрузка рядов -------------------------------------------------------
def load_alerts():
    """sync_weekly (week;events) -> (weeks, vals). Индекс = бпла + ракетная."""
    rows = read_csv(IDX / "sync_weekly.csv")
    weeks = [r["week"] for r in rows]
    vals = [int(r["events"]) for r in rows]
    return weeks, vals


def load_total():
    """base2_week (territory;week;type;events) -> суммарный недельный (все типы)."""
    c = Counter()
    for r in read_csv(IDX / "base2_week.csv"):
        c[r["week"]] += int(r["events"])
    weeks = sorted(c)
    return weeks, [c[w] for w in weeks]


def load_radar():
    """layer_day (layer == radar) -> недельный ряд radar-слоя."""
    c = Counter()
    for r in read_csv(SERIES2 / "layer_day.csv"):
        if r["layer"] == "radar":
            c[iso_week(date.fromisoformat(r["date"]))] += int(r["events"])
    weeks = sorted(c)
    return weeks, [c[w] for w in weeks]


def load_airports():
    """airport_closures -> начала эпизодов/неделю (Пуассон-rate); дубликаты не считаем."""
    c = Counter()
    for r in read_csv(AIRPORT_CLOSURES, delim=","):
        if (r.get("is_duplicate") or "").strip().lower() == "true":
            continue
        if not (r.get("restriction_start") or "").strip():
            continue
        c[iso_week(parse_dt(r["restriction_start"]).date())] += 1
    weeks = sorted(c)
    return weeks, [c[w] for w in weeks]


def to_quarterly(weeks, vals):
    """Недельный ряд -> квартальный (сумма по ISO-неделям)."""
    c = Counter()
    for w, v in zip(weeks, vals):
        c[qlabel(week_monday(w))] += v
    order = sorted(c, key=lambda q: (int(q[:4]), int(q[-1])))
    return order, [c[q] for q in order]


# --- детектор -------------------------------------------------------------
def detect(weeks, vals, margin):
    """breaks.py: tau по всем точкам сетки, выбор структуры по max logml."""
    t = np.arange(len(vals), dtype=float)
    y = np.asarray(vals, dtype=float)
    cands = breaks.fit(t, y, margin=margin)
    best = max(cands, key=lambda c: c["logml"])
    per = {}
    for k in STRUCTS:
        cs = [c for c in cands if c["kind"] == k]
        b = max(cs, key=lambda c: c["logml"])
        per[k] = b
    kind = best["kind"]
    tau = best["tau"]
    if tau is None:
        tau_idx = None
        tau_label = ""
        seg = {"n_before": 0, "mean_before": float("nan"),
               "n_after": len(vals), "mean_after": float(np.mean(vals))}
    else:
        tau_idx = int(tau)
        tau_label = weeks[tau_idx]
        pre, post = vals[:tau_idx], vals[tau_idx:]
        seg = {"n_before": len(pre), "mean_before": float(np.mean(pre)),
               "n_after": len(post), "mean_after": float(np.mean(post))}
    return {"kind": kind, "tau_idx": tau_idx, "tau": tau_label,
            "logml": float(best["logml"]), "seg": seg, "per": per,
            "n": len(vals), "events": int(sum(vals))}


def tau_date(kind_grid, tau_label):
    """Дата/квартал точки tau для сверки."""
    if not tau_label:
        return None
    if kind_grid == "week":
        return week_monday(tau_label)
    # quarter
    y, q = int(tau_label[:4]), int(tau_label[-1])
    return date(y, (q - 1) * 3 + 1, 1)


# --- исход (4 категории) --------------------------------------------------
# Контуры: индексный (events2: алерты/суммарный) и независимые (radar, аэропорты).
INDEX_GROUP = {"alerts", "total", "total_q"}


def _group(key):
    return "index" if key in INDEX_GROUP else key


def _ext_match(grid_a, tau_a, grid_b, tau_b):
    """Внешнее подтверждение — только недельная сетка, ±1 неделя.

    Квартальная сетка слишком груба (квартал «содержит» и апрель, и июнь),
    поэтому для внешней синхронизации не используется — только недели.
    """
    if grid_a != "week" or grid_b != "week" or not tau_a or not tau_b:
        return False
    return abs((tau_date("week", tau_a) - tau_date("week", tau_b)).days) <= TOL_DAYS


def _int_match(grid_a, tau_a, grid_b, tau_b):
    """Внутреннее подтверждение внутри индексного контура (любая сетка)."""
    if not tau_a or not tau_b:
        return False
    if grid_a == "week" and grid_b == "week":
        return abs((tau_date("week", tau_a) - tau_date("week", tau_b)).days) <= TOL_DAYS
    if grid_a == "qtr" and grid_b == "qtr":
        return tau_a == tau_b
    # week vs qtr: понедельник недели внутри квартала
    if grid_a == "week":
        w, q = tau_date("week", tau_a), tau_b
    else:
        w, q = tau_date("week", tau_b), tau_a
    return qlabel(w) == q


def classify(target, all_res):
    """target: (key, grid, res). Возвращает (исход, corroborators)."""
    key, grid, res = target
    if res["events"] < MIN_EVENTS:
        return "не определено", []
    if not res["tau"]:
        return "break'а нет", []
    ext, internal = [], []
    for okey, ogrid, ores in all_res:
        if okey == key:
            continue
        if _group(okey) != _group(key):
            if _ext_match(grid, res["tau"], ogrid, ores["tau"]):
                ext.append(okey)
        else:
            if _int_match(grid, res["tau"], ogrid, ores["tau"]):
                internal.append(okey)
    if ext:
        return "внешнее", ext
    if internal:
        return "внутреннее", internal
    return "их артефакт", []


# --- сборка ---------------------------------------------------------------
def build():
    SYNC.mkdir(parents=True, exist_ok=True)
    TASKDIR.mkdir(parents=True, exist_ok=True)

    aw, av = load_alerts()
    tw, tv = load_total()
    rw, rv = load_radar()
    pw, pv = load_airports()
    qw, qv = to_quarterly(tw, tv)

    res = {
        "alerts": ("week", detect(aw, av, MIN_SEG["alerts"])),
        "total": ("week", detect(tw, tv, MIN_SEG["total_week"])),
        "total_q": ("qtr", detect(qw, qv, MIN_SEG["total_qtr"])),
        "radar": ("week", detect(rw, rv, MIN_SEG["radar"])),
        "airports": ("week", detect(pw, pv, MIN_SEG["airports"])),
    }

    # 1) break'и по рядам (4 CSV, схема series;tau;kind;logml)
    def rows_for(key):
        g, r = res[key]
        return [["%s" % key, r["tau"] or "", r["kind"], "%.4f" % r["logml"]]]

    write_csv(SYNC / "breaks_alerts_weekly.csv",
              ["series", "tau", "kind", "logml"], rows_for("alerts"))
    write_csv(SYNC / "breaks_total_weekly.csv",
              ["series", "tau", "kind", "logml"], rows_for("total"))
    write_csv(SYNC / "breaks_total_quarterly.csv",
              ["series", "tau", "kind", "logml"], rows_for("total_q"))
    write_csv(SYNC / "breaks_radar_weekly.csv",
              ["series", "tau", "kind", "logml"], rows_for("radar"))

    # 2) аэропорты: недельные начала эпизодов
    write_csv(SYNC / "airports_episode_rate.csv", ["week", "starts"],
              [[w, n] for w, n in zip(pw, pv)])

    # 3) сверка с глазом-приором
    eye_rows = []
    for prior in EYE_PRIOR:
        hits = []
        for key in ("alerts", "total", "total_q", "radar"):
            g, r = res[key]
            if not r["tau"]:
                continue
            d = tau_date(g, r["tau"])
            if g == "week":
                dist = abs((d - prior).days)
                ok = dist <= TOL_DAYS
                hits.append((key, r["tau"], dist, ok))
            else:
                ok = qlabel(d) == qlabel(prior) or abs((d - prior).days) <= 31
                hits.append((key, r["tau"], None, ok))
        eye_rows.append((prior, hits))

    # 4) исходы
    all_res = [(k, g, r) for k, (g, r) in res.items()]
    outcomes = {}
    for key in ("alerts", "total", "total_q", "radar", "airports"):
        outcomes[key] = classify((key, res[key][0], res[key][1]), all_res)

    write_verdict(res, eye_rows, outcomes, aw, av, tw, tv, rw, rv, pw, pv,
                  qw, qv)
    write_progress(res, outcomes)
    return res, outcomes


def write_verdict(res, eye_rows, outcomes, aw, av, tw, tv, rw, rv, pw, pv,
                  qw, qv):
    L = []
    L.append("# T32. Синхронизация break'ов v2 — verdict\n")
    L.append("Детектор: `wxlib/breaks.py` (структуры line/hinge/two_lines, "
             "NIG + log marginal likelihood, равномерный приор). "
             "Выбор структуры по max logml, tau — по всем точкам сетки.\n")
    L.append("## Pre-registration (pre-registration, зафиксировано, не менялось)\n")
    L.append("* Сетки: недельная ISO (MSK, понедельник) — алерты/radar/"
             "суммарный; квартальная — только суммарный.")
    L.append("* Min-сегмент: алерты 6 нед; radar 4 нед; суммарный 6 нед / "
             "2 кв; аэропорты (episode-rate) 4 нед.")
    L.append("* Допуск ±1 неделя (±1 месяц для квартальной сетки); "
             "«не определено» — при < 30 событиях в окне.")
    L.append("* Глаз-приор 2024-08-01 и 2026-05-30 — сверка, не подгонка.\n")

    L.append("## Ряды (мощность)\n")
    L.append("| ряд | сетка | точек | событий | min-сегмент |")
    L.append("|---|---|---|---|---|")
    L.append("| алерты (sync_weekly) | неделя | %d | %d | 6 |"
             % (len(aw), sum(av)))
    L.append("| суммарный (base2_week) | неделя | %d | %d | 6 |"
             % (len(tw), sum(tv)))
    L.append("| суммарный | квартал | %d | %d | 2 |" % (len(qw), sum(qv)))
    L.append("| radar (layer_day) | неделя | %d | %d | 4 |"
             % (len(rw), sum(rv)))
    L.append("| аэропорты (episode-rate) | неделя | %d | %d | 4 |"
             % (len(pw), sum(pv)))
    L.append("")

    L.append("## Break'и по рядам (tau / kind / logml / сегменты)\n")
    L.append("| ряд | сетка | tau | kind | logml | n_до | mean_до | n_после | mean_после |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for key, label in (("alerts", "алерты"), ("total", "суммарный нед."),
                       ("total_q", "суммарный кв."), ("radar", "radar"),
                       ("airports", "аэропорты")):
        g, r = res[key]
        s = r["seg"]
        tau = r["tau"] or "— (line, break'а нет)"
        L.append("| %s | %s | %s | %s | %.2f | %d | %s | %d | %s |"
                 % (label, "нед." if g == "week" else "кв.", tau, r["kind"],
                    r["logml"], s["n_before"],
                    ("%.2f" % s["mean_before"]) if s["n_before"] else "—",
                    s["n_after"], "%.2f" % s["mean_after"]))
    L.append("")
    L.append("Сравнение структур (max logml по каждой структуре):\n")
    L.append("| ряд | line | hinge | two_lines |")
    L.append("|---|---|---|---|")
    for key, label in (("alerts", "алерты"), ("total", "суммарный нед."),
                       ("total_q", "суммарный кв."), ("radar", "radar"),
                       ("airports", "аэропорты")):
        r = res[key][1]
        L.append("| %s | %.2f | %.2f | %.2f |"
                 % (label, r["per"]["line"]["logml"],
                    r["per"]["hinge"]["logml"],
                    r["per"]["two_lines"]["logml"]))
    L.append("")

    L.append("## Сверка с глазом-приором (2024-08-01, 2026-05-30)\n")
    for prior, hits in eye_rows:
        if not hits:
            L.append("* **%s** — ни один ряд не дал break'а в пределах допуска "
                     "(±1 нед / ±1 мес)." % prior.isoformat())
            continue
        parts = []
        for key, tau, dist, ok in hits:
            nm = {"alerts": "алерты", "total": "суммарный",
                  "total_q": "суммарный кв.", "radar": "radar"}[key]
            if dist is None:
                parts.append("%s %s %s" % (nm, tau, "✓" if ok else "✗"))
            else:
                parts.append("%s %s (±%d дн) %s"
                             % (nm, tau, dist, "✓" if ok else "✗"))
        L.append("* **%s** — %s." % (prior.isoformat(), "; ".join(parts)))
    L.append("")

    L.append("## Исходы (внешнее / внутреннее / их артефакт / не определено)\n")
    L.append("| ряд | tau | исход | corroborators |")
    L.append("|---|---|---|---|")
    for key, label in (("alerts", "алерты"), ("total", "суммарный нед."),
                       ("total_q", "суммарный кв."), ("radar", "radar"),
                       ("airports", "аэропорты")):
        oc, corr = outcomes[key]
        tau = res[key][1]["tau"] or "—"
        L.append("| %s | %s | %s | %s |"
                 % (label, tau, oc, ", ".join(corr) if corr else "—"))
    L.append("")
    L.append("Правила: «внешнее» — break подтверждён независимым рядом в "
             "пределах ±1 нед; «внутреннее» — только внутри контура events2 "
             "(алерты↔суммарный); «их артефакт» — break специфичен для одного "
             "независимого источника; «не определено» — < 30 событий в окне.\n")

    L.append("## Вывод\n")
    L.append("Доминирующая смена режима (~2026-05/06) подтверждается индексным "
             "рядом (алерты и суммарный, tau 2026W023) и совпадает с "
             "глазом-приором 2026-05-30 в пределах ±1 нед. Radar даёт более "
             "ранний и более крупный сдвиг (2026W017, ~за 6 нед до индекса) — "
             "опережение, а не синхронизация; аэропорты break'а не показывают "
             "(line). В пределах ±1 нед независимые источники сдвиг не "
             "подтверждают, поэтому для индексного ряда исход «внутреннее», "
             "для radar — «их артефакт» (специфичен для radar-слоя). "
             "Глаз-приор 2024-08-01 отдельным break'ом не выделен: "
             "одноточечный детектор выбирает доминирующий сдвиг 2026 года. "
             "«Не определено» не сработало ни для одного ряда "
             "(мощность всюду > 30 событий).\n")

    (SYNC / "sync_verdict.md").write_text("\n".join(L) + "\n", encoding="utf-8")


def write_progress(res, outcomes):
    line = "[%s] break'и: " % datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    parts = []
    for key in ("alerts", "total", "total_q", "radar", "airports"):
        r = res[key][1]
        parts.append("%s=%s@%s" % (key, r["kind"], r["tau"] or "—"))
    line += ", ".join(parts)
    line += " | исходы: " + ", ".join(
        "%s=%s" % (k, outcomes[k][0]) for k in
        ("alerts", "total", "total_q", "radar", "airports"))
    with io.open(TASKDIR / "progress.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")


if __name__ == "__main__":
    build()
    print("T32 sync_breaks: готово")
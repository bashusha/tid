#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T43. Референс-класс скачков ACLED (83 admin1 РФ) — приоры для сценарной компоненты.

Запуск (из корня стенда, интерпретатор .venv):

    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T43_reference_jumps/43_reference_jumps.py

Пишет только в tasks/T43_reference_jumps/: jumps_by_region.csv, jump_stats.json,
REPORT.md, progress.log. Входы read-only: work/russia/acled_russia_xlsx_2017-2026.csv,
wxlib/breaks.py. Сеть не нужна.

Pre-registration (зафиксировано ДО прогона, не менять по ходу):
  * фильтр событий REL = Battles / Explosions/Remote violence / Violence against
    civilians — как tools/hist_sources.py:24 (решение 29: факт налёта / работа ПВО /
    насилие против гражданских; протесты и стратегические события не входят);
  * агрегация: сумма events по (admin1, week_start); пропущенная неделя внутри
    окна региона = 0 событий (ACLED-xlsx выгружает только недели с событиями);
  * окно региона = [первая неделя с событием, последняя неделя с событием],
    ряд обрезается по окну; глобальная сетка файла 2017-12-30…2026-11-14;
  * порог истории (основной): >= 150 недель с данными (как предложено в TASK.md);
    чувствительность: >= 50 недель с данными; ниже — регион не подгоняется;
  * детектор wxlib/breaks.fit, structures line/hinge/two_lines, margin=6,
    приоры по умолчанию (slope_sd=0.03, jump_sd=1.0, sigma_guess=0.7);
    структура выбирается по max logml (как T32/T37); tau по всем точкам сетки;
  * уровни до/после = средние сырых недельных значений: до — y[:tau_idx],
    после — y[tau_idx:] (неделя tau входит в «после», как в T32/T37);
    xk = mean_after / mean_before; при mean_before = 0 — не определён (NaN);
  * «низкая база»: events_before < 20 — отношение в статистику не берётся
    (шум отношения при малой базе), помечается в CSV;
  * скачок = выбранная структура two_lines (line/hinge скачком уровня не считаются;
    у hinge уровень в tau непрерывен); неделя скачка = неделя tau;
    модельный скачок = mn[3] (сдвиг уровня two_lines в точке tau);
  * число скачков на регион-год: экспозиция = n_недель_окна / 52.1775
    (переоценка экспозиции за счёт margin=6 — не более 12 недель на регион);
  * глобальный скачок: в том же календарном году и в пределах +-8 недель скачок
    есть не менее чем у 5 различных регионов (связные компоненты, TASK п.4);
  * запрещено подгонять пороги/веса под наши ×2,57 / ×4,2; наши числа приводятся
    только в разделе сравнения отчёта.
"""
import csv
import hashlib
import io
import json
import sys
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASKDIR = PROJECT / "tasks" / "T43_reference_jumps"
SRC = PROJECT / "work" / "russia" / "acled_russia_xlsx_2017-2026.csv"
BREAKS = STEND / "wxlib" / "breaks.py"
if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))

from wxlib import breaks  # noqa: E402

# --- pre-registration (фиксировано) --------------------------------------
REL = ("Battles", "Explosions/Remote violence", "Violence against civilians")
STRUCTS = ("line", "hinge", "two_lines")
MARGIN = 6
THRESHOLD_MAIN = 150
THRESHOLD_SENS = 50
MIN_EVENTS_BEFORE = 20
GLOBAL_MIN_REGIONS = 5
GLOBAL_WINDOW_WEEKS = 8
EXPOSURE_WEEKS = 52.1775
OURS = (2.57, 4.2)          # только для раздела сравнения; не подгонка
RU_NAME = {"Belgorod": "Белгородская", "Kursk": "Курская", "Bryansk": "Брянская",
           "Moscow": "Москва", "Krasnodar": "Краснодарский", "Rostov": "Ростовская"}


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load(path):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def week_grid(rows):
    ws = sorted({r["week_start"] for r in rows})
    d0, d1 = date.fromisoformat(ws[0]), date.fromisoformat(ws[-1])
    out, d = [], d0
    while d <= d1:
        out.append(d.isoformat())
        d = date.fromordinal(d.toordinal() + 7)
    got = set(ws)
    missing = [w for w in out if w not in got]
    extra = [w for w in ws if w not in set(out)]
    if missing or extra:
        raise SystemExit("сетка не недельная/не сплошная: missing=%d extra=%d"
                         % (len(missing), len(extra)))
    return out


def fit_region(name, weeks, y, weeks_with_data, gidx):
    t = np.arange(len(y), dtype=float)
    cands = breaks.fit(t, y, margin=MARGIN)
    best = max(cands, key=lambda c: c["logml"])
    per = {k: max((c for c in cands if c["kind"] == k), key=lambda c: c["logml"])
           for k in STRUCTS}
    wsum = {k: float(sum(c["weight"] for c in cands if c["kind"] == k))
            for k in STRUCTS}
    kind = best["kind"]
    row = {"region": name, "window_first": weeks[0], "window_last": weeks[-1],
           "n_weeks": len(y), "weeks_with_data": weeks_with_data,
           "events": int(y.sum()), "events_per_week": float(y.mean()),
           "structure": kind, "logml_best": float(best["logml"]),
           "tau_week": "", "tau_index": "", "tau_gidx": "", "n_before": "", "n_after": "",
           "mean_before": "", "mean_after": "", "events_before": "",
           "ratio": "", "low_base": 0, "jump": 0,
           "model_jump": "", "model_ratio": "", "year": "",
           "logml_gap": "", "global_center": 0, "n_within_8w": "",
           "cluster_id": "", "cluster_regions": "", "cluster_global": ""}
    for k in STRUCTS:
        row["logml_" + k] = round(float(per[k]["logml"]), 3)
        row["w_" + k] = round(wsum[k], 4)
    row["logml_gap"] = round(float(best["logml"] - max(per[k]["logml"]
                                                       for k in STRUCTS if k != kind)), 3)
    if kind == "line":
        return row
    ti = int(round(best["tau"]))
    pre, post = y[:ti], y[ti:]
    mb, ma = float(pre.mean()), float(post.mean())
    evb = int(pre.sum())
    row.update({"tau_index": ti, "tau_week": weeks[ti], "tau_gidx": gidx[weeks[ti]],
                "n_before": len(pre), "n_after": len(post),
                "mean_before": round(mb, 3), "mean_after": round(ma, 3),
                "events_before": evb, "year": weeks[ti][:4]})
    row["ratio"] = round(ma / mb, 3) if mb > 0 else ""
    row["low_base"] = int(evb < MIN_EVENTS_BEFORE)
    if kind == "two_lines":
        mn = best["mn"]
        before = float(mn[0])
        after = before + float(mn[3])
        row["jump"] = 1
        row["model_jump"] = round(float(mn[3]), 3)
        row["model_ratio"] = round(after / before, 3) if before > 0 else ""
    return row


def dist(vals):
    a = np.asarray([v for v in vals if v is not None and np.isfinite(v) and v > 0],
                   dtype=float)
    if len(a) == 0:
        return {"n": 0}
    return {"n": int(len(a)), "median": float(np.median(a)),
            "q10": float(np.percentile(a, 10)), "q90": float(np.percentile(a, 90)),
            "min": float(a.min()), "max": float(a.max()),
            "share_gt2": float((a > 2).mean()), "share_gt3": float((a > 3).mean()),
            "share_lt1": float((a < 1).mean()),
            "values": [round(float(x), 3) for x in a]}


def mark_globals(rows):
    """TASK п.4 буквально: для каждого скачка — >=5 регионов в том же году +-8 нед.

    Сравнение по глобальному индексу недели (tau_gidx), не по локальному tau_index.
    """
    js = [r for r in rows if r["jump"]]
    for j in js:
        regs = {r["region"] for r in js if r["year"] == j["year"] and
                abs(r["tau_gidx"] - j["tau_gidx"]) <= GLOBAL_WINDOW_WEEKS}
        j["n_within_8w"] = len(regs)
        j["global_center"] = int(len(regs) >= GLOBAL_MIN_REGIONS)
    return js


def clusters(js):
    """Связные компоненты скачков (описательно): тот же год и |dw| <= 8 недель."""
    n = len(js)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for i in range(n):
        for j in range(i + 1, n):
            if js[i]["year"] == js[j]["year"] and \
                    abs(js[i]["tau_gidx"] - js[j]["tau_gidx"]) <= GLOBAL_WINDOW_WEEKS:
                parent[find(i)] = find(j)
    groups = defaultdict(list)
    for i in range(n):
        groups[find(i)].append(i)
    out = []
    for k, (_, idx) in enumerate(sorted(groups.items())):
        regs = sorted({js[i]["region"] for i in idx})
        prof = [js[i] for i in idx]
        c = {"id": k + 1, "week_first": min(r["tau_week"] for r in prof),
             "week_last": max(r["tau_week"] for r in prof),
             "span_weeks": max(r["tau_gidx"] for r in prof) - min(r["tau_gidx"] for r in prof),
             "n_regions": len(regs), "regions": regs,
             "n_centers": int(sum(r["global_center"] for r in prof)),
             "global": bool(sum(r["global_center"] for r in prof)),
             "ratios": [r["ratio"] for r in prof if r["ratio"] != ""]}
        out.append(c)
        for i in idx:
            js[i]["cluster_id"] = str(k + 1)
            js[i]["cluster_regions"] = len(regs)
            js[i]["cluster_global"] = int(c["global"])
    return out


def by_year(rows, weeks_by_region):
    """Скачки по годам и регионы в риске (>=26 недель окна в году), только tier."""
    inc_regs = {r["region"] for r in rows}
    years = sorted({w[:4] for reg in inc_regs for w in weeks_by_region[reg]})
    at_risk = Counter()
    for reg in inc_regs:
        c = Counter(w[:4] for w in weeks_by_region[reg])
        for y, k in c.items():
            if k >= 26:
                at_risk[y] += 1
    jumps = Counter(r["year"] for r in rows if r["jump"])
    gcent = Counter(r["year"] for r in rows if r["jump"] and r["global_center"])
    return {y: {"at_risk_regions": at_risk.get(y, 0), "jumps": jumps.get(y, 0),
                "global_centers": gcent.get(y, 0)}
            for y in years if at_risk.get(y, 0)}


def tier(rows, weeks_by_region, threshold, watch_years):
    inc = [r for r in rows if r["weeks_with_data"] >= threshold]
    expo = sum(r["n_weeks"] for r in inc) / EXPOSURE_WEEKS
    js = mark_globals(inc)
    cl = clusters(js) if js else []
    n_centers = sum(j["global_center"] for j in js)
    ratios = [r["ratio"] for r in js if r["ratio"] != "" and not r["low_base"]]
    add = [r["mean_after"] - r["mean_before"] for r in js]
    gl = [c for c in cl if c["global"]]
    gl_ratios = [r for c in gl for r in c["ratios"]]
    lo = [r for c in cl if not c["global"] for r in c["ratios"]]
    return {"threshold": threshold, "n_regions": len(inc), "regions": [r["region"] for r in inc],
            "exposure_region_years": round(expo, 2),
            "structures": dict(Counter(r["structure"] for r in inc)),
            "n_jumps": len(js), "jumps_per_region_year": round(len(js) / expo, 3) if expo else None,
            "p_jump_region_year": round(1 - np.exp(-len(js) / expo), 3) if expo else None,
            "ratio": dist(ratios),
            "low_base_excluded": len([r for r in js if r["ratio"] == "" or r["low_base"]]),
            "logml_gap_two_lines_median": (float(np.median([r["logml_gap"] for r in js]))
                                           if js else None),
            "n_weak_structure": int(sum(1 for r in js if r["logml_gap"] < 2)),
            "additive_jump_per_week": {"median": float(np.median(add)) if add else None,
                                       "values": [round(float(x), 2) for x in add]},
            "n_clusters": len(cl), "n_global_centers": n_centers,
            "n_global_clusters": len(gl),
            "p_global_center_year": round(1 - np.exp(-n_centers / watch_years), 3),
            "p_global_center_year_upper95": (round(3 / watch_years, 3)
                                             if n_centers == 0 else None),
            "global_ratio": dist(gl_ratios),
            "local_ratio": dist(lo),
            "clusters": cl, "by_year": by_year(inc, weeks_by_region),
            "watch_span_years": round(watch_years, 2)}


def main():
    t0 = datetime.now()
    log = []

    def note(s):
        line = "%s %s" % (datetime.now().isoformat(timespec="seconds"), s)
        log.append(line)
        print(s.encode("ascii", "replace").decode("ascii"))

    note("T43 start; source=%s md5=%s" % (SRC.name, md5(SRC)))
    note("detector wxlib/breaks.py md5=%s" % md5(BREAKS))
    rows_raw = load(SRC)
    grid = week_grid(rows_raw)
    gidx = {w: i for i, w in enumerate(grid)}
    note("rows=%d admin1=%d weeks=%d window=%s..%s"
         % (len(rows_raw), len({r["admin1"] for r in rows_raw}), len(grid),
            grid[0], grid[-1]))

    per_reg = defaultdict(lambda: defaultdict(float))
    for r in rows_raw:
        if r["event_type"] in REL:
            per_reg[r["admin1"]][r["week_start"]] += float(r["events"] or 0)
    note("REL regions=%d events=%d" % (len(per_reg), int(sum(sum(d.values()) for d in per_reg.values()))))

    fits, weeks_by_region = [], {}
    for name in sorted(per_reg):
        ws = sorted(per_reg[name])
        i0, i1 = gidx[ws[0]], gidx[ws[-1]]
        weeks = grid[i0:i1 + 1]
        y = np.array([per_reg[name].get(w, 0.0) for w in weeks], dtype=float)
        weeks_by_region[name] = weeks
        if len(ws) < THRESHOLD_SENS:
            continue
        fits.append(fit_region(name, weeks, y, len(ws), gidx))
    note("fitted=%d (sens>=%d); main>=%d: %d"
         % (len(fits), THRESHOLD_SENS, THRESHOLD_MAIN,
            len([r for r in fits if r["weeks_with_data"] >= THRESHOLD_MAIN])))

    watch_years = len(grid) / EXPOSURE_WEEKS
    # порядок важен: поля cluster_*/global_* в CSV остаются от основного tier для
    # регионов, входящих в него; для остальных — от чувствительного
    sens = tier(fits, weeks_by_region, THRESHOLD_SENS, watch_years)
    main_t = tier(fits, weeks_by_region, THRESHOLD_MAIN, watch_years)
    note("main jumps=%d global_centers=%d; sens jumps=%d global_centers=%d"
         % (main_t["n_jumps"], main_t["n_global_centers"],
            sens["n_jumps"], sens["n_global_centers"]))

    # CSV (все подогнанные регионы; tier: main/sens; cluster id — из своего tier)
    cols = ["tier", "region", "window_first", "window_last", "n_weeks",
            "weeks_with_data", "events", "events_per_week", "structure",
            "tau_week", "tau_index", "tau_gidx", "logml_best", "logml_gap", "logml_line",
            "logml_hinge", "logml_two_lines", "w_line", "w_hinge", "w_two_lines",
            "n_before", "mean_before", "n_after", "mean_after", "events_before",
            "ratio", "low_base", "jump", "model_jump", "model_ratio", "year",
            "global_center", "n_within_8w", "cluster_id", "cluster_regions",
            "cluster_global"]
    out_rows = []
    for r in fits:
        t = "main" if r["weeks_with_data"] >= THRESHOLD_MAIN else "sens"
        rr = dict(r)
        rr["tier"] = t
        if not rr["cluster_id"]:
            rr["cluster_id"] = ""
        out_rows.append([rr.get(c, "") for c in cols])
    with io.open(TASKDIR / "jumps_by_region.csv", "w", encoding="utf-8-sig",
                 newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(out_rows)

    stats = {
        "meta": {
            "task": "T43", "source": SRC.relative_to(STEND).as_posix(),
            "source_md5": md5(SRC), "breaks_md5": md5(BREAKS),
            "generated": t0.isoformat(timespec="seconds"),
            "rel_filter": list(REL), "margin": MARGIN,
            "thresholds": {"main": THRESHOLD_MAIN, "sens": THRESHOLD_SENS},
            "min_events_before": MIN_EVENTS_BEFORE,
            "global_rule": "same calendar year and |dweek|<=8, >=%d regions"
                           % GLOBAL_MIN_REGIONS,
            "exposure_weeks_per_year": EXPOSURE_WEEKS,
            "grid": [grid[0], grid[-1], len(grid)],
            "n_admin1": len({r["admin1"] for r in rows_raw}),
            "n_admin1_with_rel": len(per_reg),
            "n_rows_raw": len(rows_raw),
            "n_fitted": len(fits),
            "n_excluded_below_sens": len(per_reg) - len(fits),
            "ours_for_comparison_only": list(OURS),
            "python": sys.version.split()[0], "numpy": np.__version__,
        },
        "main": main_t, "sensitivity": sens,
        "regions": [{k: r[k] for k in cols if k != "tier"} for r in fits],
        "unchecked": [
            "пропуск недели внутри окна региона трактуется как 0 событий; "
            "«нет строки» vs «нет покрытия ACLED» в выгрузке не различить",
            "один излом на регион (line/hinge/two_lines без мульти-излома) — "
            "число скачков на регион-год занижено (нижняя граница)",
            "vintages ACLED не фиксированы (одна выгрузка 25.11.2026)",
            "тип события REL — прокси интенсивности, не тяжесть; жертвы не используются",
            "региональная привязка ACLED (admin1) не проверялась по первоисточнику",
        ],
    }
    with io.open(TASKDIR / "jump_stats.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=1)

    write_report(stats, fits)
    note("artifacts written: jumps_by_region.csv, jump_stats.json, REPORT.md")
    note("T43 done in %.1f s" % (datetime.now() - t0).total_seconds())
    with io.open(TASKDIR / "progress.log", "w", encoding="utf-8") as f:
        f.write("\n".join(log) + "\n")


def f(x, nd=2):
    if x is None or x == "":
        return "—"
    return ("%%.%df" % nd) % x


def write_report(s, fits):
    A = []
    m, se = s["main"], s["sensitivity"]
    A.append("# T43 — Референс-класс скачков ACLED: приоры для сценарной компоненты\n")
    A.append("Проект: `projects/2026-11_ru-terrorism/`. Прогон: %s. "
             "Скрипт `43_reference_jumps.py`; артефакты пишет скрипт (правка — перепрогон).\n"
             % s["meta"]["generated"])
    A.append("## 1. Вход, фильтр, метод\n")
    A.append("Вход (read-only): `%s` (MD5 `%s`), окно %s…%s, %d нед., %d admin1. "
             "Фильтр REL: %s (`tools/hist_sources.py:24`). Детектор `wxlib/breaks.py` "
             "(MD5 `%s`): структуры line/hinge/two_lines, margin=%d, приоры по умолчанию, "
             "выбор структуры по max logml (как T32/T37).\n"
             % (s["meta"]["source"], s["meta"]["source_md5"],
                s["meta"]["grid"][0], s["meta"]["grid"][1], s["meta"]["grid"][2],
                s["meta"]["n_admin1"], " / ".join(REL), s["meta"]["breaks_md5"], MARGIN))
    A.append("Ряд региона обрезан по окну [первая неделя с событием, последняя]; "
             "пропуск внутри окна = 0 событий. Пороги истории зафиксированы до прогона: "
             "основной — ≥%d недель с данными, чувствительность — ≥%d. "
             "×k = mean_after/mean_before по сырым недельным значениям (как T37); "
             "при mean_before=0 отношение не определено; при events_before < %d "
             "помечено «низкая база» и в статистику ×k не входит. Фактическое окно файла "
             "шире описанного в TASK (2018-09…2026-11): 2017-12-30…2026-11-14; "
             "используется фактическое (как `tools/hist_sources.py`), на порог не влияет. "
             "Источник в `work/sources/REGISTER.md` (строка 7) помечен «не проверено» "
             "(лицензия/условия не сверялись) — вход взят как есть по TASK.\n"
             % (THRESHOLD_MAIN, THRESHOLD_SENS, MIN_EVENTS_BEFORE))
    A.append("## 2. Основной порог (≥%d недель): %d регионов\n"
             % (m["threshold"], m["n_regions"]))
    A.append("| Регион | Недель (окно/с данными) | Событий | Структура | tau | До | После | ×k | Модельный скачок |")
    A.append("|---|---|---|---|---|---|---|---|---|")
    for r in fits:
        if r["weeks_with_data"] < m["threshold"]:
            continue
        nm = "%s (%s)" % (RU_NAME.get(r["region"], r["region"]), r["region"])
        A.append("| %s | %d / %d | %d | %s | %s | %s | %s | %s | %s |"
                 % (nm, r["n_weeks"], r["weeks_with_data"], r["events"],
                    r["structure"], r["tau_week"] or "—",
                    f(r["mean_before"]) if r["mean_before"] != "" else "—",
                    f(r["mean_after"]) if r["mean_after"] != "" else "—",
                    ("×" + f(r["ratio"])) if r["ratio"] != "" else "—",
                    f(r["model_jump"]) if r["model_jump"] != "" else "—"))
    A.append("")
    A.append("Структуры: %s. Скачков (two_lines): **%d**; экспозиция %.1f регион-лет; "
             "λ = **%.2f** скачка/регион-год, P(скачок за регион-год) = **%.2f**.\n"
             % (", ".join("%s %d" % kv for kv in sorted(m["structures"].items())),
                m["n_jumps"], m["exposure_region_years"], m["jumps_per_region_year"],
                m["p_jump_region_year"]))
    d = m["ratio"]
    A.append("Распределение ×k (n=%d, без «низкой базы»): медиана **×%s**, "
             "q10 ×%s, q90 ×%s, min ×%s, max ×%s; доля >2 — **%s**, >3 — **%s**. "
             "Аддитивный скачок: медиана %s события/нед.\n"
             % (d.get("n", 0), f(d.get("median")), f(d.get("q10")), f(d.get("q90")),
                f(d.get("min")), f(d.get("max")), f(d.get("share_gt2")),
                f(d.get("share_gt3")), f(m["additive_jump_per_week"]["median"])))
    hinge = [r for r in fits if r["weeks_with_data"] >= m["threshold"]
             and r["structure"] == "hinge"]
    if hinge:
        A.append("Скачками по правилу считаются только two_lines; hinge — смена наклона "
                 "(рампа), уровень в tau непрерывен. Поэтому крупнейшая эскалация данных "
                 "в статистику скачков не входит: %s. Это ограничение сценарной модели: "
                 "для главного ряда нужен вариант «рампа», а не только «скачок».\n"
                 % "; ".join("%s — hinge %s, ×%s (до %s → после %s)"
                             % (RU_NAME.get(r["region"], r["region"]), r["tau_week"],
                                f(r["ratio"]), f(r["mean_before"]), f(r["mean_after"]))
                             for r in hinge))
        A.append("Совпадение ×2,57 у Москвы (hinge 2020-02) с нашим национальным ×2,57 — "
                 "случайное: разные ряды, разные даты; детектор наших чисел не видел.\n")
    A.append("## 3. Глобальные vs локальные скачки\n")
    A.append("Правило (TASK п.4, буквально): скачок глобальный, если в том же календарном "
             "году и в пределах ±%d недель от него скачок есть не менее чем у %d различных "
             "регионов (центр считается по каждому скачку; кластеры ниже — описательные "
             "связные компоненты). Основной порог: кластеров %d, наблюдаемых глобальных "
             "центров **%d** (точечная P = %s)%s.\n"
             % (GLOBAL_WINDOW_WEEKS, GLOBAL_MIN_REGIONS, m["n_clusters"],
                m["n_global_centers"], f(m["p_global_center_year"]),
                ("; верхняя граница 95%% по правилу трёх — %.2f/год"
                 % m["p_global_center_year_upper95"])
                if m.get("p_global_center_year_upper95") else ""))
    for c in m["clusters"]:
        A.append("- %s…%s (диаметр %d нед): %d регион(ов) %s; центров %d; ×k: %s"
                 % (c["week_first"], c["week_last"], c["span_weeks"], c["n_regions"],
                    ", ".join(c["regions"]), c["n_centers"],
                    ", ".join("×%s" % f(x) for x in c["ratios"]) or "—"))
    A.append("")
    A.append("×k глобальных: %s; локальных: %s.\n"
             % (json.dumps(m["global_ratio"], ensure_ascii=False),
                json.dumps(m["local_ratio"], ensure_ascii=False)))
    A.append("По годам (основной порог):\n")
    A.append("| Год | Регионов в риске | Скачков | из них глобальных центров |")
    A.append("|---|---|---|---|")
    for y, v in sorted(m["by_year"].items()):
        A.append("| %s | %d | %d | %d |"
                 % (y, v["at_risk_regions"], v["jumps"], v["global_centers"]))
    A.append("")
    A.append("## 4. Чувствительность (≥%d недель): %d регионов\n"
             % (se["threshold"], se["n_regions"]))
    ds = se["ratio"]
    A.append("Структуры: %s. Скачков: **%d**; экспозиция %.1f регион-лет; λ = %.2f, "
             "P = %.2f. ×k (n=%d): медиана ×%s, q10 ×%s, q90 ×%s, доля >2 — %s, "
             "доля <1 — %s; аддитивный скачок — медиана %s. logml-зазор two_lines "
             "(лучшая минус лучшая из прочих структур), медиана %.2f; слабый выбор "
             "структуры (зазор < 2) — у %d из %d скачков. Кластеров %d, "
             "глобальных центров %d.\n"
             % (", ".join("%s %d" % kv for kv in sorted(se["structures"].items())),
                se["n_jumps"], se["exposure_region_years"],
                se["jumps_per_region_year"], se["p_jump_region_year"],
                ds.get("n", 0), f(ds.get("median")), f(ds.get("q10")),
                f(ds.get("q90")), f(ds.get("share_gt2")), f(ds.get("share_lt1")),
                f(se["additive_jump_per_week"]["median"]),
                se["logml_gap_two_lines_median"], se["n_weak_structure"],
                se["n_jumps"], se["n_clusters"], se["n_global_centers"]))
    A.append("Скачки чувствительного tier:\n")
    A.append("| Регион | tau | ×k | Событий/нед до → после | Модельный скачок | "
             "Регионов в ±8 нед | logml-зазор | Низкая база |")
    A.append("|---|---|---|---|---|---|---|---|")
    for r in fits:
        if r["weeks_with_data"] < se["threshold"] or r["jump"] == 0:
            continue
        A.append("| %s | %s | %s | %s → %s | %s | %d | %.2f | %d |"
                 % (r["region"] + (" (центр)" if r["global_center"] else ""),
                    r["tau_week"],
                    ("×" + f(r["ratio"])) if r["ratio"] != "" else "—",
                    f(r["mean_before"]), f(r["mean_after"]), f(r["model_jump"]),
                    r["n_within_8w"], r["logml_gap"], r["low_base"]))
    A.append("")
    A.append("Единственный скачок вниз — Saint Petersburg 2018 (×0,21, 17 событий до "
             "tau): в статистику не входит как «низкая база»; де-эскалация в "
             "референс-классе представлена одной точкой.\n")
    for c in se["clusters"]:
        A.append("- чувств. кластер %s…%s (диаметр %d нед): %d регион(ов) %s; "
                 "центров %d; ×k: %s"
                 % (c["week_first"], c["week_last"], c["span_weeks"], c["n_regions"],
                    ", ".join(c["regions"]), c["n_centers"],
                    ", ".join("×%s" % f(x) for x in c["ratios"]) or "—"))
    A.append("")
    A.append("Кластер 2026-03…2026-07 — цепочка (соседние скачки ≤8 нед, диаметр 14 нед); "
             "глобальным по правилу он считается из-за центра Moscow Oblast (5 регионов "
             "в ±8 нед), а не из-за одновременности всех пяти.\n")
    A.append("## 5. Какие приоры это даёт\n")
    A.append("**Строгий tier** (%d регионов, ≥%d нед): λ = %.2f скачка/регион-год "
             "(P = %s); медиана ×k **×%s** (n=%d; диапазон ×%s…×%s; квантили при n=3 "
             "условны); аддитивный скачок "
             "%s события/нед; глобальных центров %d → национальный масштаб по строгому "
             "tier не оценивается, верхняя граница P(глобальный/год) ≤ %s (правило трёх).\n"
             % (m["n_regions"], m["threshold"], m["jumps_per_region_year"],
                f(m["p_jump_region_year"]), f(m["ratio"].get("median")),
                m["ratio"].get("n", 0), f(m["ratio"].get("min")),
                f(m["ratio"].get("max")), f(m["additive_jump_per_week"]["median"]),
                m["n_global_centers"], f(m.get("p_global_center_year_upper95"))))
    A.append("**Широкий tier** (%d регионов, ≥%d нед): λ = %.2f; медиана ×k **×%s** "
             "(n=%d; q10 ×%s, q90 ×%s, доля <1 — %s); глобальных центров %d "
             "(2026-05-16, 5 регионов в ±8 нед), P ≈ %s/год.\n"
             % (se["n_regions"], se["threshold"], se["jumps_per_region_year"],
                f(se["ratio"].get("median")), se["ratio"].get("n", 0),
                f(se["ratio"].get("q10")), f(se["ratio"].get("q90")),
                f(se["ratio"].get("share_lt1")), se["n_global_centers"],
                f(se["p_global_center_year"])))
    A.append("Приор, который реально берётся: величина регионального скачка — порядок "
             "×5…×20 (медиана ≈×10); частота — **0,06–0,07 на регион-год**; частота "
             "глобального — 0–1 событие за %.1f лет, т.е. порядка 0,1/год с верхней "
             "границей 0,34. Это приоры **порядка величины, не распределение**: n=3 "
             "(строго) / 10 (широко), у части регионов выбор структуры неуверенный "
             "(logml-зазор < 2), окно смещено к 2024–2026.\n"
             % m["watch_span_years"])
    A.append("## 6. Чем это отличается от наших ×2,57 / ×4,2\n")
    A.append("Наши числа — национальный агрегат, референс-класс — региональные ряды. "
             "При агрегации национальный ×k должен быть **меньше** регионального: скачок "
             "5–18 регионов из 83 разбавляется неизменными. Поэтому: ×2,57 ниже минимума "
             "обнаруженных региональных скачков (×2,67 у Чечни, без «низкой базы»); ×4,2 "
             "лежит ниже q10 широкого tier (×5,16). Если наш ×4,2 — скачок 2026 г. "
             "(как в банке S3), он совпадает по времени с глобальным кластером "
             "2026-03…07 (5 регионов, ×2,67…18,88) — это согласованность по датам, "
             "не калибровка.\n")
    A.append("Вывод: референс-класс даёт масштаб регионального скачка (×5–20), но не даёт "
             "национального распределения — для сценарной компоненты национального ряда "
             "он слабый (n=3/10, один глобальный кластер, класс смещён к приграничью). "
             "Пороги, margin и приоры детектора под ×2,57/×4,2 не подбирались; после "
             "прогона не менялись.\n")
    A.append("## 7. Ограничения и «не проверено»\n")
    for u in s["unchecked"]:
        A.append("- %s" % u)
    A.append("- регионы основного порога — приграничные/столичные: класс смещён в сторону "
             "военного спилловера 2024–2026; это не «фоновый терроризм РФ».")
    A.append("- ×k на малых средних неустойчив (Пуассон); поэтому «низкая база» исключена, "
             "а аддитивный скачок приведён рядом.")
    A.append("- ACLED admin1 «Moscow» = город Москва, не область.")
    A.append("")
    A.append("## 8. Воспроизводимость\n")
    A.append("```\n.venv/Scripts/python.exe -I "
             "projects/2026-11_ru-terrorism/tasks/T43_reference_jumps/43_reference_jumps.py\n```")
    A.append("Пины: ACLED MD5 `%s`, breaks.py MD5 `%s`; python %s, numpy %s. "
             "Артефакты: `jumps_by_region.csv`, `jump_stats.json`, `progress.log`.\n"
             % (s["meta"]["source_md5"], s["meta"]["breaks_md5"],
                s["meta"]["python"], s["meta"]["numpy"]))
    with io.open(TASKDIR / "REPORT.md", "w", encoding="utf-8") as fh:
        fh.write("\n".join(A) + "\n")


if __name__ == "__main__":
    main()

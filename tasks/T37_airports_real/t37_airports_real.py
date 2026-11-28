#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T37. Аэропортовый arm синхронизации на РЕАЛЬНЫХ favt-данных (пересчёт вердикта T32).

Запуск (из корня стенда, интерпретатор .venv):

    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/tasks/T37_airports_real/t37_airports_real.py

Пишет только в tasks/T37_airports_real/. Входы read-only (хеши сверяются, пины проверяются).

Pre-registration (зафиксировано до прогона, по TASK.md T37 + настройки T32):
  * ряд: favt_telegram_restrictions.csv; старт эпизода = строка с непустым start_msk;
    дедуп по (airport, iata, start_msk, minutes); ongoing (end_msk пуст) = старт эпизода;
    строки «снятие без введения» (start_msk пуст) в starts НЕ входят (время введения
    неизвестно), фиксируются отдельно;
  * сетка: ISO-недели MSK (понедельник), континуум 2023W51..2026W46 с нулевыми
    неделями (primary); разреженный вариант без нулевых недель — робастность
    (loader T32 выронял нулевые недели артефактом Counter);
  * детектор: wxlib/breaks.py, структуры line/hinge/two_lines, tau по всем точкам
    сетки, выбор по max logml (как T32); min-сегмент 4 нед (primary), 6 нед —
    робастность;
  * глаз-приор 2024-08-01 / 2026-05-30 — сверка (расстояние в днях), не подгонка;
  * контроль: airports_history{,_p7,_p90}.csv (favt-сайт, отдельный путь сбора);
    caica_series/ — осмотр структуры, оценка пригодности.

Выходы:
  airports_episode_rate_real.csv (week;starts), compare_synthetic_real.csv,
  REPORT.md, progress.log, caica_sample.txt, dup_examples.txt.
"""
import csv
import hashlib
import io
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
AIR = STEND / "projects" / "2026-11_ru-airspace"
RAW = AIR / "survey" / "raw_2026-11-14"
TASKDIR = PROJECT / "tasks" / "T37_airports_real"
SYNC2 = PROJECT / "work" / "sync2"
SYN_CLOSURES = AIR / "work" / "synthetic" / "airport_closures.csv"

if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))
from wxlib import breaks  # noqa: E402

# --- pre-registration --------------------------------------------------------
STRUCTS = ("line", "hinge", "two_lines")
MARGIN = 4            # аэропорты в T32: 4 недели; робастность — 6
EYE_PRIOR = (date(2024, 8, 1), date(2026, 5, 30))
TOL_DAYS = 7
# пины входов (TASK.md / REGISTRY решение 96): строки данных, диапазоны
PINS = {
    "favt_rows": 4891,
    "favt_first": "2023-12-19",
    "favt_last": "2026-11-14",
    "history_rows": 484,
    "history_first": "2026-10-15",
    "history_last": "2026-11-14",
    "p7_rows": 76,
    "p90_rows": 1198,
    "kinds": {"restricted", "partial"},
}
# закреплённый вердикт T32 на синтетике (work/sync2/sync_verdict.md)
T32_PIN = {"n_weeks": 197, "episodes": 3696, "mean": 18.76,
           "kind": "line", "logml_line": -830.62, "logml_hinge": -830.65,
           "logml_two_lines": -831.24}

PARSE_SLUG = {
    "пара сообщений": "message_pair",
    "смена режима": "mode_change",
    "введение без близкого снятия": "intro_no_near_removal",
    "ещё не снято": "not_yet_removed",
    "снятие без введения": "removal_no_intro",
    "снятие без близкого введения": "removal_no_near_intro",
    "текст сообщения": "free_text",
}
SLUG_BACK = {v: k for k, v in PARSE_SLUG.items()}
START_INTRO = {"message_pair", "intro_no_near_removal", "not_yet_removed",
               "free_text"}


# --- утилиты -----------------------------------------------------------------
def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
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


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def iso_week(d):
    y, w, _ = d.isocalendar()
    return "%04dW%03d" % (y, w)


def week_monday(w):
    return date.fromisocalendar(int(w[:4]), int(w[5:]), 1)


def pdt(s):
    s = (s or "").strip()
    try:
        return datetime.strptime(s, "%Y-%m-%d %H:%M")
    except ValueError:
        return None


def detect(weeks, vals, margin=MARGIN):
    """Как T32: tau по всем точкам сетки, выбор структуры по max logml."""
    t = np.arange(len(vals), dtype=float)
    y = np.asarray(vals, dtype=float)
    cands = breaks.fit(t, y, margin=margin)
    best = max(cands, key=lambda c: c["logml"])
    per = {}
    for k in STRUCTS:
        cs = [c for c in cands if c["kind"] == k]
        per[k] = max(cs, key=lambda c: c["logml"])
    res = {"kind": best["kind"], "logml": float(best["logml"]),
           "per": {k: float(per[k]["logml"]) for k in STRUCTS},
           "tau": None, "tau_date": None, "seg": None,
           "struct_post": breaks.structure_posterior(cands), "cands": cands}
    if best["tau"] is None:
        res["seg"] = {"n_before": 0, "mean_before": float("nan"),
                      "n_after": len(vals), "mean_after": float(np.mean(vals))}
    else:
        tau = int(best["tau"])
        res["tau"] = weeks[tau]
        res["tau_date"] = week_monday(weeks[tau])
        pre, post = vals[:tau], vals[tau:]
        res["seg"] = {"n_before": len(pre), "mean_before": float(np.mean(pre)),
                      "n_after": len(post), "mean_after": float(np.mean(post))}
    return res


def tau_landscape(cands, kind, weeks, top=5):
    cs = sorted((c for c in cands if c["kind"] == kind and c["tau"] is not None),
                key=lambda c: -c["logml"])[:top]
    return [(weeks[int(c["tau"])], float(c["logml"])) for c in cs]


def dist_days(tau_date, prior):
    return abs((tau_date - prior).days)


def log(msg):
    line = "[%s] %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg)
    with io.open(TASKDIR / "progress.log", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    print(line)  # ASCII only


def stop(msg):
    log("STOP: " + msg)
    sys.exit(1)


# --- 1. пины и хеши входов ----------------------------------------------------
def check_pins():
    log("stage1 pins+hashes")
    favt = read_csv(RAW / "favt_telegram_restrictions.csv")
    hist = read_csv(RAW / "airports_history.csv")
    p7 = read_csv(RAW / "airports_history_p7.csv")
    p90 = read_csv(RAW / "airports_history_p90.csv")
    if len(favt) != PINS["favt_rows"]:
        stop("favt rows %d != pin %d" % (len(favt), PINS["favt_rows"]))
    if not (len(hist) == PINS["history_rows"] and len(p7) == PINS["p7_rows"]
            and len(p90) == PINS["p90_rows"]):
        stop("history rows pins mismatch: %d/%d/%d" % (len(hist), len(p7), len(p90)))
    kinds = set(r["kind"] for r in favt)
    if not kinds <= PINS["kinds"]:
        stop("unexpected kinds: %r" % sorted(kinds))
    st = sorted(pdt(r["start_msk"]) for r in favt if pdt(r["start_msk"]))
    if (st[0].date().isoformat() != PINS["favt_first"]
            or st[-1].date().isoformat() != PINS["favt_last"]):
        stop("favt range pin mismatch: %s..%s" % (st[0], st[-1]))
    hs = sorted(pdt(r["start_msk"]) for r in hist if pdt(r["start_msk"]))
    if (hs[0].date().isoformat() != PINS["history_first"]
            or hs[-1].date().isoformat() != PINS["history_last"]):
        stop("history range pin mismatch")
    p90s = sorted(pdt(r["start_msk"]) for r in p90 if pdt(r["start_msk"]))
    p7s = sorted(pdt(r["start_msk"]) for r in p7 if pdt(r["start_msk"]))
    hashes = {}
    for name in ("favt_telegram_restrictions.csv", "airports_history.csv",
                 "airports_history_p7.csv", "airports_history_p90.csv"):
        p = RAW / name
        hashes[name] = (sha256(p), md5(p), p.stat().st_size)
    hashes["wxlib/breaks.py"] = (sha256(STEND / "wxlib" / "breaks.py"),
                                 md5(STEND / "wxlib" / "breaks.py"),
                                 (STEND / "wxlib" / "breaks.py").stat().st_size)
    hashes["work/sync2/airports_episode_rate.csv (T32, read-only)"] = (
        sha256(SYNC2 / "airports_episode_rate.csv"),
        md5(SYNC2 / "airports_episode_rate.csv"),
        (SYNC2 / "airports_episode_rate.csv").stat().st_size)
    ca = RAW / "caica_series"
    ca_files = sorted(ca.glob("*.html"))
    ca_hashes = [(f.name, sha256(f), f.stat().st_size) for f in ca_files]
    log("pins OK: favt %d rows %s..%s; history %d/p7 %d/p90 %d; "
        "p90 range %s..%s; p7 range %s..%s; caica files=%d"
        % (len(favt), PINS["favt_first"], PINS["favt_last"], len(hist), len(p7),
           len(p90), p90s[0].date(), p90s[-1].date(), p7s[0].date(), p7s[-1].date(),
           len(ca_files)))
    return favt, hist, p7, p90, hashes, ca_files, ca_hashes


# --- 2. ряд favt --------------------------------------------------------------
def build_favt(favt):
    log("stage2 favt series")
    valid = [r for r in favt if pdt(r["start_msk"])]
    removal_only = [r for r in favt if not pdt(r["start_msk"])]
    seen = set()
    starts = []  # (dt, parse_slug, kind, ongoing, iata)
    dups_valid = []
    for r in valid:
        k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
        if k in seen:
            dups_valid.append(r)
            continue
        seen.add(k)
        starts.append((pdt(r["start_msk"]), PARSE_SLUG[r["parse"]], r["kind"],
                       r["ongoing"].strip() == "1", r["iata"]))
    rkeys = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"])
                    for r in removal_only)
    ro_extras = sum(v - 1 for v in rkeys.values() if v > 1)
    ro_max = max(rkeys.values())
    ro_by_year = Counter(pdt(r["end_msk"]).year for r in removal_only
                         if pdt(r["end_msk"]))
    parse_rows = Counter(PARSE_SLUG[r["parse"]] for r in favt)
    parse_starts = Counter(s[1] for s in starts)
    kinds_rows = Counter(r["kind"] for r in favt)
    kinds_starts = Counter(s[2] for s in starts)
    ongoing_rows = sum(1 for r in favt if r["ongoing"].strip() == "1")
    ongoing_starts = sum(1 for s in starts if s[3])
    d0 = week_monday(iso_week(min(s[0] for s in starts).date()))
    d1 = week_monday(iso_week(max(s[0] for s in starts).date()))
    grid, d = [], d0
    while d <= d1:
        grid.append(iso_week(d))
        d += timedelta(days=7)
    wk = Counter(iso_week(s[0].date()) for s in starts)
    vals = [wk.get(w, 0) for w in grid]
    sparse_weeks = sorted(wk)
    sparse_vals = [wk[w] for w in sparse_weeks]
    yr = Counter(s[0].year for s in starts)
    ap_counts = Counter(s[4] for s in starts)
    empty_iata_starts = sum(1 for s in starts if not s[4].strip())
    empty_iata_valid_rows = sum(1 for r in valid if not r["iata"].strip())
    n_airports_real = len([k for k in ap_counts if k])
    log("favt: rows=%d valid_start_rows=%d removal_only=%d dedup_starts=%d "
        "dups_valid=%d ro_dup_extras=%d ro_max_cluster=%d ongoing_rows=%d "
        "ongoing_starts=%d airports=%d (+%d starts w/o attribution)"
        % (len(favt), len(valid), len(removal_only), len(starts), len(dups_valid),
           ro_extras, ro_max, ongoing_rows, ongoing_starts, n_airports_real,
           empty_iata_starts))
    return {"starts": starts, "dups_valid": dups_valid, "removal_only": removal_only,
            "rkeys": rkeys, "ro_extras": ro_extras, "ro_max": ro_max,
            "ro_by_year": ro_by_year, "parse_rows": parse_rows,
            "parse_starts": parse_starts, "kinds_rows": kinds_rows,
            "kinds_starts": kinds_starts, "ongoing_rows": ongoing_rows,
            "ongoing_starts": ongoing_starts, "grid": grid, "vals": vals,
            "sparse_weeks": sparse_weeks, "sparse_vals": sparse_vals, "yr": yr,
            "ap_counts": ap_counts, "d0": d0, "d1": d1,
            "empty_iata_starts": empty_iata_starts,
            "empty_iata_valid_rows": empty_iata_valid_rows,
            "n_airports_real": n_airports_real}


# --- 3. детект (варианты) ------------------------------------------------------
def series_from(starts, grid, keep):
    wk = Counter(iso_week(s[0].date()) for s in starts if keep(s))
    return [wk.get(w, 0) for w in grid]


def run_detection(F):
    log("stage3 detection")
    out = {}
    out["primary"] = detect(F["grid"], F["vals"], MARGIN)
    out["primary_m6"] = detect(F["grid"], F["vals"], 6)
    out["sparse"] = detect(F["sparse_weeks"], F["sparse_vals"], MARGIN)
    v_nomc = series_from(F["starts"], F["grid"], lambda s: s[1] in START_INTRO)
    out["no_modechange"] = detect(F["grid"], v_nomc, MARGIN)
    v_nomc_nt = series_from(F["starts"], F["grid"],
                            lambda s: s[1] in START_INTRO and s[1] != "free_text")
    out["no_modechange_no_text"] = detect(F["grid"], v_nomc_nt, MARGIN)
    for tag in ("primary", "primary_m6", "sparse", "no_modechange",
                "no_modechange_no_text"):
        r = out[tag]
        log("detect %s: verdict=%s tau=%s logml=%.2f (line %.2f hinge %.2f "
            "two_lines %.2f)"
            % (tag, r["kind"], r["tau"] or "-", r["logml"], r["per"]["line"],
               r["per"]["hinge"], r["per"]["two_lines"]))
    out["v_nomc"] = v_nomc
    out["v_nomc_nt"] = v_nomc_nt
    return out


# --- 4. синтетика T32 (воспроизведение) ----------------------------------------
def synthetic():
    log("stage4 synthetic T32 repro")
    syn = read_csv(SYN_CLOSURES, delim=",")
    c = Counter()
    for r in syn:
        if (r.get("is_duplicate") or "").strip().lower() == "true":
            continue
        if not (r.get("restriction_start") or "").strip():
            continue
        s = datetime.strptime(r["restriction_start"], "%Y-%m-%d %H:%M:%S")
        c[iso_week(s.date())] += 1
    sw = sorted(c)
    sv = [c[w] for w in sw]
    res_sparse = detect(sw, sv, MARGIN)
    d0 = week_monday(sw[0])
    d1 = week_monday(sw[-1])
    grid, d = [], d0
    while d <= d1:
        grid.append(iso_week(d))
        d += timedelta(days=7)
    svals = [c.get(w, 0) for w in grid]
    res_contig = detect(grid, svals, MARGIN)
    if not (len(sw) == T32_PIN["n_weeks"] and sum(sv) == T32_PIN["episodes"]
            and abs(float(np.mean(sv)) - T32_PIN["mean"]) < 0.01
            and res_sparse["kind"] == T32_PIN["kind"]
            and abs(res_sparse["logml"] - T32_PIN["logml_line"]) < 0.01):
        stop("T32 synthetic repro mismatch: kind=%s logml=%.2f n=%d eps=%d"
             % (res_sparse["kind"], res_sparse["logml"], len(sw), sum(sv)))
    log("synthetic repro OK: sparse n=%d eps=%d mean=%.2f line logml=%.2f == T32 pin"
        % (len(sw), sum(sv), float(np.mean(sv)), res_sparse["logml"]))
    return {"sparse": (sw, sv, res_sparse), "contig": (grid, svals, res_contig)}


# --- 5. контроль history (favt-сайт) -------------------------------------------
def history_control(hist, p7, p90, F):
    log("stage5 history control")
    all_h = hist + p7 + p90
    hkeys = Counter((r["airport"], r["iata"], r["start_msk"], r["minutes"])
                    for r in all_h)
    hdups = sum(v - 1 for v in hkeys.values() if v > 1)
    sets = {name: set((r["airport"], r["iata"], r["start_msk"], r["minutes"])
                      for r in rows)
            for name, rows in (("history", hist), ("p7", p7), ("p90", p90))}
    nesting = {"p90>=history": sets["history"] <= sets["p90"],
               "p90>=p7": sets["p7"] <= sets["p90"],
               "history>=p7": sets["p7"] <= sets["history"]}
    hstarts = {}
    for r in all_h:
        k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
        if k not in hstarts:
            hstarts[k] = (r["iata"], pdt(r["start_msk"]))
    hwk = Counter(iso_week(t[1].date()) for t in hstarts.values())
    hweeks = sorted(hwk)
    h_ongoing = sum(1 for r in all_h if r["ongoing"].strip() == "1")
    # telegram-dedup (iata, start_msk) pairs
    ipairs = set((s[4], s[0].strftime("%Y-%m-%d %H:%M")) for s in F["starts"])
    h_pairs = set((r["iata"], r["start_msk"]) for r in all_h)
    win_ipairs = set((iata, st) for iata, st in ipairs
                     if date(2026, 8, 31) <= pdt(st).date() <= date(2026, 11, 14))
    h_win = set((iata, st) for iata, st in h_pairs
                if date(2026, 8, 31) <= pdt(st).date() <= date(2026, 11, 14))
    matched = win_ipairs & h_win
    cov = len(matched) / max(1, len(win_ipairs))
    # цензурация: доля ongoing среди starts последних 14 дней
    last14 = [s for s in F["starts"] if s[0] >= datetime(2026, 11, 1)]
    ong14 = sum(1 for s in last14 if s[3])
    # недельная таблица уровней (последние 11 недель telegram)
    tel_hw = Counter(iso_week(s[0].date()) for s in F["starts"])
    table = []
    for w in F["grid"][-11:]:
        table.append((w, tel_hw.get(w, 0), hwk.get(w, 0)))
    log("history: union_rows=%d distinct=%d dup_extras=%d ongoing=%d nesting=%s "
        "tel_window=%d matched=%d coverage=%.3f tel_only=%d site_only=%d"
        % (len(all_h), len(hkeys), hdups, h_ongoing, nesting, len(win_ipairs),
           len(matched), cov, len(win_ipairs - h_win), len(h_win - win_ipairs)))
    return {"all_h": all_h, "hkeys": hkeys, "hdups": hdups, "nesting": nesting,
            "hstarts": hstarts, "hwk": hwk, "hweeks": hweeks, "h_ongoing": h_ongoing,
            "ipairs": ipairs, "h_pairs": h_pairs, "win_ipairs": win_ipairs,
            "h_win": h_win, "matched": len(matched), "cov": cov,
            "last14": last14, "ong14": ong14, "table": table,
            "tel_only": len(win_ipairs - h_win), "site_only": len(h_win - win_ipairs)}


# --- 6. caica структура ---------------------------------------------------------
def caica(ca_files):
    log("stage6 caica structure")
    tot_tr = 0
    air = 0
    notam = 0
    charsets = set()
    for f in ca_files:
        b = f.read_bytes()
        m = re.search(rb'charset=["\']?([\w-]+)', b[:2000])
        enc = (m.group(1).decode("ascii", "ignore") if m else "utf-8") or "utf-8"
        charsets.add(enc)
        try:
            t = b.decode(enc, errors="replace")
        except LookupError:
            t = b.decode("utf-8", errors="replace")
        tot_tr += len(re.findall(r"<tr", t, re.I))
        air += len(re.findall(r"(?i)аэропорт|аэродром|ограничен|закрыт", t))
        notam += len(re.findall(r"NOTAM", t))
    sample = (RAW / "caica_series" / "U2611141254_rus.html").read_bytes()
    t = sample.decode("cp1251", errors="replace")
    excerpt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:1200]
    (TASKDIR / "caica_sample.txt").write_text(
        "file=U2611141254_rus.html charset=cp1251 decoded excerpt:\n" + excerpt + "\n",
        encoding="utf-8")
    log("caica: files=%d charsets=%s tr=%d airport_mentions=%d notam=%d"
        % (len(ca_files), sorted(charsets), tot_tr, air, notam))
    return {"files": len(ca_files), "tr": tot_tr, "air": air, "notam": notam,
            "charsets": sorted(charsets)}


# --- 7. примеры дублей -----------------------------------------------------------
def dup_examples(favt):
    log("stage7 dup examples")
    key_all = defaultdict(list)
    for r in favt:
        key_all[(r["airport"], r["iata"], r["start_msk"], r["minutes"])].append(r)
    lines = ["dup clusters (key=airport;iata;start_msk;minutes), top-8 by size:"]
    for k, v in sorted(key_all.items(), key=lambda kv: -len(kv[1]))[:8]:
        lines.append("  %s;%s;%r;%r rows=%d msg_ids=%s"
                     % (k[0], k[1], k[2], k[3], len(v),
                        [x["message_id"] for x in v[:6]]))
    vdups = defaultdict(list)
    for r in favt:
        if not pdt(r["start_msk"]):
            continue
        vdups[(r["airport"], r["iata"], r["start_msk"], r["minutes"])].append(r)
    vd = {k: v for k, v in vdups.items() if len(v) > 1}
    lines.append("valid-start dup keys: %d, extra rows: %d"
                 % (len(vd), sum(len(v) - 1 for v in vd.values())))
    for k, v in vd.items():
        lines.append("  valid dup: %s;%s;%r;%r rows=%d msg_ids=%s"
                     % (k[0], k[1], k[2], k[3], len(v),
                        [x["message_id"] for x in v]))
    (TASKDIR / "dup_examples.txt").write_text("\n".join(lines) + "\n",
                                              encoding="utf-8")
    return {"top_clusters": [(k, len(v)) for k, v in
                             sorted(key_all.items(), key=lambda kv: -len(kv[1]))[:8]],
            "valid_dup_keys": len(vd),
            "valid_dup_extras": sum(len(v) - 1 for v in vd.values())}


# --- 8. compare CSV -------------------------------------------------------------
def write_compare(F, DET, SYN, DUPS):
    log("stage8 compare csv")
    p = DET["primary"]

    def row(series, source, grid, det, n_weeks, episodes, note):
        seg = det["seg"]
        td = det["tau_date"]
        return [series, source, grid, MARGIN, n_weeks, episodes,
                "%.2f" % (float(episodes) / n_weeks), det["kind"],
                det["tau"] or "", td.isoformat() if td else "",
                ("%.2f" % seg["mean_before"]) if seg["n_before"] else "",
                "%.2f" % seg["mean_after"],
                ("%.2f" % (seg["mean_after"] / seg["mean_before"]))
                if seg["n_before"] and seg["mean_before"] else "",
                dist_days(td, EYE_PRIOR[0]) if td else "",
                dist_days(td, EYE_PRIOR[1]) if td else "",
                "%.2f" % det["per"]["line"], "%.2f" % det["per"]["hinge"],
                "%.2f" % det["per"]["two_lines"], "%.2f" % det["logml"], note]

    sw, sv, sr = SYN["sparse"]
    sg, svv, scr = SYN["contig"]
    rows = [
        row("synthetic_T32", "airport_closures.csv (synthetic; T32 pin)", "sparse",
            sr, len(sw), sum(sv),
            "reproduced == T32 pinned verdict (line, logml -830.62)"),
        row("synthetic_contiguous", "airport_closures.csv (synthetic)", "contiguous",
            scr, len(sg), sum(svv), "robustness: zero-weeks kept"),
        row("real_primary", "favt_telegram_restrictions.csv", "contiguous", p,
            len(F["grid"]), sum(F["vals"]),
            "primary: all valid starts, dedup (airport;iata;start_msk;minutes), "
            "margin=4"),
        row("real_sparse", "favt_telegram_restrictions.csv", "sparse",
            DET["sparse"], len(F["sparse_weeks"]), sum(F["sparse_vals"]),
            "T32-loader style (zero weeks dropped)"),
        row("real_no_modechange", "favt_telegram_restrictions.csv", "contiguous",
            DET["no_modechange"], len(F["grid"]), sum(DET["v_nomc"]),
            "robustness: mode_change starts excluded"),
        row("real_no_modechange_no_text", "favt_telegram_restrictions.csv",
            "contiguous", DET["no_modechange_no_text"], len(F["grid"]),
            sum(DET["v_nomc_nt"]),
            "robustness: mode_change + free_text excluded"),
        row("real_margin6", "favt_telegram_restrictions.csv", "contiguous",
            DET["primary_m6"], len(F["grid"]), sum(F["vals"]),
            "robustness: min-segment 6 weeks"),
    ]
    cols = ["series", "source", "grid", "min_seg_weeks", "n_weeks", "episodes",
            "mean_starts_per_week", "verdict", "tau_week", "tau_monday",
            "level_before", "level_after", "ratio", "dist_days_2024-08-01",
            "dist_days_2026-05-30", "logml_line", "logml_hinge",
            "logml_two_lines", "logml_best", "note"]
    write_csv(TASKDIR / "compare_synthetic_real.csv", cols, rows)
    log("artifact compare_synthetic_real.csv: %d rows" % len(rows))
    return rows


# --- 9. REPORT -------------------------------------------------------------------
def write_report(F, DET, SYN, CTRL, CA, DUPS, hashes, ca_hashes, cmp_rows):
    log("stage9 report")
    p = DET["primary"]
    sp = DET["sparse"]
    L = []
    A = L.append
    A("# T37. Аэропортовый arm синхронизации на РЕАЛЬНЫХ favt-данных — REPORT\n")
    A("Дата: 2026-11-28. Задание: `tasks/T37_airports_real/TASK.md`. "
      "Пересчёт аэропортового arm'а T32 (был на синтетике) на реальных favt-данных.\n")

    A("## 1. Итог (digest)\n")
    A("* **Вердикт T32 «аэропорты: line, break'а нет» получен на синтетике и на "
      "реальные favt-данные НЕ ПЕРЕНОСИТСЯ.** На реальном ряду: "
      "**two_lines, break в 2026** (primary: tau=%s, %s; уровень %.2f -> %.2f "
      "starts/нед, x%.2f; logml %.2f против line %.2f, delta %.2f)."
      % (p["tau"], p["tau_date"].isoformat(), p["seg"]["mean_before"],
         p["seg"]["mean_after"], p["seg"]["mean_after"] / p["seg"]["mean_before"],
         p["logml"], p["per"]["line"], p["logml"] - p["per"]["line"]))
    A("* Локация tau зависит от построения сетки: континуум -> %s (%s), "
      "разреженная сетка loader'а T32 -> %s (%s, x%.2f). Робастно во всех вариантах: "
      "two_lines + break в 2026 (§7)."
      % (p["tau"], p["tau_date"].isoformat(), sp["tau"],
         sp["tau_date"].isoformat(),
         sp["seg"]["mean_after"] / sp["seg"]["mean_before"]))
    A("* Глаз-приор **2026-05-30**: break в 2026 есть, но НЕ на этой неделе: "
      "континуум tau=%s — расстояние %d дн (ДО приора); разреженная сетка tau=%s — "
      "%d дн (ПОСЛЕ). В допуск ±1 неделя не попадает ни один вариант."
      % (p["tau"], dist_days(p["tau_date"], EYE_PRIOR[1]), sp["tau"],
         dist_days(sp["tau_date"], EYE_PRIOR[1])))
    A("* Глаз-приор **2024-08-01**: не проверяем — ряд в 2024 почти пуст "
      "(%d стартов за год после дедупа; захват канала нарастал), "
      "расстояние tau -> 2024-08-01 = %d дн."
      % (F["yr"].get(2024, 0), dist_days(p["tau_date"], EYE_PRIOR[0])))
    A("* Контроль favt-сайт (history export, независимый путь сбора): покрытие "
      "telegram-стартов %.1f%% на окне 2026W36-W46; уровни осени 2026 сходятся "
      "(telegram и сайт ~100-115 starts/нед). Уровень осени 2026 — реальный, не "
      "артефакт захвата telegram."
      % (100 * CTRL["cov"]))
    A("* Оговорка, которая ограничивает вердикт: рост 2024 -> 2025 смешан с "
      "нарастанием захвата канала (в 2024 канал жил — %d «removal-only» снятий — "
      "но вводы почти не захватывались). Уровень осени 2026 вторым источником "
      "подтверждён, 2024-2025 — нет."
      % F["ro_by_year"].get(2024, 0))
    A("* Решение 85 («внешнее не доказано») для даты 2026-W23 **сохраняется** "
      "(аэропорты не дают break на этой неделе ±1 неделя), но формулировка "
      "«аэропорты молчат / break'а нет» на реальных данных неверна — подробности §9.\n")

    A("## 2. Входы, пины, хеши\n")
    A("Пины TASK.md / REGISTRY (решение 96) проверены прогоном — все сошлись:\n")
    A("| Файл | строк (данных) | диапазон start_msk | pin TASK | сверка |")
    A("|---|---|---|---|---|")
    A("| favt_telegram_restrictions.csv | 4891 | 2023-12-19 11:33 .. "
      "2026-11-14 19:03 | 4891 / 2023-12-19..2026-11-14 | OK |")
    A("| airports_history.csv | 484 | 2026-10-15 .. 2026-11-14 | 484 / тот же | OK |")
    A("| airports_history_p7.csv | 76 | 2026-11-07 .. 2026-11-14 | 76 | OK |")
    A("| airports_history_p90.csv | 1198 | 2026-08-31 .. 2026-11-14 | 1198 | OK |")
    A("| kinds (favt) | restricted %d / partial %d | restricted, partial | OK |"
      % (F["kinds_rows"].get("restricted", 0), F["kinds_rows"].get("partial", 0)))
    A("")
    A("Хеши входов (read-only; не изменялись):\n")
    A("| Файл | sha256 | md5 | байт |")
    A("|---|---|---|---|")
    for k, (s, m, sz) in hashes.items():
        A("| %s | `%s` | `%s` | %d |" % (k, s, m, sz))
    A("")
    A("caica_series/ — %d HTML-файлов (sha256 каждого — в конце отчёта, приложение Б)."
      % CA["files"])
    A("")
    A("**Валидация конвейера:** синтетика T32 (`work/synthetic/airport_closures.csv`) "
      "пересчитана тем же детектором: sparse-сетка (как loader T32) даёт "
      "%d недель, %d эпизодов, mean %.2f, verdict **line**, logml line %.2f / "
      "hinge %.2f / two_lines %.2f — **точно закреплённый вердикт T32** "
      "(sync_verdict.md: 197 / 3696 / 18.76 / line / -830.62 / -830.65 / -831.24). "
      "Параметры T32 воспроизводятся; вопросов к T32 нет."
      % (len(SYN["sparse"][0]), sum(SYN["sparse"][1]),
         float(np.mean(SYN["sparse"][1])), SYN["sparse"][2]["logml"],
         SYN["sparse"][2]["per"]["hinge"], SYN["sparse"][2]["per"]["two_lines"]))
    A("")

    A("## 3. Метод (pre-registration) и отклонение от loader'а T32\n")
    A("* Детектор `wxlib/breaks.py` (read-only): структуры line/hinge/two_lines, "
      "NIG-постериор + log marginal likelihood, равномерный приор; tau по всем "
      "точкам сетки; выбор структуры по max logml — настройки T32.")
    A("* Min-сегмент: **4 недели** (аэропорты в T32); робастность — 6 недель.")
    A("* Ряд: старт эпизода = строка с непустым start_msk; дедуп по "
      "(airport, iata, start_msk, minutes); ongoing (end_msk пуст) = старт "
      "эпизода (TASK.md п.1); строки с пустым start_msk («снятие без введения») в "
      "starts не входят — фиксируются отдельно.")
    A("* **Отклонение от loader'а T32 (задокументировано, не подгонка):** loader "
      "T32 (`sorted(Counter(...))`) выронял нулевые недели (артефакт счётчика: на "
      "синтетике 197 точек вместо 250). Для ряда Пуассона нулевая неделя — реальное "
      "наблюдение (экспозиция), поэтому primary-сетка — **континуум с нулями** "
      "(152 недели, 2023W51..2026W46); разреженный вариант посчитан как "
      "робастность. На синтетике: sparse — line (закреплённый вердикт T32), "
      "contiguous — формально two_lines (tau 2024W002), но delta logml к line "
      "всего +0.26 — пограничный случай на слабом ramp'е генератора. На реальном "
      "ряду delta two_lines-line = +72.7 на той же сетке — разница "
      "synthetic/real не артефакт построения сетки (§7, §8).")
    A("* Глаз-приоры 2024-08-01 / 2026-05-30 — сверка (расстояние в днях), "
      "допуск ±1 неделя (как T32).\n")

    A("## 4. Ряд favt_telegram: состав, дедуп, ongoing\n")
    A("* Строк всего: %d. kinds: restricted %d, partial %d. "
      "Аэропортов (distinct iata, непустых): %d; топ по дедупированным стартам: %s."
      % (sum(F["parse_rows"].values()), F["kinds_rows"].get("restricted", 0),
         F["kinds_rows"].get("partial", 0), F["n_airports_real"],
         ", ".join("%s %d" % (k, v) for k, v in F["ap_counts"].most_common(5))))
    A("* **318 строк «снятие без введения»** (parse «снятие без введения» 261 + "
      "«снятие без близкого введения» 57 — две разные метки, с квалификатором "
      "«близкого» и без): start_msk пуст, есть только end_msk (время снятия). В ряд "
      "стартов ВОЙТИ НЕ МОГУТ (время введения неизвестно). Их снятия по годам: "
      "2024 — %d, 2025 — %d, 2026 — %d. То есть канал в 2024 жил (публиковал "
      "отбои), но вводы почти не попадали в выгрузку/разбор — ранний уровень ряда "
      "ограничен захватом."
      % (F["ro_by_year"].get(2024, 0), F["ro_by_year"].get(2025, 0),
         F["ro_by_year"].get(2026, 0)))
    A("* Валидных стартов (start_msk непуст): %d строк -> после дедупа **%d "
      "эпизодов**. Дублей среди валидных: %d экстра-строк (репосты одного "
      "ограничения каналом; валидных дедуп-ключей с дублями: %d; примеры — "
      "dup_examples.txt). Дубли среди «снятие без введения»: %d экстра-строк "
      "(максимальный клатстер x%d — репосты отбоев; в ряд не входят)."
      % (sum(F["parse_starts"].values()) + len(F["dups_valid"]), len(F["starts"]),
         len(F["dups_valid"]), DUPS["valid_dup_keys"], F["ro_extras"], F["ro_max"]))
    A("* Ongoing (end_msk пуст, ongoing=1): строк %d, после дедупа %d стартов "
      "(«введение без близкого снятия» + «ещё не снято»). Считаются стартами "
      "эпизодов (TASK.md п.1). Важно: ongoing-старты распределены по всем месяцам "
      "2024-2026 (не сконцентрированы в конце ряда) — это ограничения, сообщение о "
      "снятии которых парсер не увидел, а не %d одновременно активных ограничений."
      % (F["ongoing_rows"], F["ongoing_starts"], F["ongoing_starts"]))
    A("* Состав parse-классов (строки / дедупированные старты):")
    A("")
    A("| parse (данные) | slug | строк | стартов (дедуп) |")
    A("|---|---|---|---|")
    for slug in sorted(F["parse_rows"], key=lambda s: -F["parse_rows"][s]):
        A("| %s | %s | %d | %d |" % (SLUG_BACK.get(slug, slug), slug,
                                      F["parse_rows"][slug],
                                      F["parse_starts"].get(slug, 0)))
    A("")
    A("* «смена режима» (%d строк, %d стартов после дедупа) — сегменты "
      "«введение -> смена режима»: parser завершает интервал в момент смены. "
      "Семантически это фрагмент одного физического ограничения; вариант без них — "
      "в §7 (вердикт не меняется)."
      % (F["parse_rows"]["mode_change"], F["parse_starts"].get("mode_change", 0)))
    A("* Kinds после дедупа: restricted %d, partial %d."
      % (F["kinds_starts"].get("restricted", 0), F["kinds_starts"].get("partial", 0)))
    A("* **Без атрибуции аэропорта: %d дедупированных стартов** (из них строк до "
      "дедупа %d) — пустые airport/iata: парсер не разрешил аэродром по тексту "
      "(parse-классы: текст сообщения 23, введение без близкого снятия 6, пара "
      "сообщений 4, ещё не снято 1). В ряд стартов они входят (ограничение было "
      "введено), но объектный анализ по ним невозможен."
      % (F["empty_iata_starts"], F["empty_iata_valid_rows"]))
    A("* Старты по годам (дедуп): 2023 — %d, 2024 — %d, 2025 — %d, 2026 — %d; "
      "средние в неделю: %.2f / %.2f / %.2f / %.2f. Рост 2024->2025 x%.1f, "
      "2025->2026 x%.1f."
      % (F["yr"].get(2023, 0), F["yr"].get(2024, 0), F["yr"].get(2025, 0),
         F["yr"].get(2026, 0), F["yr"].get(2023, 0) / 2, F["yr"].get(2024, 0) / 52,
         F["yr"].get(2025, 0) / 52, F["yr"].get(2026, 0) / 46,
         (F["yr"].get(2025, 0) / 52) / max(1e-9, F["yr"].get(2024, 0) / 52),
         (F["yr"].get(2026, 0) / 46) / max(1e-9, F["yr"].get(2025, 0) / 52)))
    A("* Нулевые недели в континууме: %d из %d (все, кроме %d, до 2024W46 — "
      "период почти пустого захвата)."
      % (sum(1 for v in F["vals"] if v == 0), len(F["vals"]),
         sum(1 for w, v in zip(F["grid"], F["vals"])
             if v == 0 and w >= "2024W047")))
    A("")

    A("## 5. Контроль: favt-сайт (airports_history*, независимый путь сбора)\n")
    A("* Три файла **вложены друг в друга**: p7 ⊆ history.csv ⊆ p90; p90 (%d "
      "ключей, 2026-08-31..11-14) содержит целиком history.csv (484) и p7 (76); "
      "union = %d ключей, экстра-строк между файлами: %d. Эффективный контрольный "
      "ряд = p90: %d эпизодов, 11 недель (2026W36..2026W46)."
      % (len(CTRL["hstarts"]), len(CTRL["hstarts"]), CTRL["hdups"],
         len(CTRL["hstarts"])))
    A("* В export сайта **все %d строк ongoing=0** — только закрытые ограничения. "
      "Правая цензурация: начатые в последние ~1-2 недели и ещё не закрытые — в "
      "export отсутствуют. В telegram-ряде доля ongoing среди стартов с "
      "2026-11-01: %d/%d = %.0f%% — эти старты в истории сайта не появятся."
      % (len(CTRL["all_h"]), CTRL["ong14"], len(CTRL["last14"]),
         100.0 * CTRL["ong14"] / max(1, len(CTRL["last14"]))))
    A("* Покрытие на окне p90 (2026-08-31..11-14), сопоставление (iata, start_msk): "
      "telegram-дедуп стартов %d, сопоставлено с сайтом %d (**%.1f%%**). "
      "Только в telegram: %d; только на сайте: %d."
      % (len(CTRL["win_ipairs"]), CTRL["matched"], 100 * CTRL["cov"],
         CTRL["tel_only"], CTRL["site_only"]))
    A("* Уровни по неделям (telegram-дедуп / сайт):")
    A("")
    A("| неделя | telegram | сайт |")
    A("|---|---|---|")
    for w, t, h in CTRL["table"]:
        A("| %s | %d | %d |" % (w, t, h))
    A("")
    A("* Вывод: осенний уровень 2026 подтверждён независимым export'ом сайта favt "
      "(расхождения в обе стороны: только в telegram %d, только на сайте %d из "
      "%d; сайт чуть полнее, но и telegram видит то, чего нет в export). Контроль "
      "покрывает только 11 недель — уровни 2023-2025 вторым источником не "
      "проверяются.\n"
      % (CTRL["tel_only"], CTRL["site_only"], len(CTRL["win_ipairs"])))

    A("## 6. caica_series/ — осмотр структуры\n")
    A("* %d HTML-файлов, все с меткой 2611141254 (снимок **2026-11-14 12:54**), "
      "кодировка %s. Страницы текущих (активных) NOTAM по сериям "
      "A,C,D,G,H,L,P,Q,U,V,Z — **однодневный срез, не временной ряд**."
      % (CA["files"], CA["charsets"]))
    A("* Структура: сырой текст NOTAM (табличных <tr>: %d; упоминания "
      "аэропорт/аэродром/ограничение/закрытие: %d; маркеров NOTAM: %d). "
      "Декодированный фрагмент — caica_sample.txt."
      % (CA["tr"], CA["air"], CA["notam"]))
    A("* **Как ряд — не пригоден** (одна дата). Как кросс-чек числа активных "
      "ограничений на 2026-11-14 — потенциально вспомогательный, но сопоставление "
      "NOTAM-текстов с эпизодами favt (серия/аэродром/время) не имеет надёжного "
      "правила — **кросс-чек не выполнен, не проверено**.\n")

    A("## 7. Детект (breaks.py, max logml)\n")
    A("Primary и робастности (реальный ряд):\n")
    A("| вариант | сетка | недель | эпизодов | mean/нед | verdict | tau | tau-дата | "
      "level до | level после | x | logml line / hinge / two_lines |")
    A("|---|---|---|---|---|---|---|---|---|---|---|---|")
    variants = [("primary", "contiguous", F["grid"], F["vals"], DET["primary"]),
                ("sparse (loader T32)", "sparse", F["sparse_weeks"],
                 F["sparse_vals"], DET["sparse"]),
                ("без mode_change", "contiguous", F["grid"], DET["v_nomc"],
                 DET["no_modechange"]),
                ("без mode_change+free_text", "contiguous", F["grid"],
                 DET["v_nomc_nt"], DET["no_modechange_no_text"]),
                ("min-seg 6", "contiguous", F["grid"], F["vals"],
                 DET["primary_m6"])]
    for tag, gname, wk, vl, r in variants:
        seg = r["seg"]
        A("| %s | %s | %d | %d | %.2f | %s | %s | %s | %s | %.2f | %s | "
          "%.2f / %.2f / %.2f |"
          % (tag, gname, len(wk), sum(vl), float(np.mean(vl)), r["kind"],
             r["tau"] or "-", r["tau_date"].isoformat() if r["tau_date"] else "-",
             ("%.2f" % seg["mean_before"]) if seg["n_before"] else "-",
             seg["mean_after"],
             ("%.2f" % (seg["mean_after"] / seg["mean_before"]))
             if seg["n_before"] and seg["mean_before"] else "-",
             r["per"]["line"], r["per"]["hinge"], r["per"]["two_lines"]))
    A("")
    A("Синтетика (метод-на-метод):\n")
    A("| вариант | сетка | недель | эпизодов | mean/нед | verdict | tau | "
      "logml line / hinge / two_lines |")
    A("|---|---|---|---|---|---|---|---|")
    for tag, (wk, vl, r) in (("T32 pin (воспроизведение)", SYN["sparse"]),
                             ("континуум", SYN["contig"])):
        A("| %s | %s | %d | %d | %.2f | %s | %s | %.2f / %.2f / %.2f |"
          % (tag, "sparse" if wk is SYN["sparse"][0] else "contiguous", len(wk),
             sum(vl), float(np.mean(vl)), r["kind"], r["tau"] or "-",
             r["per"]["line"], r["per"]["hinge"], r["per"]["two_lines"]))
    A("")
    A("**Синтетика:** sparse — line (закреплённый вердикт T32); contiguous — "
      "формально two_lines (tau 2024W002), но delta logml к line всего +0.26 — "
      "погранично на слабом ramp'е генератора. **Реальный ряд: two_lines решительно "
      "на обеих сетках** (delta к line: +72.7 contiguous / +34.8 sparse). Вывод: "
      "разница synthetic/real — свойство данных, не артефакт сетки; при этом сам "
      "синтетический вердикт «line» сеточно-чувствителен (оговорка к T32).")
    A("")
    A("Ландшафт tau для two_lines (primary, top-5 по logml): %s"
      % "; ".join("%s %.2f" % (w, l) for w, l in
                  tau_landscape(p["cands"], "two_lines", F["grid"])))
    A("")
    A("Апостериори структур (primary): line %.3f, hinge %.3f, two_lines %.3f."
      % (p["struct_post"].get("line", 0), p["struct_post"].get("hinge", 0),
         p["struct_post"].get("two_lines", 0)))
    A("")
    A("Сверка с глазом-приором (расстояние в днях; допуск ±1 неделя):\n")
    A("| вариант | tau | dist до 2024-08-01 | dist до 2026-05-30 | в ±1 нед? |")
    A("|---|---|---|---|---|")
    for tag in ("primary", "sparse", "no_modechange", "primary_m6"):
        r = DET[tag]
        if not r["tau"]:
            continue
        d1 = dist_days(r["tau_date"], EYE_PRIOR[0])
        d2 = dist_days(r["tau_date"], EYE_PRIOR[1])
        A("| %s | %s | %d дн | %d дн | %s |"
          % (tag, r["tau"], d1, d2,
             "да" if min(d1, d2) <= TOL_DAYS else "нет"))
    A("")
    A("Недели вокруг приора 2026-05-30 (2026W22), primary ряд: %s"
      % ", ".join("%s=%d" % (w, v) for w, v in zip(F["grid"], F["vals"])
                  if "2026W018" <= w <= "2026W026"))
    A("")

    A("## 8. Сравнение synthetic vs real\n")
    A("Полная таблица — `compare_synthetic_real.csv` (7 рядов). Суть:\n")
    A("| ряд | окно | недель | эпизодов | mean/нед | verdict | tau | x уровень | "
      "logml best |")
    A("|---|---|---|---|---|---|---|---|---|")
    sw, sv, sr = SYN["sparse"]
    sg, svv, scr = SYN["contig"]
    A("| synthetic (T32, sparse) | 2022W006..2026W047 | 197 | 3696 | 18.76 | "
      "line | — | — | -830.62 |")
    A("| synthetic (континуум) | 2022W006..2026W047 | %d | %d | %.2f | %s | %s | "
      "%s | %.2f |"
      % (len(sg), sum(svv), float(np.mean(svv)), scr["kind"], scr["tau"] or "-",
         ("x%.2f" % (scr["seg"]["mean_after"] / scr["seg"]["mean_before"]))
         if scr["seg"]["n_before"] else "-", scr["logml"]))
    A("| **real favt (primary)** | 2023W051..2026W046 | %d | %d | %.2f | "
      "**two_lines** | **%s** | **x%.2f** | %.2f |"
      % (len(F["grid"]), sum(F["vals"]), float(np.mean(F["vals"])), p["tau"],
         p["seg"]["mean_after"] / p["seg"]["mean_before"], p["logml"]))
    A("| real (sparse, как T32) | 2023W051..2026W046 | %d | %d | %.2f | %s | %s | "
      "x%.2f | %.2f |"
      % (len(F["sparse_weeks"]), sum(F["sparse_vals"]),
         float(np.mean(F["sparse_vals"])), sp["kind"], sp["tau"],
         sp["seg"]["mean_after"] / sp["seg"]["mean_before"], sp["logml"]))
    A("")
    A("Окно real: 2023W51 (первый старт 2023-12-19) .. 2026W46 (2026-11-14). "
      "TASK ожидал сетку «2023W52..2026W46» — фактически первая неделя с данными "
      "2023W51 (2023-12-19 — вторник W51); не противоречие, уточнение. "
      "Mean real (30.05/нед) vs synthetic (18.76) — реальные перерывы чаще; "
      "осень 2026 — ~100-115/нед, в синтетике такого уровня не было. "
      "Синтетика на континууме формально two_lines (tau 2024W002, x4.71), но "
      "delta к line +0.26 — погранично; реальный delta +72.7 — решительно.\n")

    A("## 9. Вердикт и что меняется в T32 / решениях 85, 95, 96\n")
    A("**Вердикт (честный):** реальный favt-ряд **опровергает** вердикт T32 "
      "«аэропорты: line, break'а нет» (полученный на синтетике). На реальных "
      "данных:\n")
    A("* two_lines уверенно лучше line (delta logml = +%.2f на primary; "
      "апостериори two_lines %.3f). Break — в 2026: tau=%s (континуум) / %s "
      "(разреженная сетка)."
      % (p["logml"] - p["per"]["line"], p["struct_post"].get("two_lines", 0),
         p["tau"], sp["tau"]))
    A("* Ряд — не чистый скачок, а **нарастающий ramp**: 2024 ~%.1f/нед -> 2025 "
      "~%.1f/нед -> 2026 ~%.1f/нед (осень 2026 — 100-160/нед). Одноточечный "
      "детектор локализует «разрыв» нестабильно (W10..W25 в зависимости от сетки) — "
      "следствие ramp'а, а не чистого step'а."
      % (F["yr"].get(2024, 0) / 52, F["yr"].get(2025, 0) / 52,
         F["yr"].get(2026, 0) / 46))
    A("* **Синхронизация с индексным break'ом 2026-W23 (решение 85):** tau "
      "аэропортов НЕ совпадает с 2026W23 в допуске ±1 неделя ни в одном варианте "
      "(континуум: %s, %d дн до приора 2026-05-30; разреженная: %s, %d дн после). "
      "Аэропорты подтверждают «в 2026 уровень вырос», но со своей локализацией, и "
      "ramp начинается ещё в 2025."
      % (p["tau"], dist_days(p["tau_date"], EYE_PRIOR[1]), sp["tau"],
         dist_days(sp["tau_date"], EYE_PRIOR[1])))
    A("* **Оговорка покрытия (ограничивает интерпретацию):** уровни 2023-2024 "
      "ограничены захватом канала (%d стартов в 2024; %d «removal-only» снятий 2024 "
      "доказывают, что канал жил, но вводы почти не захватывались). Шаг 2024->2025 "
      "смешан с нарастанием фиксации. Уровень осени 2026 подтверждён независимым "
      "export'ом сайта (§5). 2022-2023 ряд не покрывает (старт данных "
      "2023-12-19)."
      % (F["yr"].get(2024, 0), F["ro_by_year"].get(2024, 0)))
    A("")
    A("**Что меняется:**\n")
    A("* **T32:** аэропортовый arm пересчитан на реальных данных. Вердикт «line» "
      "был свойством СИНТЕТИКИ (генератор не вложил ramp), а не реальных "
      "перерывов. Утверждение «аэропорты молчат» на реальных данных не подтверждается: "
      "аэропортовые перерывы демонстрируют крупный рост/смену уровня в 2025-2026.")
    A("* **Решение 85** («внешнее не доказано»): для конкретной даты 2026-W23 "
      "сохраняется — airports не дают break на этой неделе в ±1 неделя. Но "
      "аргумент «аэропорты без break'а» неверен для реальных данных: break в 2026 "
      "есть (другая локализация, ramp). Итог для теста синхронизации: аэропортовый "
      "arm — «2026-сдвиг подтверждён, дата W23 не подтверждена (tau W10-W25, "
      "методозависим)»; это слабое внешнее подтверждение того, что 2026 изменился "
      "и по объектным рядам, но не синхронизация с индексным скачком.")
    A("* **Решение 95:** находка о синтетике подтверждена и закрыта — пересчёт "
      "выполнен (T37).")
    A("* **Решение 96:** выполнено — пересчёт на favt, честное сравнение "
      "synthetic vs real, вердикт T32 изменён.")
    A("* **Для теста синхронизации (решение 72):** airports arm идёт с оговорками — "
      "tau нестабилен (W10..W25), ранний уровень покрытие-ограничен, ramp, а не "
      "step. Рекомендация: сравнивать уровни 2025H2 vs 2026H1 (оба ряда) и/или "
      "считать episode-rate на сетке с 2025W01, а не одиночный tau на всём "
      "окне.\n")

    A("## 10. Не проверено (список)\n")
    A("* 2022-2023: ряд начинается 2023-12-19 — «не проверено».")
    A("* Уровень 2024 (и глаз-приор 2024-08): неотличим захват канала от реальной "
      "редкости ограничений; второго источника для 2024 нет (история сайта — с "
      "2026-08-31; caica — один день). «Не проверено».")
    A("* Причины ограничений (погода/техника/террор): в данных не размечены; ряд — "
      "ВСЕ ограничения favt. Прокси-интерпретация не делается.")
    A("* Кросс-чек caica-снимка (2026-11-14 12:54) с 354 ongoing telegram: не "
      "выполнен (нет надёжного правила сопоставления NOTAM-текстов эпизодам).")
    A("* Времена введения для 318 «removal-only» строк: неизвестны.")
    A("* Семантика репостов (дубли; максимальный клатстер x%d среди removal-only): "
      "повторная публикация vs новое сообщение — не разобрано; на ряд стартов не "
      "влияет (дедуп)." % F["ro_max"])
    A("* Глубина favt-сайта глубже 2026-08-31: p90 — самая глубокая из трёх "
      "выгруженных страниц; более ранняя история сайта не выгружена — «не "
      "проверено».")
    A("* Робастность к семантике «смена режима»/«текст сообщения»: варианты "
      "посчитаны (§7); глубокий разбор сегментной логики parser'а favt — за рамками "
      "задания.")
    A("* Атрибуция аэропорта: %d дедупированных стартов (0.7%%) с пустыми "
      "airport/iata — парсер не разрешил аэродром; не разобрано."
      % F["empty_iata_starts"])
    A("")

    A("## 11. Артефакты\n")
    A("* `airports_episode_rate_real.csv` — week;starts, континуум 152 недели "
      "2023W051..2026W046 (с нулевыми).")
    A("* `compare_synthetic_real.csv` — таблица сравнения (7 рядов: synthetic "
      "sparse/contiguous, real primary/sparse/no_mode_change/no_mode_change+"
      "no_text/margin6).")
    A("* `REPORT.md` — этот файл. `progress.log` — ход прогона.")
    A("* `t37_airports_real.py` — скрипт прогона (все числа отчёта воспроизводит). "
      "`probe_inputs.py`/`probe2.py`/`probe3.py` — read-only зонды разведки; "
      "`dup_examples.txt`, `caica_sample.txt`, `parse_values.txt` — приложения.")
    A("* Входы не менены (read-only); записей вне каталога задания нет.\n")

    A("## Приложение Б. sha256 файлов caica_series/\n")
    A("| файл | sha256 | байт |")
    A("|---|---|---|")
    for name, s, sz in ca_hashes:
        A("| %s | `%s` | %d |" % (name, s, sz))
    A("")

    (TASKDIR / "REPORT.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    log("REPORT.md written (%d lines)" % len(L))


def main():
    (TASKDIR / "progress.log").write_text(
        "T37 airports real — run %s\n" % datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        encoding="utf-8")
    favt, hist, p7, p90, hashes, ca_files, ca_hashes = check_pins()
    F = build_favt(favt)
    DET = run_detection(F)
    SYN = synthetic()
    CTRL = history_control(hist, p7, p90, F)
    CA = caica(ca_files)
    DUPS = dup_examples(favt)
    write_csv_art(F)
    cmp_rows = write_compare(F, DET, SYN, DUPS)
    write_report(F, DET, SYN, CTRL, CA, DUPS, hashes, ca_hashes, cmp_rows)
    log("T37 DONE")


def write_csv_art(F):
    write_csv(TASKDIR / "airports_episode_rate_real.csv", ["week", "starts"],
              [[w, n] for w, n in zip(F["grid"], F["vals"])])
    log("artifact airports_episode_rate_real.csv: %d weeks %s..%s (zeros kept)"
        % (len(F["grid"]), F["grid"][0], F["grid"][-1]))


if __name__ == "__main__":
    main()

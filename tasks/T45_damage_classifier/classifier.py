"""T45, шаг 2: keyword-классификатор «перехват / поражение», метрики, ряд.

Входы read-only (data/tg, tdlib, work/index2). Пишет только в каталог задания.
Запуск: .venv/Scripts/python.exe -I classifier.py <stand_root> <tg_root> <task_dir>
"""
import csv
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

stand = Path(sys.argv[1])
tg = Path(sys.argv[2])
outdir = Path(sys.argv[3])
sys.path.insert(0, str(stand))

from tdlib.events2 import KIND_ITAL, load_messages2  # noqa: E402

# --- открытый список ключевых слов (зафиксирован в criteria.md ДО выборки) ---
DMG = ("ПОПАДАНИЕ", "ПОПАЛ", "РАЗРУШ", "ПОЖАР", "ГОРИТ", "ЗАГОРЕЛ", "ПОВРЕЖД",
       "ЖЕРТВ", "ПОГИБ", "ПОСТРАДАВШ", "ВЗРЫВ", "ПРИЛЁТ", "ПРИЛЕТ",
       "ВЫБИТ", "ОБРУШЕН", "ДЫМ", "ТУШАТ", "УНИЧТОЖЕН ОГН", "СГОРЕЛ")
INT = ("СБИЛ", "СБИТО", "СБИЛИ", "ПЕРЕХВАТ", "УНИЧТОЖЕН В ВОЗДУХЕ",
       "УНИЧТОЖЕН НА ПОДЛЁТЕ", "УНИЧТОЖЕН НА ПОДЛЕТЕ", "ПВО СРАБОТАЛО",
       "РАБОТАЛО ПВО", "ОБЛОМК", "НА ПОДЛЁТЕ", "НА ПОДЛЕТЕ", "СРАБОТАЛА ПВО",
       "ОТРАЗИЛ", "ОТРАЖЕНА", "НЕЙТРАЛИЗ", "ПОДАВЛЕН", "ЛИКВИДИРОВАН")
UNCLEAR = ("УТОЧНЯЕТСЯ", "ВЫЯСНЯЕТСЯ", "ПРОВЕРЯЕТСЯ", "БЕЗ ПОСЛЕДСТВИЙ",
           "НЕ ПОСТРАДАЛ", "ОТБОЙ")
CLASSES = ("перехват", "поражение", "неясно", "дубль")


def norm(text):
    return re.sub(r"[^А-ЯЁA-Z0-9]+", " ", text.upper().replace("Ё", "Е")).strip()


def has(words, u):
    return any(w in u for w in words)


def classify(text, seen_prefix):
    """Возвращает (класс, флаг mixed)."""
    u = norm(text)
    prefix = u[:80]
    if prefix and prefix in seen_prefix:
        return "дубль", False
    seen_prefix.add(prefix)
    dmg, inter = has(DMG, u), has(INT, u)
    if dmg and inter:
        return "неясно", True
    if dmg:
        return "поражение", False
    if inter:
        return "перехват", False
    return "неясно", False


def wilson(k, n, z=1.96):
    if n == 0:
        return (0.0, 0.0, 0.0)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (p, (c - h) / d, (c + h) / d)


def week_key(dt):
    y, w, _ = dt.isocalendar()
    return "%04d-W%02d" % (y, w)


# ---------- 1. размеченная выборка ----------
with io.open(outdir / "sample_pool.csv", encoding="utf-8") as fh:
    pool = list(csv.DictReader(fh, delimiter=";"))
labels = {}
with io.open(outdir / "labels_raw.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        labels[int(r["idx"])] = r["label"]

rows, missing = [], []
for r in pool:
    i = int(r["idx"])
    if i not in labels:
        missing.append(i)
        continue
    rows.append({"idx": i, "year": r["year"], "msg_id": r["msg_id"], "ch": r["ch"],
                 "datetime": r["datetime"], "territory": r["territory"],
                 "cls": r["cls"], "label": labels[i], "text": r["text"]})

# ---------- 2. эвристика на выборке ----------
seen = set()
for r in rows:
    r["pred"], r["mixed"] = classify(r["text"], seen)
with io.open(outdir / "labeled_sample.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, delimiter=";",
                       fieldnames=["idx", "year", "msg_id", "ch", "datetime",
                                   "territory", "cls", "label", "pred", "mixed", "text"])
    w.writeheader()
    for r in rows:
        w.writerow({k: r.get(k, "") for k in w.fieldnames})

conf = Counter((r["label"], r["pred"]) for r in rows)
tp = conf[("поражение", "поражение")]
fp = sum(v for (a, b), v in conf.items() if b == "поражение" and a != "поражение")
fn = sum(v for (a, b), v in conf.items() if a == "поражение" and b != "поражение")
prec = tp / (tp + fp) if tp + fp else 0.0
rec = tp / (tp + fn) if tp + fn else 0.0
f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0

by_year = {}
for y in ("2023", "2024", "2025", "2026"):
    sub = [r for r in rows if r["year"] == y]
    k = sum(1 for r in sub if r["label"] == "поражение")
    p, lo, hi = wilson(k, len(sub))
    kp = sum(1 for r in sub if r["pred"] == "поражение")
    by_year[y] = {"n": len(sub), "damage": k, "share": round(p, 4),
                  "wilson_lo": round(lo, 4), "wilson_hi": round(hi, 4),
                  "pred_damage": kp,
                  "pred_share": round(kp / len(sub), 4) if sub else None}

share_all = Counter(r["label"] for r in rows)
n_all = len(rows)
p_all, lo_all, hi_all = wilson(share_all["поражение"], n_all)

metrics = {
    "n_labeled": n_all, "missing": missing,
    "label_counts": dict(share_all),
    "pred_counts": dict(Counter(r["pred"] for r in rows)),
    "confusion": {"%s->%s" % k: v for k, v in sorted(conf.items())},
    "precision_damage": round(prec, 4), "recall_damage": round(rec, 4),
    "f1_damage": round(f1, 4),
    "damage_share_all": round(p_all, 4), "wilson_lo": round(lo_all, 4),
    "wilson_hi": round(hi_all, 4),
    "mixed_share": round(sum(1 for r in rows if r["mixed"]) / n_all, 4),
    "by_year": by_year,
}
with io.open(outdir / "metrics.json", "w", encoding="utf-8") as fh:
    json.dump(metrics, fh, ensure_ascii=False, indent=1)

# ---------- 3. ряд поражений по эвристике (весь пул «итог атаки») ----------
msgs = [m for m in load_messages2(tg) if m["k"] == KIND_ITAL]
seen2 = set()
cells = defaultdict(lambda: [0, 0, 0])   # (week, terr) -> [all, damage, damage_no_dedup]
for m in msgs:
    u = norm(m["text"])
    pred, _ = classify(m["text"], seen2)
    dmg_only = has(DMG, u) and not has(INT, u)
    key = (week_key(m["t"]), m["terr"])
    cells[key][0] += 1
    if pred == "поражение":
        cells[key][1] += 1
    if dmg_only:
        cells[key][2] += 1

with io.open(outdir / "damage_weekly.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["week", "territory", "attacks_n", "damage_n",
                "damage_share", "damage_n_no_dedup"])
    for (wk, terr) in sorted(cells):
        a, d, d2 = cells[wk, terr]
        w.writerow([wk, terr, a, d, round(d / a, 4) if a else "",
                    d2 if d2 != d else ""])

# ---------- 4. сверка с рядом атак (base2_week) ----------
base = defaultdict(float)
with io.open(stand / "projects/2026-11_ru-terrorism/work/index2/base2_week.csv",
             encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        wk = r["week"].strip()
        m = re.match(r"(\d{4})W(\d{1,3})$", wk)
        key = ("%s-W%02d" % (m.group(1), int(m.group(2)))) if m else wk
        base[(key, r["territory"])] += float(r["events"])

tot = [0, 0.0, 0]
rows_cmp = []
for (wk, terr), (a, d, d2) in sorted(cells.items()):
    b = base.get((wk, terr))
    tot[0] += d
    tot[2] += d2
    tot[1] += b or 0.0
    rows_cmp.append((wk, terr, a, d, b))
with io.open(outdir / "damage_vs_attacks.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["week", "territory", "attacks_n", "damage_n", "base2_events"])
    for r in rows_cmp:
        w.writerow([r[0], r[1], r[2], r[3], r[4] if r[4] is not None else ""])

by_year_series = defaultdict(lambda: [0, 0])
for (wk, terr), (a, d, d2) in cells.items():
    y = wk[:4]
    by_year_series[y][0] += a
    by_year_series[y][1] += d
summary = {"pool_ital": len(msgs), "damage_total": tot[0],
           "damage_total_no_dedup": tot[2],
           "base2_total_matched": round(tot[1], 1),
           "ratio_damage_over_attacks": round(tot[0] / tot[1], 4) if tot[1] else None,
           "by_year": {y: {"attacks_n": v[0], "damage_n": v[1],
                           "share": round(v[1] / v[0], 4) if v[0] else None}
                       for y, v in sorted(by_year_series.items())}}
with io.open(outdir / "series_summary.json", "w", encoding="utf-8") as fh:
    json.dump(summary, fh, ensure_ascii=False, indent=1)

print("OK labeled=%d pred_damage=%d true_damage=%d P=%.3f R=%.3f pool=%d dmg=%d" %
      (n_all, sum(1 for r in rows if r["pred"] == "поражение"),
       share_all["поражение"], prec, rec, len(msgs), tot[0]))
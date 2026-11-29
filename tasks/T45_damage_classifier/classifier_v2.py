"""T45 v2: дедуп по message_id, mixed отдельным классом, временное правило 48 ч.

Входы read-only. Пишет только в каталог задания.
Запуск: .venv/Scripts/python.exe -I classifier_v2.py <stand_root> <tg_root> <task_dir>
"""
import bisect
import csv
import io
import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

stand = Path(sys.argv[1])
tg = Path(sys.argv[2])
outdir = Path(sys.argv[3])
sys.path.insert(0, str(stand))

from tdlib.events2 import KIND_ITAL, load_messages2  # noqa: E402

DMG = ("ПОПАДАНИЕ", "ПОПАЛ", "ПОДБИТ", "РАЗРУШ", "ПОЖАР", "ГОРИТ", "ЗАГОРЕЛ",
       "ПОВРЕЖД", "ЖЕРТВ", "ПОГИБ", "ПОСТРАДАВШ", "ВЗРЫВ", "ПРИЛЁТ", "ПРИЛЕТ",
       "ВЫБИТ", "ОБРУШЕН", "ДЫМ", "ТУШАТ", "СГОРЕЛ", "УНИЧТОЖЕН ОГН")
INT = ("СБИЛ", "СБИТ", "СБИТО", "СБИЛИ", "ПЕРЕХВАТ", "УНИЧТОЖЕН",
       "УНИЧТОЖЕН В ВОЗДУХЕ", "НА ПОДЛЁТЕ", "НА ПОДЛЕТЕ", "ОБЛОМК", "ФРАГМЕНТ",
       "ПВО СРАБОТАЛО", "СРАБОТАЛА ПВО", "СИСТЕМА ПВО", "РАБОТАЕТ ПВО",
       "ОТРАЗИЛ", "ОТРАЖЕНА", "ОТБИЛ", "НЕЙТРАЛИЗ", "ПОДАВЛЕН", "ЛИКВИДИРОВАН")
REF = ("НЕ ПОДТВЕРД", "ОПРОВЕРГНУТ", "НЕПРАВДА", "ФЕЙК", "ЛОЖНАЯ ИНФОРМАЦИЯ",
       "СЛУХИ")
NEG = ("ПОСТРАДАВШИХ НЕТ", "ЖЕРТВ НЕТ", "РАЗРУШЕНИЙ НЕТ", "ПОВРЕЖДЕНИЙ НЕТ",
       "НЕ ПОСТРАДАЛ")
CLASSES = ("перехват", "поражение", "смешано", "неясно", "опровержение", "дубль")
WINDOW_H = 48


def norm(text):
    return re.sub(r"[^А-ЯЁA-Z0-9]+", " ", text.upper().replace("Ё", "Е")).strip()


def strip_neg(u):
    for n in NEG:
        u = u.replace(n, " ")
    return u


def has(words, u):
    return any(w in u for w in words)


def base_class(text, key, seen_ids):
    if key in seen_ids:
        return "дубль", False
    u = norm(text)
    un = strip_neg(u)
    dmg, inter, ref = has(DMG, un), has(INT, un), has(REF, u)
    if ref:
        return "опровержение", False
    if dmg and inter:
        return "смешано", True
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


# ---------- 1. пул: базовый класс по message_id ----------
msgs = [m for m in load_messages2(tg) if m["k"] == KIND_ITAL]
seen = set()
for m in msgs:
    m["base"], m["mixed"] = base_class(m["text"], (m["ch"], m["id"]), seen)
    seen.add((m["ch"], m["id"]))

# ---------- 2. временное правило 48 ч (та же территория) ----------
dmg_by_terr = defaultdict(list)
for m in msgs:
    if m["base"] == "поражение":
        dmg_by_terr[m["terr"]].append(m["t"])
for v in dmg_by_terr.values():
    v.sort()

confirmed = 0
for m in msgs:
    m["final"] = m["base"]
    m["later"] = 0
    if m["base"] != "перехват":
        continue
    times = dmg_by_terr.get(m["terr"])
    if not times:
        continue
    i = bisect.bisect_right(times, m["t"])
    if i < len(times) and (times[i] - m["t"]).total_seconds() <= WINDOW_H * 3600:
        m["final"] = "поражение"
        m["later"] = 1
        confirmed += 1

# ---------- 3. ряд по неделе × территории ----------
cells = defaultdict(Counter)
for m in msgs:
    key = (week_key(m["t"]), m["terr"])
    cells[key]["attacks_n"] += 1
    cells[key][m["final"]] += 1

with io.open(outdir / "damage_weekly_v2.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["week", "territory", "attacks_n", "intercept_n", "damage_n",
                "mixed_n", "unclear_n", "refuted_n", "dup_n", "damage_share",
                "later_confirm_n"])
    for (wk, terr) in sorted(cells):
        c = cells[wk, terr]
        a = c["attacks_n"]
        w.writerow([wk, terr, a, c["перехват"], c["поражение"], c["смешано"],
                    c["неясно"], c["опровержение"], c["дубль"],
                    round(c["поражение"] / a, 4) if a else "", c["later"] or ""])

# ---------- 4. сверка с base2_week ----------
base = defaultdict(float)
with io.open(stand / "projects/2026-11_ru-terrorism/work/index2/base2_week.csv",
             encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        m = re.match(r"(\d{4})W(\d{1,3})$", r["week"].strip())
        key = ("%s-W%02d" % (m.group(1), int(m.group(2)))) if m else r["week"]
        base[(key, r["territory"])] += float(r["events"])

tot = Counter()
base_total = 0.0
with io.open(outdir / "damage_vs_attacks_v2.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["week", "territory", "attacks_n", "damage_n", "mixed_n",
                "base2_events"])
    for (wk, terr), c in sorted(cells.items()):
        b = base.get((wk, terr))
        base_total += b or 0.0
        tot.update(c)
        w.writerow([wk, terr, c["attacks_n"], c["поражение"], c["смешано"],
                    b if b is not None else ""])

by_year = defaultdict(Counter)
for (wk, terr), c in cells.items():
    by_year[wk[:4]].update(c)
summary = {
    "pool_ital": len(msgs),
    "class_totals": {k: tot[k] for k in CLASSES},
    "later_confirm_total": confirmed,
    "base2_total_matched": base_total,
    "ratio_damage_over_attacks": round(tot["поражение"] / base_total, 4) if base_total else None,
    "by_year": {y: {"attacks_n": c["attacks_n"],
                    "damage_n": c["поражение"],
                    "share": round(c["поражение"] / c["attacks_n"], 4),
                    "intercept_share": round(c["перехват"] / c["attacks_n"], 4),
                    "mixed_share": round(c["смешано"] / c["attacks_n"], 4)}
                for y, c in sorted(by_year.items())},
}
with io.open(outdir / "series_summary_v2.json", "w", encoding="utf-8") as fh:
    json.dump(summary, fh, ensure_ascii=False, indent=1)

# ---------- 5. метрики на той же выборке ----------
with io.open(outdir / "sample_pool.csv", encoding="utf-8") as fh:
    pool = {int(r["idx"]): r for r in csv.DictReader(fh, delimiter=";")}
lab1, lab2 = {}, {}
with io.open(outdir / "labels_raw.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        lab1[int(r["idx"])] = r["label"]
with io.open(outdir / "labels_v2.csv", encoding="utf-8") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        lab2[int(r["idx"])] = r["label"]

final_by_key = {(m["ch"], m["id"]): m for m in msgs}
rows = []
for i in sorted(pool):
    r = pool[i]
    m = final_by_key.get((r["ch"], r["msg_id"]))
    pred = m["final"] if m else "неясно"
    later = m["later"] if m else 0
    rows.append({"idx": i, "year": r["year"], "msg_id": r["msg_id"], "ch": r["ch"],
                 "datetime": r["datetime"], "territory": r["territory"],
                 "label_v1": lab1.get(i, ""), "label_v2": lab2.get(i, ""),
                 "pred_v2": pred, "позднее_подтверждение": later,
                 "text": r["text"]})

with io.open(outdir / "labeled_sample_v2.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.DictWriter(fh, delimiter=";", fieldnames=list(rows[0].keys()))
    w.writeheader()
    w.writerows(rows)

conf = Counter((r["label_v2"], r["pred_v2"]) for r in rows)


def prf(cls):
    tp = conf[(cls, cls)]
    fp = sum(v for (a, b), v in conf.items() if b == cls and a != cls)
    fn = sum(v for (a, b), v in conf.items() if a == cls and b != cls)
    p = tp / (tp + fp) if tp + fp else 0.0
    r = tp / (tp + fn) if tp + fn else 0.0
    return round(p, 4), round(r, 4), round(2 * p * r / (p + r), 4) if p + r else 0.0


by_year_l = {}
for y in ("2023", "2024", "2025", "2026"):
    sub = [r for r in rows if r["year"] == y]
    k = sum(1 for r in sub if r["label_v2"] == "поражение")
    p, lo, hi = wilson(k, len(sub))
    km = sum(1 for r in sub if r["label_v2"] == "смешано")
    by_year_l[y] = {"n": len(sub), "damage": k, "share": round(p, 4),
                    "wilson_lo": round(lo, 4), "wilson_hi": round(hi, 4),
                    "mixed": km, "mixed_share": round(km / len(sub), 4),
                    "pred_damage": sum(1 for r in sub if r["pred_v2"] == "поражение"),
                    "later_confirm": sum(r["позднее_подтверждение"] for r in sub)}

cnt = Counter(r["label_v2"] for r in rows)
p_all, lo_all, hi_all = wilson(cnt["поражение"], len(rows))
metrics = {
    "n_labeled": len(rows),
    "label_counts": dict(cnt),
    "pred_counts": dict(Counter(r["pred_v2"] for r in rows)),
    "confusion": {"%s->%s" % k: v for k, v in sorted(conf.items())},
    "precision_recall_f1": {"поражение": prf("поражение"),
                            "перехват": prf("перехват"),
                            "смешано": prf("смешано")},
    "damage_share_all": round(p_all, 4), "wilson_lo": round(lo_all, 4),
    "wilson_hi": round(hi_all, 4),
    "changed_vs_v1": sum(1 for r in rows if r["label_v1"] != r["label_v2"]),
    "later_confirm_in_sample": sum(r["позднее_подтверждение"] for r in rows),
    "by_year": by_year_l,
}
with io.open(outdir / "metrics_v2.json", "w", encoding="utf-8") as fh:
    json.dump(metrics, fh, ensure_ascii=False, indent=1)

print("OK pool=%d dmg=%d int=%d mix=%d later=%d P/R/F1=%s" %
      (len(msgs), tot["поражение"], tot["перехват"], tot["смешано"], confirmed,
       prf("поражение")))
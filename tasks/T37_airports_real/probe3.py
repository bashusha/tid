#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T37 probe3: reproduce T32 synthetic arm; detect on real series (variants);
caica structure; removal-only time distribution; dup examples -> files. ASCII stdout."""
import csv
import io
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, date, timedelta
from pathlib import Path

import numpy as np

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))
from wxlib import breaks  # noqa: E402

RAW = STEND / "projects" / "2026-11_ru-airspace" / "survey" / "raw_2026-11-14"
SYN = STEND / "projects" / "2026-11_ru-airspace" / "work" / "synthetic" / "airport_closures.csv"
TASK = STEND / "projects" / "2026-11_ru-terrorism" / "tasks" / "T37_airports_real"

STRUCTS = ("line", "hinge", "two_lines")
MARGIN = 4
PRIOR = (date(2024, 8, 1), date(2026, 5, 30))


def read_csv(path, delim=";"):
    with io.open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delim))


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
    t = np.arange(len(vals), dtype=float)
    y = np.asarray(vals, dtype=float)
    cands = breaks.fit(t, y, margin=margin)
    best = max(cands, key=lambda c: c["logml"])
    per = {}
    for k in STRUCTS:
        cs = [c for c in cands if c["kind"] == k]
        per[k] = max(cs, key=lambda c: c["logml"])
    out = {"kind": best["kind"], "logml": float(best["logml"]),
           "per": {k: float(per[k]["logml"]) for k in STRUCTS}}
    if best["tau"] is None:
        out["tau"] = None
        out["seg"] = (float("nan"), len(vals), float(np.mean(vals)))
    else:
        tau = int(best["tau"])
        out["tau"] = weeks[tau]
        out["tau_date"] = week_monday(weeks[tau])
        pre, post = vals[:tau], vals[tau:]
        out["seg"] = (len(pre), float(np.mean(pre)), len(post), float(np.mean(post)))
    return out


def show(tag, weeks, vals, res):
    print("== %s: n_weeks=%d episodes=%d mean=%.2f verdict=%s logml=%.2f"
          % (tag, len(weeks), sum(vals), float(np.mean(vals)), res["kind"], res["logml"]))
    print("   per-structure logml: line=%.2f hinge=%.2f two_lines=%.2f"
          % (res["per"]["line"], res["per"]["hinge"], res["per"]["two_lines"]))
    if res["tau"]:
        mb, ma = res["seg"][1], res["seg"][3]
        print("   tau=%s (%s) before n=%d mean=%.2f | after n=%d mean=%.2f | x%.2f"
              % (res["tau"], res["tau_date"], res["seg"][0], mb, res["seg"][2], ma, ma / mb))
        for p in PRIOR:
            print("   dist to %s: %d days" % (p.isoformat(), abs((res["tau_date"] - p).days)))
    else:
        print("   no tau (line)")


# --- 1) reproduce T32 synthetic arm (sparse grid, T32 loader logic) -----------
syn = read_csv(SYN, delim=",")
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
show("SYNTHETIC sparse (T32 repro)", sw, sv, detect(sw, sv))

# --- 2) real favt series ------------------------------------------------------
rows = read_csv(RAW / "favt_telegram_restrictions.csv")
valid = [r for r in rows if pdt(r["start_msk"])]
seen = set()
starts = []  # (dt, parse, kind)
for r in valid:
    k = (r["airport"], r["iata"], r["start_msk"], r["minutes"])
    if k in seen:
        continue
    seen.add(k)
    starts.append((pdt(r["start_msk"]), r["parse"], r["kind"]))
print("real deduped starts:", len(starts))

MODE = "смена режима"
TEXT = "текст сообщения"


def build_series(pairs, d0, d1, keep):
    wk = Counter(iso_week(t.date()) for t, p, k2 in pairs if keep(p))
    grid, d = [], d0
    while d <= d1:
        grid.append(iso_week(d))
        d += timedelta(days=7)
    return grid, [wk.get(w, 0) for w in grid]


d0 = date(2023, 12, 18)
d1 = date.fromisocalendar(2026, 46, 1)

grid, vals = build_series(starts, d0, d1, lambda p: True)
show("REAL contiguous all-starts", grid, vals, detect(grid, vals))

# sparse variant (T32 loader style)
wk = Counter(iso_week(t.date()) for t, p, k2 in starts)
spw, spv = zip(*sorted(wk.items()))
show("REAL sparse (T32 style)", list(spw), list(spv), detect(list(spw), list(spv)))

# no mode-change
g2, v2 = build_series(starts, d0, d1, lambda p: p != MODE)
show("REAL contiguous no-modechange", g2, v2, detect(g2, v2))

# no mode-change, no text
g3, v3 = build_series(starts, d0, d1, lambda p: p not in (MODE, TEXT))
show("REAL contiguous no-modechange no-text", g3, v3, detect(g3, v3))

# --- 3) removal-only rows time distribution -----------------------------------
rem = [r for r in rows if not pdt(r["start_msk"])]
print("removal-only rows:", len(rem), "by end year:",
      dict(sorted(Counter(pdt(r["end_msk"]).year for r in rem if pdt(r["end_msk"])).items())))
rem_m = Counter(pdt(r["end_msk"]).strftime("%Y-%m") for r in rem if pdt(r["end_msk"]))
print("removal-only by month (2024):", {k: v for k, v in sorted(rem_m.items()) if k < "2025"})

# --- 4) kinds composition after dedup -----------------------------------------
kk = Counter(k2 for t, p, k2 in starts)
print("deduped kinds:", {k.encode("utf-8"): v for k, v in kk.items()})
ong = sum(1 for r in valid if r["ongoing"].strip() == "1")
print("ongoing rows (valid start):", ong)

# --- 5) dup examples -> file ---------------------------------------------------
key = defaultdict(list)
for r in rows:
    key[(r["airport"], r["iata"], r["start_msk"], r["minutes"])].append(r)
lines = []
for k, v in sorted(key.items(), key=lambda kv: -len(kv[1]))[:8]:
    lines.append("key=%r rows=%d msg_ids=%s" % (k, len(v), [x["message_id"] for x in v[:6]]))
valid_keys = defaultdict(list)
for r in valid:
    valid_keys[(r["airport"], r["iata"], r["start_msk"], r["minutes"])].append(r)
vdups = {k: v for k, v in valid_keys.items() if len(v) > 1}
lines.append("valid-start dup keys: %d, extras %d" % (len(vdups), sum(len(v) - 1 for v in vdups.values())))
for k, v in vdups.items():
    lines.append("  valid dup: %r msg_ids=%s" % (k, [x["message_id"] for x in v]))
(TASK / "dup_examples.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("dup examples -> dup_examples.txt")

# --- 6) caica structure ---------------------------------------------------------
ca = RAW / "caica_series"
files = sorted(ca.glob("*.html"))
print("caica files:", len(files))
sample = (ca / "U2611141254_rus.html").read_bytes()
print("U rus bytes:", len(sample))
enc = "utf-8"
m = re.search(rb'charset=["\']?([\w-]+)', sample[:2000])
if m:
    enc = m.group(1).decode("ascii", "ignore") or "utf-8"
print("declared charset:", enc)
try:
    html = sample.decode(enc, errors="replace")
except LookupError:
    html = sample.decode("utf-8", errors="replace")
text = re.sub(r"<[^>]+>", " ", html)
text = re.sub(r"\s+", " ", text)
print("text len:", len(text))
print("title-ish:", text[:200].encode("utf-8"))
trs = len(re.findall(r"<tr", html, re.I))
print("U_rus <tr>:", trs)
(TASK / "caica_sample.txt").write_text(
    "file=U2611141254_rus.html enc=%s\n" % enc + text[:3000] + "\n", encoding="utf-8")
# count airport-ish entries across all files
tot_tr = 0
air = 0
for f in files:
    h = f.read_bytes()
    try:
        mm = re.search(rb'charset=["\']?([\w-]+)', h[:2000])
        e = mm.group(1).decode("ascii", "ignore") if mm else "utf-8"
        t = h.decode(e, errors="replace")
    except Exception:
        t = h.decode("utf-8", errors="replace")
    tot_tr += len(re.findall(r"<tr", t, re.I))
    air += len(re.findall(r"(?i)аэропорт|аэродром|ограничение", t))
print("caica total <tr>:", tot_tr, "airport-ish mentions:", air)

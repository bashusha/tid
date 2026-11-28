# -*- coding: utf-8 -*-
"""T40 sampling: stratified by year 2023..2026, 100 per year, fixed seed 20261128.

Reads data/tg/*/messages.csv (read-only). Writes in task dir:
  sample_raw.csv      sample_id;year;channel;status;msg_id;datetime;text_len;text
  sample_hints.csv    duplicate similarity hints (mechanical, for annotator)
  sample_detector.csv detector classes (kept apart, used only for post-hoc comparison)
  sample_view_NN.txt  readable chunks for manual annotation
"""
import csv, io, json, os, re, random, sys
from datetime import datetime, timedelta

STEND = r"D:\misc\bench9_zcode"
PROJ = os.path.join(STEND, "projects", "2026-11_ru-terrorism")
TG = os.path.join(PROJ, "data", "tg")
OUT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, STEND)
from tdlib.detector import kind, speculative, ttype
from tdlib.events2 import kind2

SEED = 20261128
PER_YEAR = 100
YEARS = ("2023", "2024", "2025", "2026")
WINDOW = timedelta(hours=36)

URL = re.compile(r"https?://\S+|t\.me/\S+")
WORD = re.compile(r"[а-яa-z0-9]+")


def norm(t):
    t = t.lower().replace("ё", "е")
    t = URL.sub(" ", t)
    return " ".join(WORD.findall(t))


def shingles(nt, k=4, limit=800):
    w = nt.split()[:limit]
    if len(w) < k:
        return {tuple(w)} if w else set()
    return {tuple(w[i:i + k]) for i in range(len(w) - k + 1)}


def jac(a, b):
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def load_registry():
    reg = {}
    with open(os.path.join(STEND, "tdlib", "channels.csv"), encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            reg[r["username"]] = r["status"]
    return reg


def main():
    reg = load_registry()
    rows = []          # dicts
    global_list = []   # (dt, ch, id, text)
    for ch in sorted(os.listdir(TG)):
        p = os.path.join(TG, ch, "messages.csv")
        if not os.path.exists(p):
            continue
        with io.open(p, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                dt_s = (r.get("datetime") or "").strip()
                txt = (r.get("text") or "").strip()
                if len(dt_s) < 10 or not txt:
                    continue
                y = dt_s[:4]
                if y not in YEARS:
                    continue
                try:
                    dt = datetime.strptime(dt_s[:19], "%Y-%m-%d %H:%M:%S")
                except ValueError:
                    continue
                rec = {"ch": ch, "id": r["msg_id"], "dt": dt, "text": txt, "y": y,
                       "status": reg.get(ch, "")}
                rows.append(rec)
                global_list.append((dt, ch, r["msg_id"], txt))
    rows.sort(key=lambda x: (x["dt"], x["ch"], x["id"]))
    global_list.sort(key=lambda x: (x[0], x[1], x[2]))
    print("frame:", len(rows), flush=True)

    rng = random.Random(SEED)
    picked = []
    for y in YEARS:
        pool = [i for i, r in enumerate(rows) if r["y"] == y]
        take = rng.sample(pool, PER_YEAR)
        take.sort()
        picked.extend(take)
    print("picked:", len(picked), flush=True)

    # global time index for duplicate hints
    times = [g[0] for g in global_list]
    import bisect
    shingle_cache = {}

    def sh(i):
        s = shingle_cache.get(i)
        if s is None:
            s = shingles(norm(global_list[i][3]))
            shingle_cache[i] = s
        return s

    samples = []
    for k, idx in enumerate(picked, 1):
        r = rows[idx]
        sid = "S%04d" % k
        # duplicate candidates: all messages within +-36h
        lo = bisect.bisect_left(times, r["dt"] - WINDOW)
        hi = bisect.bisect_right(times, r["dt"] + WINDOW)
        best = (0.0, None)
        sref = None
        for j in range(lo, hi):
            dtj, chj, idj, txtj = global_list[j]
            if chj == r["ch"] and str(idj) == str(r["id"]):
                continue
            # cheap prefilter: length ratio + first-words overlap
            if abs(len(txtj) - len(r["text"])) > 0.7 * max(len(txtj), len(r["text"]), 1):
                continue
            a = norm(txtj).split()[:12]
            b = norm(r["text"]).split()[:12]
            if len(set(a) & set(b)) < 2:
                continue
            if sref is None:
                sref = shingles(norm(r["text"]))
            sj = jac(sref, sh(j))
            if sj > best[0]:
                best = (sj, global_list[j])
        samples.append({
            "sid": sid, "y": r["y"], "ch": r["ch"], "status": r["status"],
            "id": r["id"], "dt": r["dt"].strftime("%Y-%m-%d %H:%M:%S"),
            "text": r["text"], "sim": best[0],
            "bch": best[1][1] if best[1] else "", "bid": best[1][2] if best[1] else "",
            "bdt": best[1][0].strftime("%Y-%m-%d %H:%M:%S") if best[1] else "",
            "btxt": best[1][3] if best[1] else "",
        })

    with io.open(os.path.join(OUT, "sample_raw.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["sample_id", "year", "channel", "status", "msg_id", "datetime", "text_len", "text"])
        for s in samples:
            w.writerow([s["sid"], s["y"], s["ch"], s["status"], s["id"], s["dt"], len(s["text"]), s["text"]])

    with io.open(os.path.join(OUT, "sample_hints.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["sample_id", "best_sim", "best_channel", "best_msg_id", "best_datetime", "best_text_140"])
        for s in samples:
            w.writerow([s["sid"], "%.3f" % s["sim"], s["bch"], s["bid"], s["bdt"],
                        s["btxt"].replace("\n", " ")[:140]])

    # detector classes kept separate (post-hoc comparison only)
    with io.open(os.path.join(OUT, "sample_detector.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["sample_id", "det_kind", "spec", "ttype", "fact"])
        for s in samples:
            k = kind(s["text"])
            w.writerow([s["sid"], k, int(speculative(s["text"])), ttype(s["text"]), int(kind2(s["text"]))])

    # readable chunks of 50
    CH = 50
    for start in range(0, len(samples), CH):
        part = samples[start:start + CH]
        lines = []
        for s in part:
            txt = re.sub(r"\s+", " ", s["text"])
            if len(txt) > 420:
                txt = txt[:420] + " …[cut]"
            lines.append("%s | %s | %s | %s | %s" % (s["sid"], s["dt"], s["ch"], s["status"], s["id"]))
            lines.append("  " + txt)
            if s["sim"] >= 0.55 and s["bch"]:
                lines.append("  ~hint sim=%.2f %s %s %s | %s" % (s["sim"], s["bdt"], s["bch"], s["bid"],
                                                               re.sub(r"\s+", " ", s["btxt"])[:140]))
        with io.open(os.path.join(OUT, "sample_view_%02d.txt" % (start // CH + 1)),
                     "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines) + "\n")
    print("chunks:", (len(samples) + CH - 1) // CH, flush=True)
    print("DONE", len(samples))


if __name__ == "__main__":
    main()

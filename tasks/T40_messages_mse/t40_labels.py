# -*- coding: utf-8 -*-
"""T40 labels merge + statistics: validate batches, build labeled_sample.csv,
yearly shares with Wilson CI, Cochran-Armitage trend, manual-vs-detector table."""
import csv, io, json, math, os, sys

OUT = os.path.dirname(os.path.abspath(__file__))
YEARS = ("2023", "2024", "2025", "2026")
OK_LABELS = {"alert", "fact", "duplicate", "other"}


def wilson(k, n, z=1.96):
    if n == 0:
        return (None, None)
    p = k / n
    d = 1 + z * z / n
    c = p + z * z / (2 * n)
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - h) / d, (c + h) / d)


def ca_trend(counts, totals):
    """Cochran-Armitage z for linear trend in proportions; returns (z, p two-sided)."""
    n = sum(totals)
    r = sum(counts)
    if n == 0:
        return None, None
    p = r / n
    t = list(range(len(counts)))
    num = 0.0
    for i in range(len(counts)):
        num += t[i] * (counts[i] - totals[i] * p)
    tn = sum(totals[i] * t[i] for i in range(len(counts)))
    var = p * (1 - p) * (sum(totals[i] * t[i] ** 2 for i in range(len(counts))) - tn * tn / n)
    if var <= 0:
        return None, None
    z = num / math.sqrt(var)
    # two-sided normal p
    pval = 2 * 0.5 * math.erfc(abs(z) / math.sqrt(2))
    return z, pval


def main():
    with io.open(os.path.join(OUT, "sample_raw.csv"), encoding="utf-8", newline="") as fh:
        raw = {r["sample_id"]: r for r in csv.DictReader(fh, delimiter=";")}
    labels = {}
    for i in range(1, 9):
        path = os.path.join(OUT, "labels_batch_%02d.csv" % i)
        with io.open(path, encoding="utf-8", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                sid = r["sample_id"]
                assert sid not in labels, "double label " + sid
                assert r["label"] in OK_LABELS, (sid, r["label"])
                if r["label"] == "duplicate":
                    assert r["underlying"] in ("alert", "fact", "other"), sid
                labels[sid] = r
    missing = sorted(set(raw) - set(labels))
    extra = sorted(set(labels) - set(raw))
    assert not missing, "unlabeled: %s" % missing[:5]
    assert not extra, "extra: %s" % extra[:5]

    rows = []
    for sid in sorted(raw):
        r = raw[sid]
        l = labels[sid]
        rows.append({
            "sample_id": sid, "year": r["year"], "channel": r["channel"],
            "status": r["status"], "msg_id": r["msg_id"], "datetime": r["datetime"],
            "label": l["label"], "underlying": l["underlying"], "spec": l["spec"],
            "mixed": l["mixed"], "unsure": l["unsure"], "geo": l["geo"],
            "note": l["note"], "text_len": r["text_len"], "text": r["text"],
        })

    cols = ["sample_id", "year", "channel", "status", "msg_id", "datetime", "label",
            "underlying", "spec", "mixed", "unsure", "geo", "note", "text_len", "text"]
    with io.open(os.path.join(OUT, "labeled_sample.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=cols, delimiter=";")
        w.writeheader()
        for r in rows:
            w.writerow(r)

    # shares
    summary = {"n": len(rows), "by_year": {}}
    for y in YEARS:
        ys = [r for r in rows if r["year"] == y]
        n = len(ys)
        c = {k: sum(1 for r in ys if r["label"] == k) for k in OK_LABELS}
        # class after resolving duplicates to underlying
        resolved = {"alert": 0, "fact": 0, "other": 0}
        for r in ys:
            key = r["underlying"] if r["label"] == "duplicate" else r["label"]
            resolved[key] += 1
        rf_alert = sum(1 for r in ys if r["label"] == "alert" and r["geo"] == "rf")
        rf_fact = sum(1 for r in ys if r["label"] == "fact" and r["geo"] == "rf")
        summary["by_year"][y] = {
            "n": n, "counts": c, "share": {k: c[k] / n for k in OK_LABELS},
            "wilson95": {k: wilson(c[k], n) for k in OK_LABELS},
            "resolved_counts": resolved, "resolved_share": {k: resolved[k] / n for k in resolved},
            "rf_alert": rf_alert, "rf_fact": rf_fact,
            "alert_or_fact_excl_dup": (resolved["alert"] + resolved["fact"]),
        }

    alert_counts = [summary["by_year"][y]["counts"]["alert"] for y in YEARS]
    alert_tot = [summary["by_year"][y]["n"] for y in YEARS]
    z1, p1 = ca_trend(alert_counts, alert_tot)
    fact_counts = [summary["by_year"][y]["counts"]["fact"] for y in YEARS]
    z2, p2 = ca_trend(fact_counts, alert_tot)
    dup_counts = [summary["by_year"][y]["counts"]["duplicate"] for y in YEARS]
    z3, p3 = ca_trend(dup_counts, alert_tot)
    summary["trend_alert"] = {"counts": alert_counts, "z": z1, "p": p1}
    summary["trend_fact"] = {"counts": fact_counts, "z": z2, "p": p2}
    summary["trend_duplicate"] = {"counts": dup_counts, "z": z3, "p": p3}

    # manual vs detector
    det = {}
    with io.open(os.path.join(OUT, "sample_detector.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            det[r["sample_id"]] = r
    agree = {"alert_det_danger": 0, "alert_det_not_danger": 0,
             "fact_det_fact": 0, "fact_det_not_fact": 0,
             "det_danger_other": 0, "det_fact_other": 0}
    for r in rows:
        d = det[r["sample_id"]]
        if r["label"] == "alert":
            agree["alert_det_danger" if d["det_kind"] == "danger" else "alert_det_not_danger"] += 1
        if r["label"] == "fact":
            agree["fact_det_fact" if d["fact"] == "1" else "fact_det_not_fact"] += 1
        if r["label"] == "other" and d["det_kind"] == "danger":
            agree["det_danger_other"] += 1
        if r["label"] == "other" and d["fact"] == "1":
            agree["det_fact_other"] += 1
    summary["manual_vs_detector"] = agree
    summary["by_status"] = {}
    for st in sorted({r["status"] for r in rows}):
        ss = [r for r in rows if r["status"] == st]
        summary["by_status"][st] = {
            "n": len(ss),
            "alert": sum(1 for r in ss if r["label"] == "alert"),
            "fact": sum(1 for r in ss if r["label"] == "fact"),
            "duplicate": sum(1 for r in ss if r["label"] == "duplicate"),
            "other": sum(1 for r in ss if r["label"] == "other"),
        }
    with io.open(os.path.join(OUT, "label_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=1)
    print(json.dumps({"n": summary["n"], "trend_alert": summary["trend_alert"],
                      "trend_fact": summary["trend_fact"],
                      "trend_duplicate": summary["trend_duplicate"],
                      "manual_vs_detector": agree}, ensure_ascii=False, indent=1))
    for y in YEARS:
        s = summary["by_year"][y]
        print(y, s["n"], s["counts"], "resolved", s["resolved_counts"],
              "rf", s["rf_alert"], s["rf_fact"])


if __name__ == "__main__":
    main()

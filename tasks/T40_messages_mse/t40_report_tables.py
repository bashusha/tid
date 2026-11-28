# -*- coding: utf-8 -*-
"""T40 report tables: shares by year x channel status, trend within status groups,
input MD5 manifest."""
import csv, hashlib, io, json, os, sys

STEND = r"D:\misc\bench9_zcode"
PROJ = os.path.join(STEND, "projects", "2026-11_ru-terrorism")
OUT = os.path.dirname(os.path.abspath(__file__))
YEARS = ("2023", "2024", "2025", "2026")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    rows = []
    with io.open(os.path.join(OUT, "labeled_sample.csv"), encoding="utf-8", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            rows.append(r)
    groups = {
        "official": ("official_gov", "official_mchs"),
        "radar": ("radar_private",),
        "media": ("independent_media",),
        "insurance": ("insurance",),
    }
    table = []
    for gname, statuses in groups.items():
        for y in YEARS:
            ss = [r for r in rows if r["year"] == y and r["status"] in statuses]
            n = len(ss)
            c = {k: sum(1 for r in ss if r["label"] == k) for k in ("alert", "fact", "duplicate", "other")}
            table.append({"group": gname, "year": y, "n": n,
                          "alert": c["alert"], "fact": c["fact"],
                          "duplicate": c["duplicate"], "other": c["other"],
                          "alert_share": c["alert"] / n if n else ""})
    with io.open(os.path.join(OUT, "label_year_status.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(table[0].keys()), delimiter=";")
        w.writeheader()
        for r in table:
            w.writerow(r)

    # input manifest
    files = []
    for rel in ("tdlib/events2.py", "tdlib/channels.csv", "tdlib/territories.py",
                "tdlib/detector.py", "work/index2/base2_day.csv",
                "work/coverage_v2/grid_week_layer.csv", "work/coverage_v2/territory_summary.csv"):
        p = os.path.join(STEND, rel) if rel.startswith("tdlib") else os.path.join(PROJ, rel)
        if os.path.exists(p):
            files.append((rel, md5(p)))
    tg = os.path.join(PROJ, "data", "tg")
    msgs = sorted(os.listdir(tg))
    lines = []
    for ch in msgs:
        p = os.path.join(tg, ch, "messages.csv")
        if os.path.exists(p):
            lines.append("%s/messages.csv:%s" % (ch, md5(p)))
    with io.open(os.path.join(OUT, "input_md5.csv"), "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["path", "md5", "sha256"])
        for rel, h in files:
            pp = os.path.join(STEND, rel) if rel.startswith("tdlib") else os.path.join(PROJ, rel)
            w.writerow([rel, h, hashlib.sha256(open(pp, "rb").read()).hexdigest()])
        w.writerow(["data/tg/<channel>/messages.csv (combined manifest hash)",
                    hashlib.md5("\n".join(lines).encode()).hexdigest()])
        for line in lines:
            ch, h = line.split(":")
            w.writerow(["data/tg/%s" % ch, h, ""])
    print(json.dumps({"files": files, "tg_manifest_hash": hashlib.md5("\n".join(lines).encode()).hexdigest(),
                      "n_channels": len(lines)}, ensure_ascii=False, indent=1))
    print(table)


if __name__ == "__main__":
    main()

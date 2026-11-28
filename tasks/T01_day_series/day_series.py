import csv
import io
import sys
from calendar import monthrange
from collections import Counter
from datetime import date
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))
sys.stdout.reconfigure(encoding="utf-8")

import tdlib.channels as tdch
import tdlib.events as tdev
import tdlib.territories as tdtt

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATATG = str(PROJECT / "data" / "tg")
OUTDIR = PROJECT / "work" / "series2"
OUTDIR.mkdir(parents=True, exist_ok=True)

reg = tdch.load()
msgs = tdev.load_messages(DATATG)
evs = tdev.cluster(msgs)


def stof(ch):
    return reg[ch]["status"]


def anystatus(ev, statuses):
    return any(stof(c) in statuses for c in ev["ch"].split(","))


official = {"official_gov", "official_mchs"}
basebest = [e for e in evs if (not e["spec"]) and e["ty"] != "прочее"
            and anystatus(e, official)]
basecls = tdev.base_events(evs)
day = [e for e in basebest if e["terr"] != "РФ (федеральный)"
       and "страховой" not in e["terr"]]

daycnt = Counter()
for e in day:
    daycnt[(e["t"].date().isoformat(), e["terr"])] += 1
with io.open(str(OUTDIR / "base_day.csv"), "w", encoding="utf-8-sig",
             newline="") as fh:
    wr = csv.writer(fh, delimiter=";")
    wr.writerow(["date", "territory", "events"])
    for k in sorted(daycnt):
        wr.writerow([k[0], k[1], daycnt[k]])

weekcnt = Counter()
for e in day:
    iso = e["t"].isocalendar()
    weekcnt[(e["terr"], "%d-W%02d" % (iso[0], iso[1]), e["ty"])] += 1
with io.open(str(OUTDIR / "base_week_v2.csv"), "w", encoding="utf-8-sig",
             newline="") as fh:
    wr = csv.writer(fh, delimiter=";")
    wr.writerow(["territory", "week", "type", "events"])
    for k in sorted(weekcnt):
        wr.writerow([k[0], k[1], k[2], weekcnt[k]])

radarcon = [e for e in evs if (not e["spec"])
            and anystatus(e, {"radar_private"})]
indepcon = [e for e in evs if (not e["spec"])
            and anystatus(e, {"independent_media"})]
insany = [e for e in evs if anystatus(e, {"insurance"})]

radarday = Counter()
for e in radarcon:
    if e["terr"] != "РФ (федеральный)":
        radarday[(e["t"].date().isoformat(), e["terr"])] += 1
indepday = Counter()
for e in indepcon:
    if e["terr"] != "РФ (федеральный)":
        indepday[(e["t"].date().isoformat(), e["terr"])] += 1
layerrows = []
for k, v in daycnt.items():
    layerrows.append([k[0], k[1], "official_base", v])
for k, v in radarday.items():
    layerrows.append([k[0], k[1], "radar", v])
for k, v in indepday.items():
    layerrows.append([k[0], k[1], "independent", v])
layerrows.sort(key=lambda r: (r[0], r[1], r[2]))
with io.open(str(OUTDIR / "layer_day.csv"), "w", encoding="utf-8-sig",
             newline="") as fh:
    wr = csv.writer(fh, delimiter=";")
    wr.writerow(["date", "territory", "layer", "events"])
    wr.writerows(layerrows)

print("== PINS ==")
print("messages", len(msgs))
print("events", len(evs), "territories", len({e["terr"] for e in evs}))
neopch = Counter()
for e in evs:
    if e["terr"] == "не определено":
        for c in e["ch"].split(","):
            neopch[c] += 1
print("neopred_events", sum(1 for e in evs if e["terr"] == "не определено"),
      neopch.most_common())
print("base_cls", len(basecls), "base_best", len(basebest),
      "gain", len(basebest) - len(basecls),
      "base_best_terr", len({e["terr"] for e in basebest}),
      "base_day", len(day), "day_terr", len({e["terr"] for e in day}),
      "day_rows", len(daycnt))
print("domain", min(e["t"] for e in day).date(),
      max(e["t"] for e in day).date())
print("neopred_base_best", sum(1 for e in basebest if e["terr"] == "не определено"),
      "neopred_day", sum(1 for e in day if e["terr"] == "не определено"))
print("federal_in_base_best", sum(1 for e in basebest if e["terr"] == "РФ (федеральный)"),
      "insurance_in_base_best", sum(1 for e in basebest if "страховой" in e["terr"]))
print("week_rows", len(weekcnt), "week_sum", sum(weekcnt.values()),
      "week_territory_pairs", len({(k[0], k[1]) for k in weekcnt}),
      "iso_weeks", len({k[1] for k in weekcnt}),
      "W00", sum(1 for k in weekcnt if k[1].endswith("W00")))
print("radar_concrete", len(radarcon), "indep_concrete", len(indepcon),
      "insurance_any", len(insany))
radarnonfed = [e for e in radarcon if e["terr"] != "РФ (федеральный)"]
indepnonfed = [e for e in indepcon if e["terr"] != "РФ (федеральный)"]
print("radar_nonfed_events", len(radarnonfed),
      "radar_nonfed_day_pairs", len({(e["t"].date().isoformat(), e["terr"]) for e in radarnonfed}))
print("indep_nonfed_events", len(indepnonfed),
      "indep_nonfed_day_pairs", len({(e["t"].date().isoformat(), e["terr"]) for e in indepnonfed}))
print("layer_rows", len(layerrows),
      "layer_sum", sum(r[3] for r in layerrows))
print("layer_official_rows", sum(1 for r in layerrows
                                 if r[2] == "official_base"),
      "layer_radar_rows", sum(1 for r in layerrows if r[2] == "radar"),
      "layer_indep_rows", sum(1 for r in layerrows
                              if r[2] == "independent"))
print("layer_radar_neopred_rows", sum(1 for r in layerrows
                                      if r[2] == "radar"
                                      and r[1] == "не определено"))
print("== TERRITORY COUNTS base_day ==")
for t, v in Counter(e["terr"] for e in day).most_common():
    print("terr", t, v)
print("== TYPES base_day ==")
for t, v in Counter(e["ty"] for e in day).most_common():
    print("type", t, v)
print("== MONTHS base_day ==")
monthcnt = Counter((e["t"].year, e["t"].month) for e in day)
for k in sorted(monthcnt):
    print("month", k[0], k[1], monthcnt[k],
          round(monthcnt[k] / monthrange(k[0], k[1])[1], 1))
print("== QUARTERS base_day ==")
qcnt = Counter((e["t"].year, (e["t"].month - 1) // 3 + 1) for e in day)
for k in sorted(qcnt):
    print("quarter", k[0], "Q%d" % k[1], qcnt[k])
print("== REGIME 30.05.2026 ==")
cut = date(2026, 5, 30)
bef = [e for e in day if e["t"].date() < cut]
aft = [e for e in day if e["t"].date() >= cut]
bd = (cut - min(e["t"].date() for e in day)).days
ad = (max(e["t"].date() for e in day) - cut).days + 1
print("before", len(bef), bd, round(len(bef) / bd, 2),
      "after", len(aft), ad, round(len(aft) / ad, 2))
print("avg_2026_jan_may",
      round(sum(monthcnt.get((2026, m), 0) for m in range(1, 6))
            / (31 + 28 + 31 + 30 + 31), 2))
print("avg_2026_jun_nov",
      round(sum(monthcnt.get((2026, m), 0) for m in range(6, 12))
            / (30 + 31 + 31 + 30 + 31 + 27), 2))
print("== BEST-LAYER DETAIL ==")
clsr = [e for e in evs if e["cls"] == "radar" and anystatus(e, official)]
print("cls_radar_with_official", len(clsr))
print("cls_radar_with_official_in_base",
      sum(1 for e in clsr if (not e["spec"]) and e["ty"] != "прочее"))
print("cls_radar_with_official_spec", sum(1 for e in clsr if e["spec"]),
      "other", sum(1 for e in clsr if e["ty"] == "прочее"))
clso = [e for e in evs if e["cls"] == "other" and anystatus(e, official)]
print("cls_other_with_official", len(clso),
      "in_base", sum(1 for e in clso if (not e["spec"])
                     and e["ty"] != "прочее"))
gain = Counter(e["terr"] for e in basebest)
gain.subtract(Counter(e["terr"] for e in basecls))
print("gain_top10", gain.most_common(10))
print("== FEDERAL 6 ==")
for e in basebest:
    if e["terr"] == "РФ (федеральный)":
        print("fed", e["t"].strftime("%Y-%m-%d %H:%M"), e["ty"], e["ch"],
              e["n"], e["text"][:100].replace("\n", " "))
print("== LAYERS DETAIL ==")
neoprad = Counter()
for e in radarcon:
    if e["terr"] == "не определено":
        for c in e["ch"].split(","):
            neoprad[c] += 1
print("radar_neopred_event_channels", neoprad.most_common())
print("insurance_events")
for e in insany:
    print("ins", e["t"].strftime("%Y-%m-%d %H:%M"), e["terr"], e["ty"],
          "spec" if e["spec"] else "concr", e["ch"],
          e["text"][:70].replace("\n", " "))
print("== REBUILD26 / T00 ==")
with io.open(str(STEND / "tdlib" / "channels.csv"), encoding="utf-8-sig") as fh:
    regrows = list(csv.DictReader(fh, delimiter=";"))
first26 = [r["username"] for r in regrows[:26]]
msgs26 = tdev.load_messages(DATATG, usernames=first26)
evs26 = tdev.cluster(msgs26)
bb26 = [e for e in evs26 if (not e["spec"]) and e["ty"] != "прочее"
        and anystatus(e, official)]
day26 = [e for e in bb26 if e["terr"] != "РФ (федеральный)"
         and "страховой" not in e["terr"]]
print("ev26", len(evs26), "base_cls26", len(tdev.base_events(evs26)),
      "base_best26", len(bb26), "day26", len(day26),
      "terr26", len({e["terr"] for e in day26}))
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"],
           str(e["n"]), e["text"][:150]] for e in evs26]
ref = []
with io.open(str(PROJECT / "work" / "series" / "events.csv"),
             encoding="utf-8-sig") as fh:
    for r in csv.DictReader(fh, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"],
                    r["channels"], r["n_messages"], r["text"]])
print("T00_rows_equal", rows26 == ref, len(rows26), len(ref))
print("== V1-TERRITORIES MECHANISM ==")
new29 = [r["username"] for r in regrows[26:]]
keep = dict(tdtt.DEFAULT)
for u in new29:
    del tdtt.DEFAULT[u]
msgs1 = tdev.load_messages(DATATG)
evs1 = tdev.cluster(msgs1)
bb1 = [e for e in evs1 if (not e["spec"]) and e["ty"] != "прочее"
       and anystatus(e, official)]
day1 = [e for e in bb1 if e["terr"] != "РФ (федеральный)"
        and "страховой" not in e["terr"]]
print("v1terr_messages", len(msgs1), "v1terr_events", len(evs1))
print("v1terr_base_cls", len(tdev.base_events(evs1)),
      "v1terr_base_best", len(bb1))
print("v1terr_basebest_neopred", sum(1 for e in bb1
                                    if e["terr"] == "не определено"))
print("v1terr_basecls_neopred", sum(1 for e in tdev.base_events(evs1)
                                    if e["terr"] == "не определено"))
print("v1terr_day", len(day1),
      "v1terr_day_neopred", sum(1 for e in day1
                                if e["terr"] == "не определено"))
print("v1terr_saratov_day", sum(1 for e in day1
                                if e["terr"] == "Саратовская область"))
print("v1terr_base_best_territories", len({e["terr"] for e in bb1}))
tdtt.DEFAULT.clear()
tdtt.DEFAULT.update(keep)
print("== OLD19 v1(26ch) -> v2(55ch) day comparison ==")
day26cnt = Counter(e["terr"] for e in day26)
daycnt2 = Counter(e["terr"] for e in day)
for t in sorted(day26cnt):
    print("cmp", t, day26cnt[t], daycnt2.get(t, 0),
          daycnt2.get(t, 0) - day26cnt[t])
print("== DONE ==")

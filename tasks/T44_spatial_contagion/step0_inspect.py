"""T44 step 0: аудит входов. Пишет отчёт в inspect.txt (UTF-8), не в консоль."""
import csv, collections, datetime, os, sys

BASE = os.path.dirname(os.path.abspath(__file__))
PROJ = os.path.abspath(os.path.join(BASE, "..", ".."))
DAY = os.path.join(PROJ, "work", "index2", "base2_day.csv")
WK = os.path.join(PROJ, "work", "index2", "sync_weekly.csv")

out = []
def p(*a):
    out.append(" ".join(str(x) for x in a))

rows = list(csv.DictReader(open(DAY, encoding="utf-8-sig"), delimiter=";"))
p("base2_day: rows=%d" % len(rows))
terr = sorted({r["territory"] for r in rows})
p("territories=%d" % len(terr))
cnt = collections.Counter()
for r in rows:
    cnt[r["territory"]] += int(r["events"])
for t in terr:
    p("  %-55r rows=%5d events=%6d" % (t, sum(1 for r in rows if r["territory"] == t), cnt[t]))
p("events total=%d" % sum(cnt.values()))

dates = sorted({r["date"] for r in rows})
p("date range %s .. %s, distinct dates=%d" % (dates[0], dates[-1], len(dates)))
span = (datetime.date.fromisoformat(dates[-1]) - datetime.date.fromisoformat(dates[0])).days + 1
p("calendar span days=%d -> coverage of dates=%.3f" % (span, len(dates) / span))

# ISO week aggregation, Monday start
def iso(d):
    y, w, _ = datetime.date.fromisoformat(d).isocalendar()
    return "%dW%03d" % (y, w)

wsum = collections.Counter()
wterr = collections.defaultdict(collections.Counter)
for r in rows:
    w = iso(r["date"])
    wsum[w] += int(r["events"])
    wterr[w][r["territory"]] += int(r["events"])

wrows = list(csv.DictReader(open(WK, encoding="utf-8-sig"), delimiter=";"))
p("sync_weekly rows=%d first=%s last=%s sum=%d" % (
    len(wrows), wrows[0]["week"], wrows[-1]["week"], sum(int(x["events"]) for x in wrows)))
p("my weekly sum=%d, distinct weeks=%d" % (sum(wsum.values()), len(wsum)))
p("weeks only in mine: %s" % sorted(set(wsum) - {x["week"] for x in wrows})[:5])
p("weeks only in sync: %s" % sorted({x["week"] for x in wrows} - set(wsum))[:5])

diff = []
for x in wrows:
    w = x["week"]
    if wsum.get(w, 0) != int(x["events"]):
        diff.append((w, int(x["events"]), wsum.get(w, 0)))
p("weeks with mismatch=%d" % len(diff))
for d in diff[:15]:
    p("   %s sync=%d mine=%d" % d)

# which territories explain the 73-event gap?
gap_tot = sum(wsum.values()) - sum(int(x["events"]) for x in wrows)
p("total gap=%d" % gap_tot)
p("per-territory totals (all):")
for t in terr:
    p("   %-50s %6d" % (t, cnt[t]))
open(os.path.join(BASE, "inspect.txt"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print("ok")

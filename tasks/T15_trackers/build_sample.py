import csv
import glob
import json
import re
from datetime import datetime
from pathlib import Path

pages = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\pages_trackers")
out = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\tracker_sample.csv")

rows = []


def iso(ts):
    return datetime.utcfromtimestamp(ts).isoformat() + "Z"


def clean(s):
    return re.sub(r"\s+", " ", s or "").strip()


liveFiles = [pages / "bpla.live" / "api_region_RU-BEL.json"] + sorted(
    glob.glob(str(pages / "bpla.live" / "api" / "region_*.json"))
)
for fp in liveFiles:
    d = json.loads(Path(fp).read_text(encoding="utf-8"))
    region = d.get("id", "")
    for ev in (d.get("events") or [])[:8]:
        rows.append({
            "source": "bpla.live",
            "datetime": iso(ev["ts"]),
            "region": region,
            "etype": ev.get("type", ""),
            "text": clean(ev.get("raw_text", "")),
            "url": ev.get("url", ""),
        })


def flight(text):
    parts = re.findall(r"self\.__next_f\.push\(\[1,\s*\"(.*?)\"\]\)", text, re.S)
    dec = []
    for p in parts:
        try:
            dec.append(json.loads('"' + p + '"'))
        except Exception:
            dec.append(p)
    return "".join(dec)


alertFiles = [pages / "bplaalert.ru" / "region_belgorod.html"] + sorted(
    glob.glob(str(pages / "bplaalert.ru" / "region_*.html"))
)
incPat = re.compile(
    r'\{"id":"([^"]+)","regionId":"([^"]+)","kind":"([^"]+)","at":"([^"]+)",'
    r'"text":"(.*?)","source":"(.*?)","districtId":"([^"]*)"\}'
)
seenIds = set()
for fp in alertFiles:
    t = Path(fp).read_text(encoding="utf-8", errors="replace")
    f = flight(t)
    region = re.search(r"region/([a-z0-9-]+)", str(fp))
    slug = region.group(1) if region else ""
    n = 0
    for m in incPat.finditer(f):
        iid, rid, kind, at, text, source, district = m.groups()
        if iid in seenIds or n >= 6:
            continue
        seenIds.add(iid)
        text = text.replace("\\n", "\n").replace('\\"', '"')
        rows.append({
            "source": "bplaalert.ru",
            "datetime": at,
            "region": rid,
            "etype": kind,
            "text": clean(text),
            "url": "https://bplaalert.ru/region/" + (rid or slug),
        })
        n += 1

with out.open("w", encoding="utf-8-sig", newline="") as fh:
    w = csv.DictWriter(fh, fieldnames=["source", "datetime", "region", "etype", "text", "url"], delimiter=";")
    w.writeheader()
    for r in rows:
        w.writerow(r)

print("rows:", len(rows))
print("by source:", {s: sum(1 for r in rows if r["source"] == s) for s in ("bpla.live", "bplaalert.ru")})
print("etype live:", sorted(set(r["etype"] for r in rows if r["source"] == "bpla.live")))
print("etype alert:", sorted(set(r["etype"] for r in rows if r["source"] == "bplaalert.ru")))
print("regions live:", len(set(r["region"] for r in rows if r["source"] == "bpla.live")))
print("regions alert:", len(set(r["region"] for r in rows if r["source"] == "bplaalert.ru")))

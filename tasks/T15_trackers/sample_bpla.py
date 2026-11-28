import json
import time
import urllib.request
from pathlib import Path

base = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\pages_trackers\bpla.live\api")
base.mkdir(parents=True, exist_ok=True)
regions = ["RU-VOR", "RU-STA", "RU-TUL", "RU-KDA", "RU-LEN", "RU-ZAB", "RU-SVE", "RU-MOS", "RU-NIZ", "RU-SAK", "RU-CHU", "RU-MAG"]
ua = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
alltypes = {}
allsrc = {}
summary = []
for code in regions:
    url = "https://bpla.live/api/region/" + code
    req = urllib.request.Request(url, headers=ua)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
    except Exception as e:
        summary.append((code, "ERR", str(e)))
        continue
    (base / ("region_" + code + ".json")).write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    evs = data.get("events", [])
    ts = sorted(e["ts"] for e in evs)
    types = {}
    srcs = {}
    for e in evs:
        types[e["type"]] = types.get(e["type"], 0) + 1
        srcs[e["source"]] = srcs.get(e["source"], 0) + 1
        alltypes[e["type"]] = 1
        allsrc[e["source"]] = 1
    import datetime
    d0 = datetime.datetime.utcfromtimestamp(ts[0]).isoformat() if ts else ""
    d1 = datetime.datetime.utcfromtimestamp(ts[-1]).isoformat() if ts else ""
    summary.append((code, len(evs), d0, d1, types, srcs))
    time.sleep(1.5)

out = []
for s in summary:
    out.append(str(s))
out.append("ALL TYPES: " + ",".join(sorted(alltypes)))
out.append("ALL SOURCES: " + ",".join(sorted(allsrc)))
(base.parent / "sample_analysis.txt").write_text("\n".join(out), encoding="utf-8")
print("done", len(summary))

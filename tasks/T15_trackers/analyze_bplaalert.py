import glob
import json
import re
from pathlib import Path

base = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\pages_trackers\bplaalert.ru")
out = []


def flight(html_text):
    parts = re.findall(r"self\.__next_f\.push\(\[1,\s*\"(.*?)\"\]\)", html_text, re.S)
    decoded = []
    for p in parts:
        try:
            decoded.append(json.loads('"' + p + '"'))
        except Exception:
            decoded.append(p)
    return "".join(decoded)


for name in ["region_belgorod.html", "index.html", "page_regions", "page_channels", "page_airports", "page_fires", "page_about", "page_nearby"]:
    p = base / name
    if not p.exists():
        continue
    t = p.read_text(encoding="utf-8", errors="replace")
    f = flight(t)
    ids = re.findall(r'"id":"([^"]+)"', f)
    ats = re.findall(r'"at":"([^"]+)"', f)
    kinds = re.findall(r'"kind":"([^"]+)"', f)
    srcs = re.findall(r'"source":"([^"]+)"', f)
    districts = re.findall(r'"districtId":"([^"]*)"', f)
    out.append("=== %s ===" % name)
    out.append("flight ids: %d, at: %d, kinds: %s" % (len(ids), len(ats), sorted(set(kinds))[:12]))
    if ats:
        out.append("at range: %s -> %s" % (min(ats), max(ats)))
    out.append("sources: %d %s" % (len(set(srcs)), sorted(set(srcs))[:12]))
    out.append("districts sample: %s" % sorted(set(districts))[:8])
    months = re.findall(r'"(20\d\d-\d\d)":"?(\d+)"?', f)
    out.append("monthly: %s" % months[:15])
    out.append("")

(base / "bplaalert_analysis.txt").write_text("\n".join(out), encoding="utf-8")
print("ok")

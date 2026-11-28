import json
import re
import time
import urllib.request
from pathlib import Path

base = Path(r"D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\ukrosint\pages_trackers\bplaalert.ru")
ua = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
out = []


def get(url):
    req = urllib.request.Request(url, headers=ua)
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "replace")


def flight(t):
    parts = re.findall(r"self\.__next_f\.push\(\[1,\s*\"(.*?)\"\]\)", t, re.S)
    dec = []
    for p in parts:
        try:
            dec.append(json.loads('"' + p + '"'))
        except Exception:
            dec.append(p)
    return "".join(dec)


regions = ["belgorod-oblast", "voronezh-oblast", "kursk-oblast", "rostov-oblast", "tula-oblast", "lipetsk-oblast", "saratov-oblast", "moscow", "kaliningrad-oblast", "sevastopol"]
for r in regions:
    url = "https://bplaalert.ru/region/" + r
    try:
        t = get(url)
    except Exception as e:
        out.append("%s ERR %s" % (r, e))
        continue
    (base / ("region_" + r + ".html")).write_text(t, encoding="utf-8")
    f = flight(t)
    ats = re.findall(r'"at":"([^"]+)"', f)
    kinds = re.findall(r'"kind":"([^"]+)"', f)
    srcs = re.findall(r'"source":"([^"]+)"', f)
    m = re.search(r'"level":(\d+)', f)
    stats = re.findall(r'([А-Яа-яЁёA-Za-z ]{2,30})</span><span[^>]*>([\d,\s]+)</span>', t)
    months = sorted(set(re.findall(r'"(2026-\d\d)"', f)))
    months_html = sorted(set(re.findall(r'(2026-\d\d)\s*</', t)))
    out.append("%s | incidents=%d | at %s..%s | kinds=%s | level=%s | srcs=%d | months=%s | stats=%s" % (
        r, len(ats), min(ats) if ats else "-", max(ats) if ats else "-",
        sorted(set(kinds)), m.group(1) if m else "-", len(set(srcs)), months, months_html))
    time.sleep(1.2)

t = get("https://bplaalert.ru/radar/moskva-i-moskovskaya-oblast")
(base / "page_radar_moskva.html").write_text(t, encoding="utf-8")
rf = flight(t)
out.append("radar-moskva flight len=%d ids=%d" % (len(rf), len(re.findall(r'"id":"', rf))))
t = get("https://bplaalert.ru/nearby")
(base / "page_nearby2.html").write_text(t, encoding="utf-8")

(base / "regions_probe.txt").write_text("\n".join(out), encoding="utf-8")
print("ok")

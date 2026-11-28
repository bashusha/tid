import csv
import io
import json
import re
import time
import urllib.error
import urllib.request
from pathlib import Path

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0 Safari/537.36"}
PROJECT = Path(__file__).resolve().parents[2]
UKR = PROJECT / "work" / "ukrosint"
PAGES = UKR / "pages_trackers"
OUT = UKR / "access_trackers.tsv"


def get(url, binary=False):
    req = urllib.request.Request(url, headers=UA)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            body = r.read()
            return r.status, r.geturl(), body
    except urllib.error.HTTPError as e:
        return e.code, url, b""
    except Exception as e:
        return None, url, ("ERR " + str(e)).encode()


def titleOf(htmlText):
    m = re.search(r"<title>(.*?)</title>", htmlText, re.S)
    return (m.group(1).strip()[:120] if m else "")


def probeDomain(url):
    status, final, body = get(url)
    text = body.decode("utf-8", "replace") if isinstance(body, bytes) else ""
    return status, final, titleOf(text), len(body)


def bplaApi():
    status, final, body = get("https://bpla.live/api/region/RU-BEL")
    info = "no"
    if status == 200:
        try:
            d = json.loads(body.decode("utf-8", "replace"))
            info = "yes /api/region/<RU-XXX>: events=%d series=%d types=%s" % (
                len(d.get("events", [])), len(d.get("series", [])),
                ",".join(sorted({e.get("type", "") for e in d.get("events", [])})))
        except Exception:
            info = "http-200-not-json"
    return status, info


def bplaalertRegion():
    status, final, body = get("https://bplaalert.ru/region/belgorod-oblast")
    info = "no"
    if status == 200:
        text = body.decode("utf-8", "replace")
        pushes = re.findall(r'self\.__next_f\.push\(\[1,\s*"(.*?)"\]\)', text, re.S)
        dec = []
        for p in pushes:
            try:
                dec.append(json.loads('"' + p + '"'))
            except Exception:
                dec.append(p)
        joined = "".join(dec)
        count = len(re.findall(r'"kind":"(drone|missile|watch|all_clear)"', joined))
        apiStatus, apiFinal, apiBody = get("https://bplaalert.ru/api/stats")
        info = "html-incidents=%d api=/api/* status=%s (401 closed)" % (count, apiStatus)
    return status, info


def kommersantRss():
    status, final, body = get("https://www.kommersant.ru/rss/corp.xml")
    info = "rss-404"
    if status == 200:
        text = body.decode("utf-8", "replace")
        items = len(re.findall(r"<item>", text))
        digests = len(re.findall(r"к утру", text))
        info = "rss corp.xml items=%d morning-digests=%d" % (items, digests)
    return status, info


def main():
    rows = []
    for url in ("https://bpla.live/", "https://bplaalert.ru/", "https://www.kommersant.ru/"):
        status, final, title, size = probeDomain(url)
        domain = re.sub(r"^https?://", "", url).strip("/")
        rows.append([domain, status, final, title, size])
        time.sleep(1.5)
    liveStatus, liveApi = bplaApi()
    time.sleep(1.5)
    alertStatus, alertApi = bplaalertRegion()
    time.sleep(1.5)
    kmStatus, kmRss = kommersantRss()
    UKR.mkdir(parents=True, exist_ok=True)
    with io.open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter="\t", lineterminator="\n")
        w.writerow(["domain", "http_status", "final_domain", "title", "api", "archive", "period", "fields", "note"])
        w.writerow(["bpla.live", liveStatus, "bpla.live (Vercel/Next.js ISR cache 600s)", rows[0][3], liveApi,
                    "partly: latest-100 events/region + 90d series via GET /api/region/<RU-XXX>; limit/offset/before ignored (ISR prerender); RSS and global /api/events = 404",
                    "events window 7d(busy regions)-6mo(quiet); series 90 days; homepage totals 35240 events across 60 regions; db larger than api exposes",
                    "event: id;ts;region_id;source;type;raw_text;url | series: day;count;types",
                    "63 region codes RU-XXX; 7 types strike/intercept/damage/declared/cleared/closure/overflight; 13 sources incl telegram-governor, meduza, liveuamap, mash-family; UI en, texts ru (clean utf-8); robots Allow; CORS *; license not stated"])
        w.writerow(["bplaalert.ru", alertStatus, "bplaalert.ru (Next.js turbopack/Caddy)", rows[1][3], alertApi,
                    "no: /region/<slug> prerenders latest-50 incidents only; ?before/?page ignored; sitemap 96 urls (88 regions+sections); no date routes; /api/* 401 + robots Disallow /api/",
                    "prerender ~1-2d active regions (50 incidents); db since 2026-07 (first observed); monthly stats + total counters per region",
                    "incident: id;regionId;kind(drone/missile/watch/all_clear);at;text;source;districtId | region: status{level,note,updatedAt}; districts counts; monthly stats",
                    "api access by agreement only (owner email on /channels); public: html pages, /data/ru-regions.geojson (85), /api/vapid; /channels speed rating quotable with attribution; /airports Rosaviatsia restrictions; /fires NASA FIRMS; license: citation with attribution ok, bulk/api by agreement"])
        w.writerow(["www.kommersant.ru", kmStatus, "www.kommersant.ru (Nuxt SSR/QRATOR)", rows[2][3],
                    "partly: GET /api/recent-news (10 items, ~50min window); search needs POST /api/search/search-docs + token + yandex captcha (out of GET rules); /v1/* = 404",
                    "yes: GET rss /rss/corp.xml (digests), /rss/news.xml (715 items ~3d), /rss/main.xml, /rss/regions/*.xml; /archive/news ssr by date; doc pages open",
                    "rss news.xml covers ~3 days; corp.xml 121 items incl 6 morning digests 20-26.11.2026 (doc 9114346 9127063 9127277 9127752 9129867 9130949)",
                    "rss item: publishedAt;category;title;link.url | doc page: h1;doc-body paragraphs (region/event/source per paragraph);datePublished",
                    "daily morning digest 'What is known about UAV attacks on regions of Russia by morning' ~08-12 msk; headlines vary (use corp.xml not title pattern); no paywall on digests (full text open); (c) AO Kommersant - pointers/confirmation only, no bulk"])
    print(OUT)
    print("bpla.live api:", liveApi)
    print("bplaalert.ru:", alertApi)
    print("kommersant:", kmRss)


main()

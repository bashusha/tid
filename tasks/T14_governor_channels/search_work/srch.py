#!/usr/bin/env python
# -*- coding: utf-8 -*-
import re
import ssl
import sys
import time
import urllib.parse
import urllib.request

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120",
      "Accept-Language": "ru-RU,ru;q=0.9"}


def get(u):
    req = urllib.request.Request(u, headers=UA)
    return urllib.request.urlopen(req, timeout=30, context=CTX).read().decode("utf-8", "replace")


def out(tag, users):
    sys.stdout.write(tag + " -> " + ",".join(sorted(users)) + "\n")
    sys.stdout.flush()


def ddg_lite(q):
    t = get("https://lite.duckduckgo.com/lite/?q=" + urllib.parse.quote(q))
    return set(re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", t))


def ddg_html(q):
    t = get("https://duckduckgo.com/html/?q=" + urllib.parse.quote(q))
    return set(re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", t))


def google(q):
    t = get("https://www.google.com/search?q=" + urllib.parse.quote(q) + "&num=20&hl=ru")
    users = set(re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", t))
    users |= set(re.findall(r"t\.me%2F([A-Za-z0-9_]{4,})", t))
    return users


def bing(q):
    t = get("https://www.bing.com/search?q=" + urllib.parse.quote(q) + "&setlang=ru")
    return set(re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", t))


def jina_yep(q):
    t = get("https://r.jina.ai/https://yep.com/web?q=" + urllib.parse.quote(q))
    return set(re.findall(r"t\.me/(?:s/)?([A-Za-z0-9_]{4,})", t))


def lyzem(q):
    h = get("https://lyzem.com/search?f=groups&per-page=100&q=" + urllib.parse.quote(q))
    return set(re.findall(r'href="https://t\.me/([A-Za-z0-9_]+)"', h))


ENGINES = {"ddg_lite": ddg_lite, "ddg_html": ddg_html, "google": google,
           "bing": bing, "yep": jina_yep, "lyzem": lyzem}

if __name__ == "__main__":
    engine = sys.argv[1]
    fn = ENGINES[engine]
    for q in sys.argv[2:]:
        try:
            out(engine.upper() + "[" + q + "]", fn(q))
        except Exception as e:
            sys.stdout.write("ERR[" + q + "] " + type(e).__name__ + " " + str(e)[:120] + "\n")
            sys.stdout.flush()
        time.sleep(4)

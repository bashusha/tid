#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Проверка Telegram-каналов: только GET https://t.me/<u> и /s/<u>.

Запуск:
    python -I tools/tg_probe.py <out.json> <u1> <u2> ...
    python -I tools/tg_probe.py <out.json> --file users.txt
"""
import io
import json
import re
import ssl
import subprocess
import sys
import time
import urllib.request

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def get(url):
    p = subprocess.run(["curl", "-sL", "--max-time", "25",
                        "-A", UA, "-w", "\n@@%{http_code}", url],
                       capture_output=True)
    txt = p.stdout.decode("utf-8", "replace")
    code = txt.rsplit("@@", 1)[-1].strip()
    return txt.rsplit("\n@@", 1)[0], code


def one(u):
    html, code = get("https://t.me/%s" % u)
    title = re.search(r'<meta property="og:title" content="([^"]*)"', html)
    desc = re.search(r'tgme_page_description[^>]*>(.*?)</div>', html, re.S)
    extra = re.search(r'tgme_page_extra">([^<]*)', html)
    d = re.sub(r"\s+", " ", desc.group(1)).strip() if desc else ""
    s, scode = get("https://t.me/s/%s" % u)
    dates = re.findall(r'<time datetime="([^"]*)"', s)
    posts = len(re.findall(r'tgme_widget_message ', s))
    rkn = ("да" if re.search(r"gosuslugi\.ru/snet|rkn\.gov\.ru|"
                             r"Роскомнадзор", d, re.I) else "нет")
    exists = bool(title) and "Telegram: Contact" not in title.group(1)
    return {
        "username": u,
        "http": code,
        "exists": exists,
        "title": title.group(1) if title else "",
        "desc": d,
        "subscribers": extra.group(1).strip() if extra else "",
        "last_post": dates[-1][:10] if dates else "",
        "posts": posts,
        "rkn": rkn,
        "preview_http": scode,
    }


def main():
    out = sys.argv[1]
    rest = sys.argv[2:]
    if rest and rest[0] == "--file":
        users = [l.strip() for l in io.open(rest[1], encoding="utf-8")
                 if l.strip()]
    else:
        users = rest
    rows = []
    for u in users:
        r = one(u)
        rows.append(r)
        print("%s %s %s %s" % (u, r["http"], r["subscribers"],
                               r["last_post"]), file=sys.stderr)
        time.sleep(0.7)
    json.dump(rows, io.open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
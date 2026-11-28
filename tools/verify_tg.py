#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Проверка телеграм-каналов по списку username.

Запуск:
    python -I tools/verify_tg.py operativno31 gubernator_46 ...
    python -I tools/verify_tg.py --file users.txt
"""
import io
import re
import ssl
import sys
import urllib.request

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/120"
CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        return r.read().decode("utf-8", "replace")


def one(u):
    try:
        t = fetch("https://t.me/%s" % u)
    except Exception as e:  # noqa: BLE001
        return [u, "ERR", type(e).__name__, "", "", "", ""]
    title = re.search(r'<meta property="og:title" content="([^"]*)"', t)
    desc = re.search(r'tgme_page_description[^>]*>([^<]*)', t)
    extra = re.search(r'tgme_page_extra">([^<]*)', t)
    s = fetch("https://t.me/s/%s" % u)
    dates = re.findall(r'<time datetime="([^"]*)"', s)
    n = len(re.findall(r'tgme_widget_message ', s))
    d = (desc.group(1) if desc else "")
    rkn = "да" if "gosuslugi.ru/snet" in d else "нет"
    return [u, "OK", (title.group(1) if title else "-")[:60],
            (extra.group(1).strip() if extra else ""),
            dates[-1][:10] if dates else "-", str(n), rkn]


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass
    args = sys.argv[1:]
    users = []
    if "--file" in args:
        p = args[args.index("--file") + 1]
        users = [l.strip() for l in io.open(p, encoding="utf-8") if l.strip()]
    else:
        users = [a for a in args if not a.startswith("--")]
    print("username\tstatus\ttitle\tsubscribers\tlast\tposts\trkn_link")
    for u in users:
        print("\t".join(one(u)))


if __name__ == "__main__":
    main()
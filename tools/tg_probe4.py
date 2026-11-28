#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Финальная проверка каналов: подписчики/описание с /s/, только GET."""
import io
import json
import re
import subprocess
import sys

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def get(url):
    p = subprocess.run(["curl", "-sL", "--max-time", "20", "-A", UA, url],
                       capture_output=True)
    return p.stdout.decode("utf-8", "replace")


def one(u):
    s = get("https://t.me/s/%s" % u)
    t = re.search(r'<meta property="og:title" content="([^"]*)"', s)
    d = re.search(r'<meta property="og:description" content="([^"]*)"', s)
    title = t.group(1) if t else ""
    exists = bool(title) and not title.startswith("Telegram: Contact")
    subs = ""
    m = re.search(r'counter_value">([^<]*)</span>\s*<span class="counter_type">([^<]*)<', s)
    if m:
        subs = m.group(1) + " " + m.group(2)
    dates = re.findall(r'<time datetime="([^"]*)"', s)
    desc = d.group(1) if d else ""
    rkn = "да" if re.search(r"gosuslugi\.ru/snet|rkn\.gov\.ru|Роскомнадзор",
                            desc, re.I) else "нет"
    return {"username": u, "exists": exists, "title": title,
            "subscribers": subs, "desc": desc,
            "last_post": dates[-1][:10] if dates else "",
            "posts": len(re.findall(r'tgme_widget_message ', s)),
            "rkn": rkn, "preview": "200"}


def main():
    users = sys.argv[2:]
    rows = [one(u) for u in users]
    json.dump(rows, io.open(sys.argv[1], "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
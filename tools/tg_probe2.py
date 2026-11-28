#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Проверка username в Telegram (только GET).

Запуск:
    python -I tools/tg_probe2.py <out.json> --file users.txt
Для существующих делает второй запрос https://t.me/<u> за подписчиками/описанием.
"""
import io
import json
import re
import subprocess
import sys
import time

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")


def get(url):
    p = subprocess.run(["curl", "-sL", "--max-time", "20", "-A", UA, url],
                       capture_output=True)
    return p.stdout.decode("utf-8", "replace")


def probe(u):
    s = get("https://t.me/s/%s" % u)
    t = re.search(r'<meta property="og:title" content="([^"]*)"', s)
    title = t.group(1) if t else ""
    exists = bool(title) and not title.startswith("Telegram: Contact")
    dates = re.findall(r'<time datetime="([^"]*)"', s)
    posts = len(re.findall(r'tgme_widget_message ', s))
    rec = {"username": u, "exists": exists, "title": title,
           "subscribers": "", "desc": "", "last_post": "",
           "posts": posts, "rkn": "нет"}
    if not exists:
        return rec
    h = get("https://t.me/%s" % u)
    d = re.search(r'tgme_page_description[^>]*>(.*?)</div>', h, re.S)
    e = re.search(r'tgme_page_extra">([^<]*)', h)
    rec["desc"] = re.sub(r"\s+", " ", d.group(1)).strip() if d else ""
    rec["subscribers"] = e.group(1).strip() if e else ""
    rec["last_post"] = dates[-1][:10] if dates else ""
    if re.search(r"gosuslugi\.ru/snet|rkn\.gov\.ru|Роскомнадзор", rec["desc"],
                 re.I):
        rec["rkn"] = "да"
    return rec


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
        r = probe(u)
        rows.append(r)
        if r["exists"]:
            print("HIT %s | %s | %s | %s" % (u, r["title"],
                                             r["subscribers"],
                                             r["last_post"]), file=sys.stderr)
        time.sleep(0.25)
    json.dump(rows, io.open(out, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("total %d, hits %d" % (len(rows),
                                 sum(1 for r in rows if r["exists"])),
          file=sys.stderr)


if __name__ == "__main__":
    main()
#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Загрузка файлов манифеста. Только GET. Ничего не удаляет.

Запуск:  python -I fetch.py <manifest.json> <data_root> [category ...]
<data_root> — data/ua_budget. Повторный запуск докачивает пропущенное
(существующий файл с размером > 1000 байт считается загруженным).
"""
import io
import json
import os
import subprocess
import sys
import time

MIN_OK = 1000


def log(msg):
    sys.stdout.write(msg + "\n")
    sys.stdout.flush()


def size_of(path):
    try:
        return os.path.getsize(path)
    except OSError:
        return -1


def fetch(url, dest):
    cmd = ["curl", "-sS", "-k", "-L", "--max-time", "180",
           "--retry", "2", "--retry-delay", "3",
           "-o", dest, "-w", "%{http_code}", url]
    try:
        out = subprocess.run(cmd, capture_output=True, text=True, timeout=240)
    except subprocess.TimeoutExpired:
        return "timeout", -1
    code = (out.stdout or "").strip().splitlines()[-1] if out.stdout.strip() else "000"
    return code, size_of(dest)


def main():
    manifest, data_root = sys.argv[1], sys.argv[2]
    only = set(sys.argv[3:])
    with io.open(manifest, encoding="utf-8") as fh:
        items = json.load(fh)
    log_path = os.path.join(data_root, "fetch.log")
    logf = io.open(log_path, "a", encoding="utf-8")
    done = fail = skip = 0
    for n, it in enumerate(items, 1):
        cat = it["category"]
        if only and cat not in only:
            continue
        d = os.path.join(data_root, cat)
        if not os.path.isdir(d):
            os.makedirs(d)
        dest = os.path.join(d, it["filename"])
        if size_of(dest) > MIN_OK:
            skip += 1
            continue
        code, size = fetch(it["url"], dest)
        ok = code == "200" and size > MIN_OK
        if ok:
            done += 1
        else:
            fail += 1
        line = "%s\t%s\t%s\t%s\t%s\n" % (
            time.strftime("%Y-%m-%dT%H:%M:%S"), cat, code, size, it["filename"])
        logf.write(line)
        logf.flush()
        log("[%d/%d] %s %s -> %s (%s b)" % (n, len(items), cat, code, it["filename"], size))
    logf.close()
    log("итог: скачано %d, пропущено %d, ошибок %d" % (done, skip, fail))


if __name__ == "__main__":
    main()
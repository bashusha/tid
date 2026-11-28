#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Безопасная распаковка скачанных архивов. Ничего не удаляет.

Запуск:  python -I extract.py <data_root>
<data_root> — data/ua_budget. Для каждого архива создаётся каталог <категория>/<имя>/.
Имена файлов внутри архива приводятся из cp437 в utf-8 (у Минфина нет UTF-8 флага),
записи с «..» и абсолютные пути отбрасываются.
"""
import io
import os
import sys
import zipfile

MAGIC_7Z = b"7z\xbc\xaf\x27\x1c"
SEVENZ = r"D:\Soft\7Zip\7z.exe"


def fix_name(raw, flag_bits):
    if flag_bits & 0x800:
        return raw
    try:
        return raw.encode("cp437").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        return raw


def safe_target(root, name):
    name = name.replace("\\", "/")
    parts = [p for p in name.split("/") if p not in ("", ".", "..")]
    if not parts or ":" in parts[0]:
        return None
    dest = os.path.join(root, *parts)
    base = os.path.abspath(root)
    target = os.path.abspath(dest)
    if target != base and not target.startswith(base + os.sep):
        return None
    return dest


def unzip(path, outdir):
    z = zipfile.ZipFile(path)
    for info in z.infolist():
        name = fix_name(info.filename, info.flag_bits)
        dest = safe_target(outdir, name)
        if dest is None:
            continue
        if info.is_dir():
            if not os.path.isdir(dest):
                os.makedirs(dest)
            continue
        parent = os.path.dirname(dest)
        if parent and not os.path.isdir(parent):
            os.makedirs(parent)
        with z.open(info) as src, io.open(dest, "wb") as dst:
            dst.write(src.read())
    return len(z.namelist())


def main():
    root = sys.argv[1]
    for cat in sorted(os.listdir(root)):
        catdir = os.path.join(root, cat)
        if not os.path.isdir(catdir) or cat == "catalog":
            continue
        for fn in sorted(os.listdir(catdir)):
            if not fn.lower().endswith(".zip"):
                continue
            path = os.path.join(catdir, fn)
            stem = fn[:-4]
            if stem.lower().endswith(".zip"):
                stem = stem[:-4]
            outdir = os.path.join(catdir, stem)
            if os.path.isdir(outdir) and os.listdir(outdir):
                print("skip  %s" % fn)
                continue
            with io.open(path, "rb") as fh:
                magic = fh.read(4)
            os.makedirs(outdir, exist_ok=True)
            if magic == MAGIC_7Z:
                rc = os.system('"%s" x -y -o"%s" "%s" >nul 2>&1'
                               % (SEVENZ, outdir, path))
                print("7z    %s -> rc=%d" % (fn, rc))
            elif magic == b"PK\x03\x04":
                n = unzip(path, outdir)
                print("zip   %s -> %d записей" % (fn, n))
            else:
                # не архив: уже готовый файл (CSV и т.п.) — переносим как есть
                dest = os.path.join(outdir, fn[:-4] if fn.lower().endswith(".zip") else fn)
                with io.open(path, "rb") as src, io.open(dest, "wb") as dst:
                    dst.write(src.read())
                print("file  %s -> %s" % (fn, os.path.basename(dest)))


if __name__ == "__main__":
    main()
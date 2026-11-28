#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка манифеста загрузки из сохранённых ответов CKAN (data.gov.ua).

Запуск:  python -I build_manifest.py <catalog_dir> <out_manifest.json>
<catalog_dir> — каталог с pkg_<uuid>.json (package_show), скачанный ранее.
Ничего не скачивает и не удаляет.
"""
import io
import json
import os
import sys

# uuid пакета -> (категория, префикс имени файла)
PACKAGES = {
    "b4de5e06-a2de-49b6-93b6-e0781f3d19ee": ("laws", "law"),
    "a288e662-ec25-4831-80d5-0166125c31f9": ("drafts", "draft"),
    "a13276d3-8991-414e-9103-130b8af5f400": ("exec_monthly", "exec"),
}


def slug(url):
    tail = url.rstrip("/").split("/")[-1]
    if not tail:
        tail = url.rstrip("/").split("/")[-2]
    return tail[:80]


def main():
    cat_dir, out_path = sys.argv[1], sys.argv[2]
    items = []
    for uuid, (category, prefix) in PACKAGES.items():
        path = os.path.join(cat_dir, "pkg_%s.json" % uuid)
        with io.open(path, encoding="utf-8") as fh:
            pkg = json.load(fh)["result"]
        for i, res in enumerate(pkg["resources"], 1):
            url = res.get("url") or ""
            if not url:
                continue
            name = "%s_%02d_%s.zip" % (prefix, i, slug(url))
            items.append({
                "category": category,
                "package": uuid,
                "package_title": pkg["title"],
                "title": res.get("name"),
                "format": res.get("format"),
                "url": url,
                "filename": name,
            })
    with io.open(out_path, "w", encoding="utf-8") as fh:
        fh.write(json.dumps(items, ensure_ascii=False, indent=1))
    print("manifest items: %d -> %s" % (len(items), out_path))
    by_cat = {}
    for it in items:
        by_cat[it["category"]] = by_cat.get(it["category"], 0) + 1
    for k in sorted(by_cat):
        print("  %s: %d" % (k, by_cat[k]))


if __name__ == "__main__":
    main()
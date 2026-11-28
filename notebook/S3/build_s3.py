#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка S3.ipynb из cells/ (конвенция S1/S2, решение 66/67).

Запуск (из корня стенда):
    .venv/Scripts/python.exe -I projects/2026-11_ru-terrorism/notebook/S3/build_s3.py
"""
import io
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = HERE / "cells"
OUT = HERE / "S3_compare.ipynb"

PLAN = [
    ("md", "s3_md0.md"),
    ("md", "s3_md1.md"),
    ("code", "s3_import1.py"),
    ("code", "s3_load1.py"),
    ("md", "s3_md2.md"),
    ("code", "s3_plot1.py"),
    ("code", "s3_plot2.py"),
    ("md", "s3_md2b.md"),
    ("code", "s3_plot3.py"),
    ("md", "s3_md4.md"),
    ("code", "s3_load2.py"),
    ("code", "s3_plot4.py"),
    ("md", "s3_md5.md"),
    ("code", "s3_load3.py"),
    ("code", "s3_plot5.py"),
    ("md", "s3_md3.md"),
]


def md(text):
    return {"cell_type": "markdown", "id": new_id(), "metadata": {}, "source": text}


def code(text):
    return {"cell_type": "code", "execution_count": None, "id": new_id(), "metadata": {},
            "outputs": [], "source": text}


def new_id():
    import uuid
    return uuid.uuid4().hex[:8]


def main():
    cells = []
    for kind, name in PLAN:
        p = CELLS / name
        if not p.exists():
            continue
        src = io.open(p, encoding="utf-8").read()
        cells.append(md(src) if kind == "md" else code(src))
    nb = {
        "cells": cells,
        "metadata": {
            "kernelspec": {"display_name": "Python 3 (.venv стенда — plotly 7.2)",
                           "language": "python", "name": "python3"},
            "language_info": {"name": "python", "version": "3.11"},
        },
        "nbformat": 4, "nbformat_minor": 5,
    }
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("собран", OUT, len(cells), "ячеек")


if __name__ == "__main__":
    main()
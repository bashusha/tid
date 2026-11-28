#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка BUDGET.ipynb из cells/ (сеттер, решение 102/103)."""
import io
import json
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = HERE / "cells"
OUT = HERE / "BUDGET.ipynb"
PLAN = [
    ("md", "bud_md_intro.md"), ("md", "bud_md_sec1.md"),
    ("code", "bud_import1.py"), ("code", "bud_load1.py"),
    ("md", "bud_md_sec2.md"), ("code", "bud_plot1.py"),
    ("md", "bud_md_sec3.md"), ("code", "bud_plot2.py"),
    ("md", "bud_md_sec4.md"), ("code", "bud_plot3.py"),
    ("md", "bud_md_sec5.md"), ("code", "bud_trend.py"),
    ("md", "bud_md_end.md"),
]


def main():
    cells = []
    for kind, name in PLAN:
        src = io.open(CELLS / name, encoding="utf-8").read()
        cells.append({"cell_type": "markdown" if kind == "md" else "code",
                      "id": uuid.uuid4().hex[:8], "metadata": {},
                      **({"execution_count": None, "outputs": []} if kind == "code" else {}),
                      "source": src})
    nb = {"cells": cells,
          "metadata": {"kernelspec": {"display_name": "Python 3 (.venv стенда)",
                                      "language": "python", "name": "python3"},
                       "language_info": {"name": "python", "version": "3.11"}},
          "nbformat": 4, "nbformat_minor": 5}
    with io.open(OUT, "w", encoding="utf-8") as f:
        json.dump(nb, f, ensure_ascii=False, indent=1)
    print("собран", OUT.name, len(cells), "ячеек")


if __name__ == "__main__":
    main()

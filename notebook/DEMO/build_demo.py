#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сборка DEMO.ipynb (сеттер; порядок разделов — решение 125)."""
import io
import json
import uuid
from pathlib import Path

HERE = Path(__file__).resolve().parent
CELLS = HERE / "cells"
OUT = HERE / "DEMO.ipynb"

PLAN = [
    ("md", "dmo_md_intro.md"), ("md", "dmo_md_glossary.md"),
    # подготовка: импорты и пути
    ("md", "dmo_md_import1_pre.md"), ("code", "dmo_import1.py"), ("code", "dmo_lib.py"),
    # 1. Источники
    ("md", "dmo_md_sources.md"), ("code", "dmo_load12.py"), ("code", "dmo_plot16.py"),
    # 2. Данные
    ("md", "dmo_md_sec1.md"),
    ("md", "dmo_md_load1_pre.md"), ("code", "dmo_load1.py"),
    ("md", "dmo_md_prep1_pre.md"), ("code", "dmo_prep1.py"), ("md", "dmo_md_prep1_post.md"),
    ("md", "dmo_md_moscow.md"),
    ("md", "dmo_md_plot1_pre.md"), ("code", "dmo_plot1.py"), ("md", "dmo_md_plot1_post.md"),
    ("md", "dmo_md_plot2_pre.md"), ("code", "dmo_plot2.py"), ("md", "dmo_md_plot2_post.md"),
    # 3. Частота
    ("md", "dmo_md_sec2.md"),
    ("md", "dmo_md_load2_pre.md"), ("code", "dmo_load2.py"),
    ("md", "dmo_md_plot3_pre.md"), ("code", "dmo_plot3.py"), ("md", "dmo_md_plot3_post.md"),
    ("code", "dmo_plot19.py"),
    ("md", "dmo_md_load5_pre.md"), ("code", "dmo_load5.py"),
    ("md", "dmo_md_plot7_pre.md"), ("code", "dmo_plot7.py"), ("md", "dmo_md_plot7_post.md"),
    # 4. Модели
    ("md", "dmo_md_sec3.md"), ("md", "dmo_md_metrics.md"), ("md", "dmo_md_scale.md"),
    ("md", "dmo_md_lab_pre.md"),
    ("code", "dmo_lab0.py"),
    ("md", "dmo_md_lab1_pre.md"), ("code", "dmo_lab1.py"),
    ("md", "dmo_md_lab2_pre.md"), ("code", "dmo_lab2.py"),
    ("md", "dmo_md_lab3_pre.md"), ("code", "dmo_lab3.py"),
    ("md", "dmo_md_plot21_pre.md"), ("code", "dmo_plot21.py"),
    ("code", "dmo_plot22.py"),
    ("md", "dmo_md_hawkes.md"), ("code", "dmo_hawkes.py"), ("code", "dmo_hawkes_pred.py"),
    ("code", "dmo_load10.py"), ("code", "dmo_plot13.py"),
    ("md", "dmo_md_sec4.md"), ("code", "dmo_plot8.py"),
    # 5. Точки изменения
    ("md", "dmo_md_sec8.md"), ("md", "dmo_md_sec5.md"),
    ("code", "dmo_load6.py"), ("code", "dmo_plot9.py"),
    ("md", "dmo_md_external.md"), ("code", "dmo_load8.py"), ("code", "dmo_plot11.py"), ("code", "dmo_struct.py"),
    ("md", "dmo_md_sec5b.md"), ("code", "dmo_difftbl.py"),
    # 6. Отраслевой слой
    ("md", "dmo_md_sec9.md"), ("code", "dmo_load9.py"),
    ("code", "dmo_plot12.py"), ("code", "dmo_plot15.py"),
    # 7. Области
    ("md", "dmo_md_regions.md"), ("code", "dmo_load13.py"), ("code", "dmo_plot17.py"),
    ("code", "dmo_map.py"),
    # 8. Индустрия
    ("md", "dmo_md_industry.md"),
    # 9. Сценарии + бюджет
    ("md", "dmo_md_sec12.md"), ("code", "dmo_load11.py"), ("code", "dmo_plot14.py"),
    ("md", "dmo_md_sec7.md"), ("code", "dmo_load7.py"), ("code", "dmo_plot10.py"),
    ("md", "dmo_md_sec7b.md"), ("code", "dmo_load15.py"), ("code", "dmo_plot20.py"),
    # 10. Ограничения
    ("md", "dmo_md_sec10b.md"), ("code", "dmo_loadmsg.py"),
    ("code", "dmo_plotmsg.py"), ("md", "dmo_md_dmg.md"), ("code", "dmo_load_dmg.py"),
    ("code", "dmo_plot_dmg.py"),
    ("md", "dmo_md_forecast.md"),
    ("md", "dmo_md_end.md"),
]


def new_id():
    return uuid.uuid4().hex[:8]


def main():
    cells, missing = [], []
    for kind, name in PLAN:
        p = CELLS / name
        if not p.exists():
            missing.append(name)
            continue
        src = io.open(p, encoding="utf-8").read()
        if kind == "md":
            cells.append({"cell_type": "markdown", "id": new_id(), "metadata": {}, "source": src})
        else:
            cells.append({"cell_type": "code", "execution_count": None, "id": new_id(),
                          "metadata": {}, "outputs": [], "source": src})
    if missing:
        raise SystemExit("СТОП: нет файлов: %s" % missing)
    nb = {"cells": cells,
          "metadata": {"kernelspec": {"display_name": "Python 3 (.venv стенда)",
                                      "language": "python", "name": "python3"},
                       "language_info": {"name": "python", "version": "3.11"}},
          "nbformat": 4, "nbformat_minor": 5}
    io.open(OUT, "w", encoding="utf-8").write(json.dumps(nb, ensure_ascii=False, indent=1))
    print("собран", OUT.name, len(cells), "ячеек")


if __name__ == "__main__":
    main()

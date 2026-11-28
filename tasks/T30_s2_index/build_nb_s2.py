#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T30. Сборка исполненного ноутбука notebook/S2/S2_index.ipynb.

Ячейки-исходники: notebook/S2/cells/s2_*.py (по одной на метку v1).
Сборка программная (nbformat), исполнение nbclient на ядре .venv стенда.
Запуск: .venv/Scripts/python.exe -I tasks/T30_s2_index/build_nb_s2.py
(или build_s2.py --nb).
"""
import hashlib
import os
import sys
from pathlib import Path

import nbformat
from nbclient import NotebookClient

try:
    import asyncio
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
except AttributeError:
    pass

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
STEND = PROJECT.parents[1]
CELLS = PROJECT / "notebook" / "S2" / "cells"
NB_PATH = PROJECT / "notebook" / "S2" / "S2_index.ipynb"

for _bad in ("PYTHONHOME", "PYTHONPATH"):
    os.environ.pop(_bad, None)
_VENV_SCRIPTS = str(Path(sys.executable).resolve().parent)
os.environ["PATH"] = _VENV_SCRIPTS + os.pathsep + os.environ.get("PATH", "")

INTRO = """# Блок S2 «Индекс частоты» — страхование терроризма и диверсий (РФ)

Исполненный ноутбук блока S2 (v1, 28.11.2026). База — контур **events2**
(T29, решение 71): событие = кластер (территория + тип + окно 30 мин), содержащий
≥1 «хорошее» сообщение — **алерт ИЛИ итог атаки** (official, ¬spec, ¬прочее).
Старый danger-контур (`work/series2/base_day.csv`, 9 159) заморожен и остаётся
только для сверки.

**Индекс-событие** = base2 с `ty ∈ {бпла, ракетная}` (решение заказчика).
Остальные типы (эвакуация, минирование, перекрытие) остаются в данных, но в
индекс не входят. Федеральный и страховой контуры исключены ещё в `base_events2`.

**Что делает блок:** дневной и недельный ряды по субъектам; переключатель типов;
агрегация «Крым и Севастополь» (наше решение, не административное деление);
слоты под добавочные ряды (ukr, аэропорты, ACLED); открывающий тест
синхронизации break'ов (суммарный недельный ряд + глаз-приор 2024-08 и
2026-05-30); фрагментный слой H6 (структура, не модели).

Ячейки: `s2.import1` → `s2.load1` → `s2.prep1` → `s2.check1` → `s2.save1` →
`s2.plot1` → `s2.plot2` → `s2.plot3` (все v1). Полный stdout — в output ячеек.
"""

MD = {
"s2.import1": """### # s2.import1 v1. Импорты, пути, параметры

**Что делаем.** stdlib (`csv`, `io`, `json`, `math`, `datetime`, `pathlib`),
pandas и Plotly (`graph_objects`, `make_subplots`); поиск каталога проекта от cwd
ядра (в ноутбуке `__file__` недоступен); константы блока: индексные типы,
агрегация Крыма, глаз-приор, допуски, пины T29.

**Ключевые параметры.** `INDEX_TYPES = (бпла, ракетная)`; `CRIMEA_AGG =
«Крым и Севастополь»`; `EYE_PRIOR = 2024-08-01, 2026-05-30`; допуск между рядами
±1 неделя, к глазу ±1 месяц (решение 72); порог «малого промежутка» фрагмента
3 дня.""",

"s2.load1": """### # s2.load1 v1. Загрузка контура events2

**Что делаем.** `tdlib.events2.load_messages2` (55 каналов, danger + класс
«итог») → `cluster2` (кластеры территория+тип+30 мин) → `base_events2`
(¬spec, ¬прочее, только official-каналы, без федерального/страхового).

**Пины T29 (решение 74).** msgs2 77 858; events2 62 052; base2 **17 432** /
**36 территорий**; Москва **1 215**, МО 6; Крым 529 + Севастополь 334 = **863**.""",

"s2.prep1": """### # s2.prep1 v1. Таблицы блока и ряды для синхронизации

**Что делаем.**

- `base2_day` — (date, territory, events): все события базы; «Крым и Севастополь»
  = 529 + 334 = 863 (сырые ряды `work/series2` не меняются — агрегация обратима).
- `base2_week` — (territory, week, type, events): ISO-недели (isocalendar,
  понедельник первый, W00 нет), все типы.
- `index_types` — (type, events): только индексные типы.
- `sync_weekly` — (week, events): суммарный недельный ряд индекса по всем
  территориям (MSK, понедельник).
- radar-слой (`layer_day`, layer = radar) и аэропорты
  (`airport_closures` → эпизоды по неделям, дубликаты не считаем) — ряды для
  теста синхронизации.
- фрагменты H6 — кластеры дней территории с промежутками ≤ 3 дней; атрибуты
  start/end/duration/events/n_types/type_mix/n_active_days/gap_after_days.

**Слоты (структура, без данных).** `air_reg` — словарь (регион, неделя) для
аэропортов (episode → регион×неделя, регион из `entities.csv`); слоты `ukr`
(объектный уровень) и `ACLED` (ветвь 2) в этой версии не заполняются.""",

"s2.check1": """### # s2.check1 v1. Инварианты блока

**Что делаем.** Проверяем пины (base2 17 432 / 36; Москва 1 215; МО 6; Крым+Сев
863; месяцы 2026), равенство индекса пересчёту по типам, ISO-недели без W00,
≥150 недель в `sync_weekly`, отсутствие федерального/страхового/«не определено»,
≥100 фрагментов и сумму событий фрагментов.""",

"s2.save1": """### # s2.save1 v1. Артефакты на диск

**Что делаем.** Пишем пять CSV в `work/index2/` (utf-8-sig, `;`, `\\n`).

**Поля.** `base2_day.csv` — `date;territory;events`; `base2_week.csv` —
`territory;week;type;events`; `index_types.csv` — `type;events`;
`sync_weekly.csv` — `week;events`; `fragments.csv` —
`territory;start;end;duration_days;events;n_types;type_mix;n_active_days;gap_after_days`.""",

"s2.plot1": """### # s2.plot1 v1. Fig1 (Plotly): день и неделя

**Что делаем.** Дневной ряд индекса (тонкая линия) + скользящее среднее 7 дней
(толстая); ниже — суммарный недельный ряд. Вертикальные линии — глаз-приор
2024-08-01 и 2026-05-30.

**Актуарный смысл.** Дневной ряд — «частота» для тарифа; недельный — рабочая
единица теста синхронизации (мощность ~58 событий/неделю, точность ±1 неделя).""",

"s2.plot2": """### # s2.plot2 v1. Fig2 (Plotly): топ территорий и типовая структура

**Что делаем.** Топ-15 территорий (все типы) и месяцы по типам (stacked).

**Актуарный смысл.** Топ — концентрация риска (Белгород/Курск/Воронеж); типовая
структура показывает, что индекс (бпла + ракетная) — это ~99.6% базы, а
эвакуация/минирование/перекрытие — редкие типы, которые остаются в данных.""",

"s2.plot3": """### # s2.plot3 v1. Fig3 (Plotly): тест синхронизации break'ов

**Что делаем.** Формальный детектор break'ов (бинарная сегментация, mean-shift,
BIC-порог) применяется **одним и тем же алгоритмом** к трём рядам: алерты
(base2, индекс), radar (layer_day), аэропорты (airport_closures). Break'ы
сопоставляются с допуском ±1 неделя; глаз-приор 2024-08-01 и 2026-05-30 —
экспертный приор (±1 месяц).

**Исходы (решение 72в).** совпало → **внешнее**; только у нас → **внутреннее**;
только у них → **их артефакт**; мало мощности → **не определено**.""",

}

FINAL = """## Ограничения и переход к S3

- **Индекс = бпла + ракетная** (решение заказчика). Минирование (27),
  эвакуация (37), перекрытие (9) — в данных, вне индекса.
- **«Крым и Севастополь»** — наше решение, не административное деление; сырые
  ряды `work/series2` не изменены (обратимость).
- **Федеральный/страховой** исключены в `base_events2` (T29).
- **Слоты** (ukr — объектный уровень, аэропорты — регион×неделя, ACLED —
  ветвь 2) описаны структурно, данными не заполнены.
- **Фрагменты (H6)** — структура для S3 (каденция, автокорреляция, кампании),
  модели здесь не строятся.
- **Тест синхронизации** — первый проход на суммарном недельном ряде; при
  расширении рядов (ACLED, ukr) допуск и агрегация подлежат пересмотру
  (решение 72а).

Дальше: S3 — банк моделей (Пуассон/NB на числа, длительности, каденция),
фрагментные модели, региональные change-points."""


def md_cell(text):
    return nbformat.v4.new_markdown_cell(text)


def code_cell(path):
    src = path.read_text(encoding="utf-8")
    if not src.endswith("\n"):
        src += "\n"
    return nbformat.v4.new_code_cell(src)


def build():
    nb = nbformat.v4.new_notebook()
    nb.metadata.update({
        "kernelspec": {"name": "python3",
                       "display_name": "Python 3 (.venv стенда — plotly 7.2)",
                       "language": "python"},
        "language_info": {"name": "python", "version": "3.10"},
    })
    nb.cells.append(md_cell(INTRO))
    order = [("s2.import1", "s2_import1"), ("s2.load1", "s2_load1"),
             ("s2.prep1", "s2_prep1"), ("s2.check1", "s2_check1"),
             ("s2.save1", "s2_save1"), ("s2.plot1", "s2_plot1"),
             ("s2.plot2", "s2_plot2"), ("s2.plot3", "s2_plot3")]
    for key, fname in order:
        nb.cells.append(md_cell(MD[key]))
        nb.cells.append(code_cell(CELLS / (fname + ".py")))
    nb.cells.append(md_cell(FINAL))
    return nb


def execute(nb):
    client = NotebookClient(
        nb, timeout=1800, kernel_name="python3",
        resources={"metadata": {"path": str(NB_PATH.parent)}})
    client.execute()
    return nb


LABELS = ["# s2.import1 v1", "# s2.load1 v1", "# s2.prep1 v1", "# s2.check1 v1",
          "# s2.save1 v1", "# s2.plot1 v1", "# s2.plot2 v1", "# s2.plot3 v1"]


def self_check(nb):
    errs = []
    codes = [c for c in nb.cells if c.cell_type == "code"]
    src = "\n".join("".join(c.get("source", [])) for c in codes)
    pos = -1
    for lab in LABELS:
        i = src.find(lab)
        if i < 0 or i <= pos:
            errs.append("метка/порядок: " + lab)
        else:
            pos = i
    if "домон" in src:
        errs.append("остался «домон»")
    if any(c.get("execution_count") is None for c in codes):
        errs.append("не все ячейки исполнены")
    plotly = sum(1 for c in codes if any(
        "application/vnd.plotly.v1+json" in (o.get("data") or {})
        for o in c.get("outputs", [])))
    if plotly < 3:
        errs.append("plotly-выводов %d < 3" % plotly)
    if len(codes) < 8:
        errs.append("code-ячеек %d < 8" % len(codes))
    return errs


def build_and_execute():
    print("[1/4] сборка + исполнение (nbclient, ядро .venv, cwd notebook/S2)")
    nb = build()
    execute(nb)
    nbformat.validate(nb)
    print("[2/4] nbformat validate: ok; cells %d (code %d)"
          % (len(nb.cells), sum(1 for c in nb.cells if c.cell_type == "code")))
    errs = self_check(nb)
    if errs:
        print("[3/4] SELF-CHECK FAILED:")
        for e in errs:
            print("  -", e)
        raise SystemExit(2)
    print("[3/4] self-check: метки, порядок, без «домон», plotly >= 3 - ok")
    nbformat.write(nb, NB_PATH)
    print("[4/4] written:", NB_PATH, "(%d байт)" % NB_PATH.stat().st_size)
    print("      sha256:", hashlib.sha256(NB_PATH.read_bytes()).hexdigest()[:16])


if __name__ == "__main__":
    build_and_execute()
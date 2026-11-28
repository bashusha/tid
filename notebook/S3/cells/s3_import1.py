# s3.import1 v1
import csv
import io
import json
import math
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def find_project():
    # в ноутбуке __file__ недоступен; старт — от cwd ядра (каталог ноутбука)
    starts = [Path.cwd().resolve()]
    try:  # при запуске ячейки как скрипта
        starts.append(Path(__file__).resolve())
    except NameError:
        pass
    for s in starts:
        for p in s.parents:
            if p.name == "2026-11_ru-terrorism":
                return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
STEND = PROJECT.parents[1]
CMP = PROJECT / "work" / "compare"
MODELS = PROJECT / "work" / "models"

if str(STEND) not in sys.path:
    sys.path.insert(0, str(STEND))

# порядок и подписи — как в банке (решение 87)
ORDER = ["poisson", "nb", "markov", "hawkes", "hier", "trends"]
LABEL = {
    "poisson": "Пуассон + режимные",
    "nb": "NB (отриц. биномиальное)",
    "markov": "Markov-switching (2 сост.)",
    "hawkes": "Hawkes (эксп. ядро)",
    "hier": "Иерархия Gamma-Poisson",
    "trends": "Тренд (линейный)",
}
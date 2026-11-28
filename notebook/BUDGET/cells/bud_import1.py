# bud.import1 v1
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots


def find_project():
    starts = [Path.cwd().resolve()]
    try:
        starts.append(Path(__file__).resolve())
    except NameError:
        pass
    for s in starts:
        for p in s.parents:
            if p.name == "2026-11_ru-terrorism":
                return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
BUD = PROJECT / "work" / "ua_budget"

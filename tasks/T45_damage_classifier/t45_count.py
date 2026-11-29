"""T45, шаг 0: инвентаризация входа (только чтение).

Считает сообщения класса «итог атаки» по годам, пишет сводку в файл.
Запуск: .venv/Scripts/python.exe -I t45_count.py <stand_root> <tg_root> <out_csv>
"""
import csv
import io
import sys
from collections import Counter
from pathlib import Path

stand = Path(sys.argv[1])
tg = Path(sys.argv[2])
out = Path(sys.argv[3])
sys.path.insert(0, str(stand))

from tdlib.events2 import KIND_ITAL, load_messages2  # noqa: E402

msgs = load_messages2(tg)
ital = [m for m in msgs if m["k"] == KIND_ITAL]
years = Counter(m["t"].strftime("%Y") for m in ital)
terr = Counter(m["terr"] for m in ital)
cls = Counter(m["cls"] for m in ital)

with io.open(out, "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["metric", "key", "value"])
    w.writerow(["total_all_classes", "", len(msgs)])
    w.writerow(["total_ital", "", len(ital)])
    for y in sorted(years):
        w.writerow(["ital_by_year", y, years[y]])
    for t, n in terr.most_common():
        w.writerow(["ital_by_territory", t, n])
    for c, n in cls.most_common():
        w.writerow(["ital_by_class", c, n])
print("ok", len(msgs), len(ital))
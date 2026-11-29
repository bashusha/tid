"""T45, шаг 1: стратифицированная выборка класса «итог атаки».

Входы read-only. Пишет только в каталог задания.
Запуск: .venv/Scripts/python.exe -I sample.py <stand_root> <tg_root> <out_dir>
"""
import csv
import io
import random
import sys
from pathlib import Path

stand = Path(sys.argv[1])
tg = Path(sys.argv[2])
outdir = Path(sys.argv[3])
sys.path.insert(0, str(stand))

from tdlib.events2 import KIND_ITAL, load_messages2  # noqa: E402

SEED = 20261129
PER_YEAR = 100
YEARS = ("2023", "2024", "2025", "2026")

msgs = [m for m in load_messages2(tg)
        if m["k"] == KIND_ITAL and m["t"].strftime("%Y") in YEARS]
by_year = {y: [m for m in msgs if m["t"].strftime("%Y") == y] for y in YEARS}

rng = random.Random(SEED)
sample = []
for y in YEARS:
    pool = sorted(by_year[y], key=lambda m: (m["t"], m["ch"], m["id"]))
    take = rng.sample(pool, PER_YEAR)
    take.sort(key=lambda m: m["t"])
    sample.extend(take)

with io.open(outdir / "sample_pool.csv", "w", encoding="utf-8", newline="") as fh:
    w = csv.writer(fh, delimiter=";")
    w.writerow(["idx", "year", "msg_id", "ch", "datetime", "territory", "cls", "spec", "text"])
    for i, m in enumerate(sample, 1):
        w.writerow([i, m["t"].strftime("%Y"), m["id"], m["ch"],
                    m["t"].strftime("%Y-%m-%d %H:%M"), m["terr"],
                    m["cls"], int(m["spec"]), m["text"].replace("\n", " ")])

with io.open(outdir / "sample_dump.txt", "w", encoding="utf-8") as fh:
    for i, m in enumerate(sample, 1):
        fh.write("### %d | %s | %s | %s | %s\n" % (
            i, m["t"].strftime("%Y-%m-%d %H:%M"), m["ch"], m["terr"], m["cls"]))
        fh.write(m["text"].strip() + "\n\n")

print("pool", len(msgs), "sample", len(sample))
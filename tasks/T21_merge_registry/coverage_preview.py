#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T21: coverage preview по registry v2 (для REPORT.md §4).

Сводка channels.csv v2 по default_territory (число каналов, разрез по статусам),
территории с >= 1 official каналом, сверка со списком 17 тёмных территорий
T19b REPORT §5. Запуск: python -I coverage_preview.py (из корня стенда).
"""
import csv
import io
from collections import Counter, defaultdict
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TDLIB = STEND / "tdlib"
TASK = PROJECT / "tasks" / "T21_merge_registry"

OFFICIAL = {"official_gov", "official_mchs"}

with io.open(TDLIB / "channels.csv", encoding="utf-8-sig", newline="") as fh:
    v2 = list(csv.DictReader(fh, delimiter=";"))

by_terr = defaultdict(lambda: Counter())
for r in v2:
    by_terr[r["default_territory"]][r["status"]] += 1

print("=== channels.csv v2: %d каналов" % len(v2))
print("по статусам:", dict(Counter(r["status"] for r in v2)))
print()
print("=== по default_territory (каналов; разрез status) ===")
for terr in sorted(by_terr, key=lambda t: (-sum(by_terr[t].values()), t)):
    c = by_terr[terr]
    print("%-32s %2d  %s" % (terr, sum(c.values()),
                             ", ".join("%s=%d" % kv for kv in sorted(c.items()))))

official_terrs = sorted(t for t, c in by_terr.items()
                        if c.get("official_gov") or c.get("official_mchs"))
print()
print("=== территории с >= 1 official каналом: %d ===" % len(official_terrs))
for t in official_terrs:
    print("  " + t)

# 17 тёмных территорий — REPORT T19b §5 (дословно)
DARK17 = ["Ивановская", "Ярославская", "Астраханская", "Пензенская",
          "Ульяновская", "Смоленская", "Оренбургская", "Новгородская",
          "Костромская", "Владимирская", "Псковская", "Свердловская",
          "Курганская", "ХМАО", "Архангельская", "ЯНАО", "Калининградская"]
terr_names = set(by_terr)
closed = [d for d in DARK17 if any(d in t for t in terr_names)]
still = [d for d in DARK17 if d not in closed]
print()
print("=== 17 тёмных (T19b §5): закрылось слиянием: %d ===" % len(closed))
print("закрылись:", closed if closed else "— ни одна")
print("остались тёмными (%d): %s" % (len(still), ", ".join(still)))

# территории, появившиеся в v2 относительно v1 (первые 26 строк)
v1_terrs = {r["default_territory"] for r in v2[:26]}
new_terrs = sorted(t for t in terr_names if t not in v1_terrs)
print()
print("=== территории v1: %d; новых названий в v2: %d ===" % (len(v1_terrs), len(new_terrs)))
print(", ".join(new_terrs))

# суммарное число сообщений в реестре (из reconciliation)
with io.open(TASK / "registry_reconciliation.csv", encoding="utf-8-sig",
             newline="") as fh:
    recon = list(csv.DictReader(fh, delimiter=";"))
total_rows = sum(int(r["messages_rows"]) for r in recon)
official_n = sum(1 for r in v2 if r["status"] in OFFICIAL)

out = io.open(TASK / "_coverage_preview.md", "w", encoding="utf-8")
w = out.write
w("channels.csv v2: %d каналов. По статусам: %s\n\n" % (
    len(v2), ", ".join("%s=%d" % kv for kv in
                       sorted(Counter(r["status"] for r in v2).items()))))
w("По default_territory (число каналов; разрез по статусам):\n\n")
w("| default_territory | каналов | official | radar | insurance | independent |\n")
w("|---|---|---|---|---|---|\n")
for terr in sorted(by_terr, key=lambda t: (-sum(by_terr[t].values()), t)):
    c = by_terr[terr]
    w("| %s | %d | %d | %d | %d | %d |\n" % (
        terr, sum(c.values()),
        c.get("official_gov", 0) + c.get("official_mchs", 0),
        c.get("radar_private", 0), c.get("insurance", 0),
        c.get("independent_media", 0)))
w("\nТерритории с >= 1 official каналом (official_gov/official_mchs): %d\n\n" % len(official_terrs))
w(", ".join(official_terrs) + "\n\n")
w("17 тёмных территорий (T19b REPORT §5) — закрылось слиянием: %d (%s)\n\n" % (
    len(closed), ", ".join(closed) if closed else "ни одна"))
w("Остались тёмными (%d): %s\n\n" % (len(still), ", ".join(still)))
w("Территорий в v1: %d; новых названий в v2: %d (%s)\n\n" % (
    len(v1_terrs), len(new_terrs), ", ".join(new_terrs)))
w("Суммарно сообщений в реестре v2 (по диску): %d\n\n" % total_rows)
w("official-каналов в v2: %d (official_gov=%d, official_mchs=%d)\n" % (
    official_n,
    sum(1 for r in v2 if r["status"] == "official_gov"),
    sum(1 for r in v2 if r["status"] == "official_mchs")))
out.close()
print("записано _coverage_preview.md")

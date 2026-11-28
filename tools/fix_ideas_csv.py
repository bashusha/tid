#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Сеттер: починить ideas_table.csv (K13/K14 ragged -> 11 полей).

Причина: воркер T22 использовал '; ' как перечислитель ВНУТРИ полей
(hypothesis K13, risk K13/K14) без кавычек -> csv.reader видит 17/15 полей
вместо 11. Реконструкция детерминирована:
  K13 (17): hyp=f[2:5] join ', '; refut=f[5]; disk=f[6]; miss=f[7];
            eff=f[8]; risk=f[9:14] join ', '; prio=f[14]; labor=f[15]; src=f[16]
  K14 (15, пустых нет): hyp/ refut/ disk/ miss — по одному,
            eff=f[6:8] (разошлось на '; ' перед «дизайн-основа»),
            risk=f[8:12] (4 пункта), prio=f[12], labor=f[13], src=f[14]
Разделитель внутри полей — ', ' (house rule K1-K12: без ';' внутри полей).
Оригинал сохраняется как ideas_table.ragged_backup.csv (ничего не удаляется).
"""
import csv
import io
import shutil
import sys
from pathlib import Path

CSV_PATH = Path(sys.argv[1]) if len(sys.argv) > 1 else \
    Path("projects/2026-11_ru-terrorism/tasks/T22_model_ideas/ideas_table.csv")


def main():
    with io.open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        rows = list(csv.reader(f, delimiter=";"))
    header, data = rows[0], rows[1:]
    assert len(header) == 11, "header != 11: %d" % len(header)

    out = [header]
    for row in data:
        if len(row) == 11:
            out.append(row)
            continue
        rid = row[0]
        if rid == "K13":
            # 17 полей: hyp=f[2:5] (перечисление ингредиентов через '; '),
            # refut/disk/miss/eff — по одному, risk=f[9:14] (5 пунктов)
            assert len(row) == 17, "K13 expected 17 fields, got %d" % len(row)
            assert row[14].strip() == "1", "K13 priority != 1: %r" % row[14]
            assert row[9].startswith("Тавтология"), "K13 risk[0] неожидан: %r" % row[9][:40]
            new = [row[0], row[1],
                   ", ".join(x.strip() for x in row[2:5]),
                   row[5], row[6], row[7], row[8],
                   ", ".join(x.strip() for x in row[9:14]),
                   row[14], row[15], row[16]]
        elif rid == "K14":
            # 15 полей, пустых нет: hyp/ refut/ disk/ miss — по одному,
            # eff=f[6:8] (разошлось на '; ' перед «дизайн-основа»),
            # risk=f[8:12] (4 пункта), prio=f[12], labor=f[13], src=f[14]
            assert len(row) == 15, "K14 expected 15 fields, got %d" % len(row)
            assert row[12].strip() == "2", "K14 priority != 2: %r" % row[12]
            assert row[6].startswith("Валидность"), "K14 eff[0] неожидан: %r" % row[6][:40]
            assert row[8].lstrip().startswith("Post-hoc"), "K14 risk[0] неожидан"
            new = [row[0], row[1], row[2], row[3], row[4], row[5],
                   ", ".join(x.strip() for x in row[6:8]),
                   ", ".join(x.strip() for x in row[8:12]),
                   row[12], row[13], row[14]]
        else:
            raise SystemExit("СТОП: неожиданная ragged-строка %s (%d полей)"
                             % (rid, len(row)))
        assert len(new) == 11, "реконструкция %s дала %d полей" % (rid, len(new))
        out.append(new)

    backup = CSV_PATH.with_name("ideas_table.ragged_backup.csv")
    shutil.copy2(CSV_PATH, backup)
    with io.open(CSV_PATH, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerows(out)

    # проверка
    with io.open(CSV_PATH, encoding="utf-8-sig", newline="") as f:
        chk = list(csv.reader(f, delimiter=";"))
    widths = set(len(x) for x in chk)
    print("backup:", backup.name)
    print("rows:", len(chk), "widths:", widths, "->", "CLEAN" if widths == {11} else "STILL RAGGED")
    for x in chk[1:]:
        if x[0] in ("K13", "K14"):
            print("---", x[0])
            for h, v in zip(header, x):
                print("  %-15s %s" % (h + ":", v[:120]))


if __name__ == "__main__":
    main()
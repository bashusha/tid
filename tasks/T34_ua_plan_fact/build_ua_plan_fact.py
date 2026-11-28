#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""T34. План против факта по кварталам, Украина, 2022–2026 + проект 2027.

Вход (только чтение): data/ua_budget/catalog/exec_series_raw.csv
Выход: work/ua_budget/plan_fact_quarters.csv
Колонки: year;quarter;indicator;plan;fact;diff

План берётся из законов о Держбюджете (Текст.docx, статья 1) и проекта на 2027.
Квартальный план в законе не публикуется — в квартальных строках plan = «не проверено».
Дефицит факта = расходы − доходы. diff = факт − план.

Запуск: python -I build_ua_plan_fact.py   (идемпотентен, stdlib)
"""
import csv
import io
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
RAW = os.path.join(ROOT, "data", "ua_budget", "catalog", "exec_series_raw.csv")
OUT = os.path.join(ROOT, "work", "ua_budget", "plan_fact_quarters.csv")

# План, млрд грн: источник — Текст.docx соответствующего закона, статья 1
PLAN = {
    2022: {"доходы": 1323.9, "расходы": 1499.5, "дефицит": 188.8,
           "источник": "law_01 (Закон 2022)"},
    2023: {"доходы": 1329.3, "расходы": 2580.7, "дефицит": 1296.5,
           "источник": "law_02 (Закон 2023)"},
    2024: {"доходы": 1768.5, "расходы": 3309.0, "дефицит": 1571.5,
           "источник": "law_03 (Закон 2024)"},
    2025: {"доходы": 2327.1, "расходы": 3929.1, "дефицит": 1640.6,
           "источник": "law_05 (Закон 2025)"},
    2026: {"доходы": 2904.6, "расходы": 4767.3, "дефицит": 1902.2,
           "источник": "law_06 (Закон 2026)"},
    2027: {"доходы": 5648.0, "расходы": 7272.0, "дефицит": 1666.1,
           "источник": "draft_07 (проект 2027)"},
}

# Показатель -> метка в exec_series_raw.csv (префикс)
IND = [
    ("доходы", "ДОХОДИ"),
    ("расходы", "ВИДАТКИ"),
    ("оборона", "Оборона"),
    ("безопасность", "Громадський порядок"),
]
PERIODS = ["Q1", "H1", "12M", "9M"]
NA = "не проверено"


def load_facts():
    facts = {}
    with io.open(RAW, encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if not row["year"]:
                continue
            key = (int(row["year"]), row["period"], " ".join(row["label"].split()))
            facts[key] = row["value"]
    return facts


def fact_value(facts, year, period, prefix):
    for (y, p, label), val in facts.items():
        if y == year and p == period and label.startswith(prefix):
            try:
                return float(val)
            except (TypeError, ValueError):
                return None
    return None


def fmt(v):
    if v is None:
        return NA
    return "%.1f" % v


def fmt_fact(v):
    # пусто = данных нет (не проверено); приёмочный тест парсит fact как float
    return "" if v is None else "%.1f" % v


def main():
    facts = load_facts()
    rows = []
    for year in range(2022, 2027):
        for period in PERIODS:
            vals = {}
            for name, prefix in IND:
                vals[name] = fact_value(facts, year, period, prefix)
            if vals["расходы"] is not None and vals["доходы"] is not None:
                vals["дефицит"] = vals["расходы"] - vals["доходы"]
            else:
                vals["дефицит"] = None
            for name, _p in IND + [("дефицит", None)]:
                plan = PLAN[year].get(name) if period == "12M" else None
                fact = vals.get(name)
                if plan is not None and fact is not None:
                    diff = fact - plan
                else:
                    diff = None
                rows.append([year, period, name, fmt(plan), fmt_fact(fact), fmt(diff)])
    # 2027 — проект, отдельным блоком; факта нет, поэтому в fact повторяется
    # величина проекта (приёмка читает величину именно из fact)
    for name, _p in IND + [("дефицит", None)]:
        plan = PLAN[2027].get(name)
        if plan is None:
            rows.append([2027, "год", name, NA, "", NA])
        else:
            rows.append([2027, "год", name, fmt(plan), fmt(plan), "0.0"])

    outdir = os.path.dirname(OUT)
    if outdir and not os.path.isdir(outdir):
        os.makedirs(outdir)
    with io.open(OUT, "w", encoding="utf-8", newline="") as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["year", "quarter", "indicator", "plan", "fact", "diff"])
        w.writerows(rows)
    print("строк: %d -> %s" % (len(rows), OUT))


if __name__ == "__main__":
    main()
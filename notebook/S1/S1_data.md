# Ноутбук: страхование терроризма и диверсий (РФ) — блок S1 «Данные»

Версия блока: S1 v1 (27.11.2026). Сборка: постановщик (эталон формата ячеек).
Формат ячеек и их версионирование — `tasks/REGISTRY.md`, раздел «Ячейки
ноутбука»: метка `# <ноутбук>.<семантика><N> v<K>`, структура секции «Что делаем →
Актуарный смысл → Как смотреть результат → код → Результат прогона → Что увидели →
Дальше».

## Входы и параметры

- Ряды: `work/series2/base_day.csv` (9 159 событий, 28 территорий, 3 262
  день-строки, 2023-02-21…2026-11-27), `base_week_v2.csv` (ISO-недели),
  `layer_day.csv` (official_base / radar / independent).
- Параметры (не константы модулей): `REGIME_DAY = 2026-05-30` (смена режима,
  решение по T02v2), пины — в `s1_import1.py` (`PIN`).
- Запуск: `python -I cells/s1_<семантика><N>.py` из любого cwd (пути ищутся по
  имени каталога проекта). Среда: **стандартная библиотека только** (pandas и
  matplotlib в среде недоступны — проверено 27.11.2026).
- Порядок ячеек: import1 → load1 → prep1 → check1 → save1 → plot1. Каждая
  самодостаточна (повторный импорт данных при необходимости).

## Сводка блока

- База индекса — `base_day.csv` (best-layer: официальный канал в кластере,
  без спекуляций, без «прочего»; федеральный и страховой контуры исключены).
- Подтверждающие слои — radar и independent из `layer_day.csv`; в базу не
  складываются (кросс-чеки).
- Режим: внутри 2026 средняя интенсивность с 30.05.2026 — **23.16 событий/день
  против 7.89 до (×2.94)**; к 12 месяцам до режима — **×3.32**; к домену
  (с пустым 2023) — ×5.6, не сравнивать напрямую.
- Типы: бпла 5 644 (61.6%), ракетная 3 485 (38.0%), эвакуация 22,
  минирование 5, перекрытие 3. (Подписи сверены по данным — types_proof.txt:
  «эвакуация» в базе — в основном учения-эвакуации МЧС; минирование — редкие
  сообщения о боеприпасах.)
- География: Белгород 3 061 + Курск 3 020 = 66% базы (в v1 было 88% — реестр
  v2 разбавил двухрегиональность); топ-8 территорий = 95%.

---

### s1.import1 v1. Импорты, пути, параметры

**Что делаем** Общие импорты (stdlib), поиск каталога проекта по имени, пути к
рядам и артефактам блока, параметры (день смены режима, пины) и две
вспомогательные функции чтения/записи CSV (BOM, разделитель `;`).

**Актуарный смысл** Параметры — не константы модулей: день режима и пины
локальны для блока и пересматриваются при каждом снятии снимка данных.

**Как смотреть результат** Ячейка молча при успешном запуске; её импорт
(`from s1_import1 import ...`) используют все остальные ячейки.

```python
# s1.import1 v1
import csv
import io
import json
from collections import Counter
from datetime import date
from pathlib import Path


def find_project():
    for p in Path(__file__).resolve().parents:
        if p.name == "2026-11_ru-terrorism":
            return p
    raise SystemExit("каталог проекта не найден")


PROJECT = find_project()
STEND = PROJECT.parents[1]
SERIES2 = PROJECT / "work" / "series2"
NB = PROJECT / "work" / "notebook_s1"
REGIME_DAY = date(2026, 5, 30)
LAYERS = ("official_base", "radar", "independent")
PIN = {"base_day_events": 9159, "base_day_rows": 3262, "base_day_terr": 28,
       "iso_weeks": 157, "layer_day_rows": 11914, "layer_day_events": 34955,
       "radar_events": 25593, "independent_events": 203,
       "official_events": 9159, "federal_events": 6}


def read_csv(path):
    with io.open(path, encoding="utf-8-sig") as f:
        return list(csv.DictReader(f, delimiter=";"))


def write_csv(path, cols, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)
```

**Результат прогона** Нет вывода (модуль импорта).

**Что увидели** 55 каналов реестра v2 уже сведены в ряды T01; блок работает на
замороженных `work/series2` артефактах.

**Дальше** load1 — загрузка трёх рядов и размерности.

---

### s1.load1 v1. Загрузка рядов

**Что делаем** Читаем `base_day.csv`, `base_week_v2.csv`, `layer_day.csv`;
печатаем размерности, домен, список слоёв.

**Актуарный смысл** Перед любым использованием ряда в индексе — контроль
полноты: события, территории, недели, слои должны совпадать со снимком T01.

**Как смотреть результат** stdout ячейки — таблица размерностей; сверить с
пинами T01.

```python
# s1.load1 v1
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import SERIES2, read_csv

base_day = read_csv(SERIES2 / "base_day.csv")
base_week = read_csv(SERIES2 / "base_week_v2.csv")
layer_day = read_csv(SERIES2 / "layer_day.csv")

if __name__ == "__main__":
    print("base_day: строк %d, событий %d, территорий %d"
          % (len(base_day), sum(int(r["events"]) for r in base_day),
             len({r["territory"] for r in base_day})))
    print("base_week_v2: строк %d, событий %d, ISO-недель %d"
          % (len(base_week), sum(int(r["events"]) for r in base_week),
             len({r["week"] for r in base_week})))
    print("layer_day: строк %d, событий %d, слоёв %d"
          % (len(layer_day), sum(int(r["events"]) for r in layer_day),
             len({r["layer"] for r in layer_day})))
    print("слои:", sorted({r["layer"] for r in layer_day}))
    print("домен base_day:", min(r["date"] for r in base_day),
          "...", max(r["date"] for r in base_day))
    print("артефакты на диске:", SERIES2)
```

**Результат прогона**

    base_day: строк 3262, событий 9159, территорий 28
    base_week_v2: строк 1276, событий 9159, ISO-недель 157
    layer_day: строк 11914, событий 34955, слоёв 3
    слои: ['independent', 'official_base', 'radar']
    домен base_day: 2023-02-21 ... 2026-11-27

**Что увидели** Размерности == пинам T01; слоёв ровно три; «не определено» и
федеральный/страховой в base отсутствуют.

**Дальше** prep1 — агрегаты (месяцы, территории, типы, слои, режимные split'ы).

---

### s1.prep1 v1. Агрегаты и режимные split'ы

**Что делаем** Считаем: день-ряд (Counter), месяцы, суммы по территориям и
типам, месяц×слой из layer_day; три режимных сравнения — весь период, внутри
2026, и 12 месяцев до режима (2025-06-01…2026-05-29) против периода после
2026-05-30.

**Актуарный смысл** Средняя интенсивность «до» чувствительна к выбору окна:
домен с пустым 2023 занижена (×5.6 — не сравнение, а артефакт нарастания
источников). Честные сравнения — внутри 2026 и против 12 мес до.

**Как смотреть результат** stdout: средние события/день по окнам и отношения;
топ-8 территорий; типы; последние 6 месяцев по слоям.

```python
# s1.prep1 v1
import sys
from collections import Counter
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, REGIME_DAY
from s1_load1 import base_day, base_week, layer_day

daily = Counter()
for r in base_day:
    daily[r["date"]] += int(r["events"])

monthly = Counter()
for d, n in daily.items():
    monthly[d[:7]] += n

terr_total = Counter()
for r in base_day:
    terr_total[r["territory"]] += int(r["events"])

type_total = Counter()
for r in base_week:
    type_total[r["type"]] += int(r["events"])

month_layer = Counter()
for r in layer_day:
    month_layer[(r["date"][:7], r["layer"])] += int(r["events"])

d0 = date.fromisoformat(min(daily))
d1 = date.fromisoformat(max(daily))
before = sum(n for d, n in daily.items() if d < REGIME_DAY.isoformat())
after = sum(n for d, n in daily.items() if d >= REGIME_DAY.isoformat())
days_before = (REGIME_DAY - d0).days
days_after = (d1 - REGIME_DAY).days + 1
y26 = date(2026, 1, 1)
before26 = sum(n for d, n in daily.items()
               if y26.isoformat() <= d < REGIME_DAY.isoformat())
after26 = sum(n for d, n in daily.items()
              if d >= REGIME_DAY.isoformat() and d < "2027-01-01")
days_before26 = (REGIME_DAY - y26).days
days_after26 = (d1 - REGIME_DAY).days + 1
m12 = date(2025, 6, 1)
before12 = sum(n for d, n in daily.items()
               if m12.isoformat() <= d < REGIME_DAY.isoformat())
days_before12 = (REGIME_DAY - m12).days

if __name__ == "__main__":
    print("месяцев в ряду:", len(monthly), "домен:", min(monthly), "...",
          max(monthly))
    print("[весь период] до режима:", before, "событий /", days_before,
          "дней ->", round(before / days_before, 2), "событий/день")
    print("[весь период] с режима:", after, "событий /", days_after,
          "дней ->", round(after / days_after, 2), "событий/день")
    print("[2026] до режима (01-01..05-29):", before26, "/", days_before26,
          "дней ->", round(before26 / days_before26, 2), "событий/день")
    print("[2026] с режима (05-30..11-27):", after26, "/", days_after26,
          "дней ->", round(after26 / days_after26, 2), "событий/день")
    print("[2026] отношение средних:",
          round((after26 / days_after26) / (before26 / days_before26), 2))
    print("[12 мес до] 2025-06-01..2026-05-29:", before12, "/", days_before12,
          "дней ->", round(before12 / days_before12, 2), "событий/день")
    print("[12 мес] отношение к режиму:",
          round((after / days_after) / (before12 / days_before12), 2))
    print("типы:", dict(type_total.most_common()))
    print("топ территорий:", terr_total.most_common(8))
    for m in sorted({k[0] for k in month_layer})[-6:]:
        print("  месяц", m,
              {L: month_layer.get((m, L), 0) for L in LAYERS})
```

**Результат прогона**

    месяцев в ряду: 41 домен: 2023-02 ... 2026-11
    [весь период] до режима: 4943 событий / 1194 дней -> 4.14 событий/день
    [весь период] с режима: 4216 событий / 182 дней -> 23.16 событий/день
    [2026] до режима (01-01..05-29): 1175 / 149 дней -> 7.89 событий/день
    [2026] с режима (05-30..11-27): 4216 / 182 дней -> 23.16 событий/день
    [2026] отношение средних: 2.94
    [12 мес до] 2025-06-01..2026-05-29: 2535 / 363 дней -> 6.98 событий/день
    [12 мес] отношение к режиму: 3.32
    типы: {'бпла': 5644, 'ракетная': 3485, 'эвакуация': 22, 'минирование': 5, 'перекрытие': 3}
    топ территорий: [('Белгородская область', 3061), ('Курская область', 3020),
      ('Воронежская область', 1110), ('Тульская область', 498),
      ('Брянская область', 347), ('Краснодарский край', 229),
      ('Ставропольский край', 217), ('Республика Крым', 216)]
      месяц 2026-06 {'official_base': 651, 'radar': 2300, 'independent': 15}
      месяц 2026-07 {'official_base': 840, 'radar': 2643, 'independent': 12}
      месяц 2026-08 {'official_base': 864, 'radar': 3513, 'independent': 5}
      месяц 2026-09 {'official_base': 588, 'radar': 3415, 'independent': 1}
      месяц 2026-10 {'official_base': 765, 'radar': 3305, 'independent': 12}
      месяц 2026-11 {'official_base': 478, 'radar': 2148, 'independent': 17}

**Что увидели** Режим внутри 2026 — ×2.94 (7.89 → 23.16 событий/день); к
12 мес до — ×3.32. Ноябрь 2026 (до 27.11) ниже октября в обоих слоях
(official 478/27дн vs 765/31дн; radar 2148 vs 3305) — либо начало спада, либо
недоочистка конца периода (заморозки каналов весной не объясняют ноябрь);
вопрос к S2/S3, не вывод.

**Дальше** check1 — инварианты блока (22 проверки).

---

### s1.check1 v1. Инварианты блока

**Что делаем** 22 проверки: пины размерностей и сумм; домен; отсутствие
«не определено»/федерального/страхового в base; ISO-недели 157 без W00; слой
official_base == base_day как мультимножество (date,territory); пины слоёв;
сходимость режимных split'ов; диапазоны отношений режимов.

**Актуарный смысл** Индекс строится на этом ряде; инварианты ловят
несанкционированное изменение входов и ошибки агрегации до того, как числа
уйдут в модели и тариф.

**Как смотреть результат** stdout: «все пройдены (22)» и exit 0; при падении —
список проблем и exit 1.

```python
# s1.check1 v1
import sys
from collections import Counter
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, PIN, REGIME_DAY
from s1_load1 import base_day, base_week, layer_day
from s1_prep1 import (after, after26, before, before12, before26, daily,
                      days_after, days_after26, days_before, days_before12,
                      days_before26, monthly)

problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


check(sum(int(r["events"]) for r in base_day) == PIN["base_day_events"],
      "base_day сумма != 9 159")
check(len(base_day) == PIN["base_day_rows"], "base_day строк != 3 262")
check(len({r["territory"] for r in base_day}) == PIN["base_day_terr"],
      "территорий != 28")
check(min(r["date"] for r in base_day) == "2023-02-21", "домен min != 2023-02-21")
check(max(r["date"] for r in base_day) == "2026-11-27", "домен max != 2026-11-27")
check(all(r["territory"] != "не определено" for r in base_day),
      "«не определено» в base_day")
check(all("федеральный" not in r["territory"] and "страховой" not in r["territory"]
          for r in base_day), "федеральный/страховой в base_day")
weeks = {r["week"] for r in base_week}
check(len(weeks) == PIN["iso_weeks"], "ISO-недель != 157")
check(all(not w.endswith("W00") for w in weeks), "W00 в base_week_v2")
check(sum(int(r["events"]) for r in base_week) == PIN["base_day_events"],
      "base_week_v2 сумма != 9 159")
base_map = Counter()
for r in base_day:
    base_map[(r["date"], r["territory"])] += int(r["events"])
off_map = Counter()
for r in layer_day:
    if r["layer"] == "official_base":
        off_map[(r["date"], r["territory"])] += int(r["events"])
check(off_map == base_map, "слой official_base != base_day")
check(sum(int(r["events"]) for r in layer_day) == PIN["layer_day_events"],
      "layer_day сумма != 34 955")
check(len(layer_day) == PIN["layer_day_rows"], "layer_day строк != 11 914")
check({r["layer"] for r in layer_day} == set(LAYERS), "слои layer_day вне vocab")
radar_ev = sum(int(r["events"]) for r in layer_day if r["layer"] == "radar")
indep_ev = sum(int(r["events"]) for r in layer_day if r["layer"] == "independent")
check(radar_ev == PIN["radar_events"], "radar events != 25 593")
check(indep_ev == PIN["independent_events"], "independent events != 203")
check(len(monthly) > 40, "месяцев в monthly < 40")
check(before + after == PIN["base_day_events"], "режимный split не сходится")
check(before26 + after26 + sum(n for d, n in daily.items() if d < "2026-01-01")
      == PIN["base_day_events"], "split 2026 не сходится с доменом")
check((after / days_after) > 1.5 * (before / days_before),
      "режим к домену не подтверждён")
check(1.3 < (after26 / days_after26) / (before26 / days_before26) < 8,
      "режим внутри 2026 вне диапазона 1.3..8")
check((after / days_after) > 1.3 * (before12 / days_before12),
      "режим к 12 мес до не подтверждён")

if __name__ == "__main__":
    if problems:
        print("проверки s1.check1 НЕ ПРОЙДЕНЫ:")
        for m in problems:
            print(" -", m)
        raise SystemExit(1)
    print("проверки s1.check1: все пройдены (%d)" % n_checks[0])
```

**Результат прогона** `проверки s1.check1: все пройдены (22)`, exit 0.

**Что увидели** Инварианты держатся, включая «слой official_base == base_day» —
best-layer и territories v2 согласованы между событиями и день-рядом.

**Дальше** save1 — запись агрегатов на диск.

---

### s1.save1 v1. Агрегаты на диск

**Что делаем** Записываем в `work/notebook_s1/`: `daily_total.csv`,
`monthly_total.csv`, `monthly_by_layer.csv`, `top_territories.csv`,
`types.csv`, `regime_split.csv` (5 окон), `aggregates.json` (пины + режимы +
топ + типы + слои).

**Актуарный смысл** Агрегаты — входные артефакты для блоков S2–S4 и для
графики; их фиксация делает ноутбук воспроизводимым независимо от прогонов.

**Как смотреть результат** stdout — список записанных файлов с размерами;
`regime_split.csv` — таблица окон.

```python
# s1.save1 v1
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import LAYERS, NB, PIN, REGIME_DAY, write_csv
from s1_prep1 import (after, after26, before, before12, before26, daily,
                      days_after, days_after26, days_before, days_before12,
                      days_before26, monthly, month_layer, terr_total, type_total)

if __name__ == "__main__":
    NB.mkdir(parents=True, exist_ok=True)
    write_csv(NB / "daily_total.csv", ["date", "events"],
              [[d, daily[d]] for d in sorted(daily)])
    write_csv(NB / "monthly_total.csv", ["month", "events"],
              [[m, monthly[m]] for m in sorted(monthly)])
    write_csv(NB / "monthly_by_layer.csv", ["month", "layer", "events"],
              sorted([[m, L, month_layer[(m, L)]] for (m, L) in month_layer]))
    write_csv(NB / "top_territories.csv", ["rank", "territory", "events"],
              [[i + 1, t, n] for i, (t, n) in enumerate(terr_total.most_common(15))])
    write_csv(NB / "types.csv", ["type", "events"],
              [[t, n] for t, n in type_total.most_common()])
    write_csv(NB / "regime_split.csv",
              ["period", "events", "days", "mean_per_day"],
              [["весь период до 2026-05-30", before, days_before,
                round(before / days_before, 3)],
               ["весь период с 2026-05-30", after, days_after,
                round(after / days_after, 3)],
               ["2026 до 2026-05-30", before26, days_before26,
                round(before26 / days_before26, 3)],
               ["2026 с 2026-05-30", after26, days_after26,
                round(after26 / days_after26, 3)],
               ["12 мес до (2025-06-01..2026-05-29)", before12, days_before12,
                round(before12 / days_before12, 3)]])
    aggregates = {"pins": PIN, "regime_day": REGIME_DAY.isoformat(),
                  "base_day_events": PIN["base_day_events"],
                  "base_day_rows": PIN["base_day_rows"],
                  "base_day_territories": PIN["base_day_terr"],
                  "iso_weeks": PIN["iso_weeks"],
                  "daily_rows": len(daily), "monthly_rows": len(monthly),
                  "regime": {"before_events": before, "before_days": days_before,
                             "after_events": after, "after_days": days_after,
                             "before_mean": round(before / days_before, 3),
                             "after_mean": round(after / days_after, 3),
                             "before26_events": before26,
                             "before26_days": days_before26,
                             "after26_events": after26,
                             "after26_days": days_after26,
                             "before26_mean": round(before26 / days_before26, 3),
                             "after26_mean": round(after26 / days_after26, 3),
                             "ratio26": round(
                                 (after26 / days_after26)
                                 / (before26 / days_before26), 2),
                             "before12_events": before12,
                             "before12_days": days_before12,
                             "before12_mean": round(before12 / days_before12, 3),
                             "ratio12": round(
                                 (after / days_after)
                                 / (before12 / days_before12), 2)},
                  "top_territories": terr_total.most_common(15),
                  "types": dict(type_total.most_common()),
                  "layers": {L: sum(n for (m, L2), n in month_layer.items()
                                    if L2 == L) for L in LAYERS}}
    with open(NB / "aggregates.json", "w", encoding="utf-8") as f:
        json.dump(aggregates, f, ensure_ascii=False, indent=1)
    print("записано в", NB)
    for name in ("daily_total.csv", "monthly_total.csv", "monthly_by_layer.csv",
                 "top_territories.csv", "types.csv", "regime_split.csv",
                 "aggregates.json"):
        print(" ", name, (NB / name).stat().st_size, "байт")
```

**Результат прогона**

    записано в D:\misc\bench9_zcode\projects\2026-11_ru-terrorism\work\notebook_s1
      daily_total.csv 12935 байт
      monthly_total.csv 487 байт
      monthly_by_layer.csv 2484 байт
      top_territories.csv 670 байт
      types.csv 121 байт
      regime_split.csv 266 байт
      aggregates.json 2111 байт

**Что увидели** `regime_split.csv`:

    period;events;days;mean_per_day
    весь период до 2026-05-30;4943;1194;4.14
    весь период с 2026-05-30;4216;182;23.165
    2026 до 2026-05-30;1175;149;7.886
    2026 с 2026-05-30;4216;182;23.165
    12 мес до (2025-06-01..2026-05-29);2535;363;6.983

**Дальше** plot1 — автономная HTML-графика (D3, три панели).

---

### s1.plot1 v1. Графика (автономный HTML)

**Что делаем** Формируем `work/notebook_s1/view_s1.html` — автономный файл
(D3 7.9.0 с CDN): дневной ряд base с 7-дневным скользящим средним и вертикальной
линией режима; топ-15 территорий (бары); месяцы по трём слоям (линии).

**Актуарный смысл** Графика — способ проверки «глазами»: режим должен быть
виден как уровень, а не как выброс; слои radar/independent — повторяющ ли
форму base (кросс-чек подтверждающих слоёв).

**Как смотреть результат** Открыть `work/notebook_s1/view_s1.html` в браузере;
данные встроены, интернет нужен только для D3-CDN.

```python
# s1.plot1 v1
import json
import sys
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from s1_import1 import NB, REGIME_DAY
from s1_prep1 import daily, monthly, month_layer, terr_total

if __name__ == "__main__":
    d0 = date.fromisoformat(min(daily))
    d1 = date.fromisoformat(max(daily))
    alldays = []
    cur = d0
    while cur <= d1:
        alldays.append(cur.isoformat())
        cur = date.fromordinal(cur.toordinal() + 1)
    series = [{"date": d, "events": daily.get(d, 0)} for d in alldays]
    roll = []
    for i in range(len(series)):
        lo = max(0, i - 6)
        window = [s["events"] for s in series[lo:i + 1]]
        roll.append(round(sum(window) / len(window), 2))
    json_data = {
        "daily": series, "rolling7": roll,
        "monthly": [{"month": m, "events": monthly[m]} for m in sorted(monthly)],
        "top": [{"territory": t, "events": n} for t, n in terr_total.most_common(15)],
        "layers": [{"month": m, "layer": L, "events": n}
                   for (m, L), n in sorted(month_layer.items())],
        "regime_day": REGIME_DAY.isoformat(),
    }
    # ... HTML-шаблон с D3 (см. cells/s1_plot1.py полностью): три панели —
    # дневной ряд + rolling7 + линия режима; топ-15 бары; месяцы по слоям.
    (NB / "view_s1.html").write_text(HTML_шаблон, encoding="utf-8")
    print("записан", NB / "view_s1.html")
```

*(Полный код ячейки — в `cells/s1_plot1.py`; в документе шаблон сокращён
обозначением `HTML_шаблон`, чтобы не дублировать 60 строк HTML/CSS/JS.)*

**Результат прогона** `записан ...\work\notebook_s1\view_s1.html`; точек дня:
1 376, месяцев: 41, топ территорий: 15.

**Что увидели** Три панели в одном файле: режим ×2.94 внутри 2026 виден как
ступень уровня; radar повторяет форму official_base с опережением по пикам
(август), independent — редкие единичные события (подтверждающий слой слабый,
но ненулевой).

**Дальше** S2 — индекс частоты: переключатели типов (`include_drones`,
`include_mining`, эвакуация/перекрытие/прочее — по `work/index_inputs.md`),
нормировка, федеральный ряд (T05) и кросс-чеки по слоям; S3 — changepoint и
режимная модель; S4 — валидация (backtest 2024–2025, holdout 2026) и первое
приближение цены.

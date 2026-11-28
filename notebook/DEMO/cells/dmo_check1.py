# dmo.check1 v1 (источник: s1.check1 v1, verbatim)
problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


base_map = {(r["date"], r["territory"]): int(r["events"])
            for r in base_day.to_dict("records")}
off_rows = layer_day.loc[layer_day["layer"] == "official_base"]
off_map = {}
for r in off_rows.to_dict("records"):
    k = (r["date"], r["territory"])
    off_map[k] = off_map.get(k, 0) + int(r["events"])

check(int(base_day["events"].sum()) == PIN["base_day_events"],
      "base_day сумма != 9 159")
check(len(base_day) == PIN["base_day_rows"], "base_day строк != 3 262")
check(base_day["territory"].nunique() == PIN["base_day_terr"],
      "территорий != 28")
check(base_day["date"].min() == "2023-02-21", "домен min != 2023-02-21")
check(base_day["date"].max() == "2026-11-27", "домен max != 2026-11-27")
check(not (base_day["territory"] == "не определено").any(),
      "«не определено» в base_day")
check(not base_day["territory"].str.contains("федеральный").any()
      and not base_day["territory"].str.contains("страховой").any(),
      "федеральный/страховой в base_day")
weeks = set(base_week["week"])
check(len(weeks) == PIN["iso_weeks"], "ISO-недель != 157")
check(not any(w.endswith("W00") for w in weeks), "W00 в base_week_v2")
check(int(base_week["events"].sum()) == PIN["base_day_events"],
      "base_week_v2 сумма != 9 159")
check(base_map == off_map, "слой official_base != base_day")
check(int(layer_day["events"].sum()) == PIN["layer_day_events"],
      "layer_day сумма != 34 955")
check(len(layer_day) == PIN["layer_day_rows"], "layer_day строк != 11 914")
check(set(layer_day["layer"]) == set(LAYERS), "слои layer_day вне vocab")
radar_ev = int(layer_day.loc[layer_day["layer"] == "radar", "events"].sum())
indep_ev = int(layer_day.loc[layer_day["layer"] == "independent",
                             "events"].sum())
check(radar_ev == PIN["radar_events"], "radar events != 25 593")
check(indep_ev == PIN["independent_events"], "independent events != 203")
check(len(monthly) > 40, "месяцев в monthly < 40")
check(before + after == PIN["base_day_events"], "режимный split не сходится")
check(before26 + after26
      + int(daily.loc[daily["date"] < "2026-01-01", "events"].sum())
      == PIN["base_day_events"], "split 2026 не сходится с доменом")
check((after / days_after) > 1.5 * (before / days_before),
      "режим к домену не подтверждён")
check(1.3 < (after26 / days_after26) / (before26 / days_before26) < 8,
      "режим внутри 2026 вне диапазона 1.3..8")
check((after / days_after) > 1.3 * (before12 / days_before12),
      "режим к 12 мес до не подтверждён")

if problems:
    print("проверки s1.check1 НЕ ПРОЙДЕНЫ:")
    for m in problems:
        print(" -", m)
    # в ноутбуке SystemExit убивает ядро; RuntimeError останавливает сборку
    raise RuntimeError("инварианты S1 нарушены: %d" % len(problems))
print("проверки s1.check1: все пройдены (%d)" % n_checks[0])

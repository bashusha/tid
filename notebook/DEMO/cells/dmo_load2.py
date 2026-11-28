# dmo.load2 v1
# Адаптация s2.load1/s2.prep1/s2.check1 (T30) под правила DEMO: вместо
# пересборки контура events2 из выгрузок data/tg (s2.load1 v1) — чтение
# ПРИНЯТЫХ артефактов work/index2 (read-only). Радар- и аэропортный недельные
# ряды считаются из CSV тем же кодом, что в s2.prep1 v1. Пины T29/T30
# сверяются здесь же (22 проверки); при нарушении — RuntimeError.
base2_day = pd.read_csv(IDX / "base2_day.csv", sep=";", encoding="utf-8-sig")
base2_week = pd.read_csv(IDX / "base2_week.csv", sep=";", encoding="utf-8-sig")
sync_weekly = pd.read_csv(IDX / "sync_weekly.csv", sep=";", encoding="utf-8-sig")
index_types = pd.read_csv(IDX / "index_types.csv", sep=";", encoding="utf-8-sig")
fragments = pd.read_csv(IDX / "fragments.csv", sep=";", encoding="utf-8-sig")

# radar-слой -> недельный ряд (как s2.prep1 v1, но из layer_day.csv)
radar_day = layer_day.loc[layer_day["layer"] == "radar"].copy()
radar_day["week"] = [week_of(date.fromisoformat(d)) for d in radar_day["date"]]
radar_weekly = sorted(radar_day.groupby("week")["events"].sum().items())

# аэропорты -> эпизоды по неделям (как s2.prep1 v1; дубликаты и пустые
# даты не считаем; привязка ICAO->регион — entities.csv)
entities = {r["airport_icao"]: r["region_id"]
            for r in read_csv(AIRFIELD / "entities.csv", delim=",")}
air_map = Counter()
for r in read_csv(AIRFIELD / "airport_closures.csv", delim=","):
    if (r.get("is_duplicate") or "").strip().lower() == "true":
        continue
    if not (r.get("restriction_start") or "").strip():
        continue
    dt = datetime.strptime(r["restriction_start"][:19], "%Y-%m-%d %H:%M:%S")
    air_map[week_of(dt)] += 1
airports_weekly = sorted(air_map.items())

# --- пины T29/T30 (сверка входов DEMO) --------------------------------------
problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


check(int(base2_day["events"].sum()) == PIN2["base2_events"],
      "base2_day сумма != 17 432")
check(base2_day["territory"].nunique() == PIN2["base2_terr"],
      "территорий base2_day != 36")
check(int(base2_day.loc[base2_day["territory"] == "Москва",
                        "events"].sum()) == PIN2["moscow"], "Москва != 1 215")
check(int(base2_day.loc[base2_day["territory"] == "Московская область",
                        "events"].sum()) == PIN2["mo"], "МО != 6")
check(int(base2_day.loc[base2_day["territory"] == CRIMEA_AGG,
                        "events"].sum()) == PIN2["crimea_agg"],
      "Крым+Сев != 863")
check(int(index_types["events"].sum()) == PIN2["index_events"],
      "индекс != 17 359")
check(len(sync_weekly) == PIN2["sync_weeks"], "sync_weekly недель != 204")
check(int(sync_weekly["events"].sum()) == PIN2["index_events"],
      "sync_weekly сумма != индекс")
check(len(fragments) == PIN2["fragments"], "фрагментов != 984")
check(int(fragments["events"].sum()) == PIN2["base2_events"],
      "события фрагментов != 17 432")
check(int(radar_day["events"].sum()) == PIN2["radar_events"],
      "radar != 25 593")
check(len(radar_weekly) == PIN2["radar_weeks"], "radar недель != 139")
check(sum(v for _, v in airports_weekly) == PIN2["airport_episodes"],
      "аэропортные эпизоды != 3 696")
check(len(airports_weekly) == PIN2["airport_weeks"],
      "аэропортные недели != 197")
months = (base2_day.assign(month=base2_day["date"].str[:7])
          .groupby("month")["events"].sum())
for m, want in PIN2["months_2026"].items():
    check(int(months.get(m, 0)) == want, "месяц %s != %d" % (m, want))

if problems:
    print("проверки dmo.load2 НЕ ПРОЙДЕНЫ:")
    for m in problems:
        print(" -", m)
    raise RuntimeError("пины S2 нарушены: %d" % len(problems))
print("base2_day: строк %d, событий %d, территорий %d"
      % (len(base2_day), int(base2_day["events"].sum()),
         base2_day["territory"].nunique()))
print("индекс (бпла+ракетная): %d; sync_weekly: %d недель, %d событий"
      % (int(index_types["events"].sum()), len(sync_weekly),
         int(sync_weekly["events"].sum())))
print("радар-слой: %d событий, %d недель (с %s)"
      % (int(radar_day["events"].sum()), len(radar_weekly),
         radar_weekly[0][0]))
print("аэропорты: %d эпизодов, %d недель"
      % (sum(v for _, v in airports_weekly), len(airports_weekly)))
print("фрагменты: %d строк, %d территорий, событий %d"
      % (len(fragments), fragments["territory"].nunique(),
         int(fragments["events"].sum())))
print("проверки dmo.load2: все пройдены (%d)" % n_checks[0])

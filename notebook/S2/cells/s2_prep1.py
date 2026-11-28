# s2.prep1 v1
# --- 1. base2_day: (date, territory, events), 36 территорий, агрегат 863 ---
day_map = Counter((e["t"].date().isoformat(), map_terr(e["terr"]))
                  for e in base2)
base2_day = [[d, t, n] for (d, t), n in sorted(day_map.items())]
if "Севастополь" not in {t for _, t, _ in base2_day}:
    # реверсивность: сырой компонент словаря остаётся (0 событий; 334 — в агрегате)
    base2_day.append([min(d for d, _, _ in base2_day), "Севастополь", 0])
    base2_day.sort(key=lambda r: (r[0], r[1]))
day_df = pd.DataFrame(base2_day, columns=["date", "territory", "events"])

# --- 2. base2_week: (territory, week, type, events), ISO-недели, все типы ---
week_map = Counter((map_terr(e["terr"]), week_of(e["t"]), e["ty"])
                   for e in base2)
base2_week = [[t, w, ty, n] for (t, w, ty), n in sorted(week_map.items())]
week_df = pd.DataFrame(base2_week,
                       columns=["territory", "week", "type", "events"])

# --- 3. index_types: индекс = бпла + ракетная (решение заказчика) ---
type_map = Counter(e["ty"] for e in base2 if e["ty"] in INDEX_TYPES)
index_types = [[ty, type_map.get(ty, 0)] for ty in INDEX_TYPES]

# --- 4. sync_weekly: суммарный недельный ряд индекса (все территории) ---
sync_map = Counter(week_of(e["t"]) for e in base2 if e["ty"] in INDEX_TYPES)
d0 = min(e["t"].date() for e in base2)
d1 = max(e["t"].date() for e in base2)
sync_weekly = [[w, sync_map.get(w, 0)] for w in all_weeks(d0, d1)]

# --- 5. radar-слой (layer_day) и аэропорты -> недельные ряды ---
radar_map = Counter()
for r in read_csv(SERIES2 / "layer_day.csv"):
    if r["layer"] == "radar":
        radar_map[week_of(date.fromisoformat(r["date"]))] += int(r["events"])
radar_weekly = sorted(radar_map.items())

air_map, air_reg = Counter(), Counter()
entities = {r["airport_icao"]: r["region_id"]
            for r in read_csv(AIRFIELD / "entities.csv", delim=",")}
for r in read_csv(AIRFIELD / "airport_closures.csv", delim=","):
    if (r.get("is_duplicate") or "").strip().lower() == "true":
        continue
    if not (r.get("restriction_start") or "").strip():
        continue
    dt = datetime.strptime(r["restriction_start"][:19], "%Y-%m-%d %H:%M:%S")
    w = week_of(dt)
    air_map[w] += 1
    air_reg[(entities.get(r["airport_icao"], "не определён"), w)] += 1
airports_weekly = sorted(air_map.items())

# --- 6. фрагменты (H6): кластеры дней с малыми промежутками + gaps ---
by_terr = defaultdict(list)
for e in base2:
    by_terr[map_terr(e["terr"])].append((e["t"].date(), e["ty"]))
fragments = []
for t in sorted(by_terr):
    by_date = defaultdict(list)
    for d, ty in by_terr[t]:
        by_date[d].append(ty)
    days = sorted(by_date)
    frags, cur = [], [days[0]]
    for d in days[1:]:
        if (d - cur[-1]).days <= FRAG_GAP_DAYS:
            cur.append(d)
        else:
            frags.append(cur)
            cur = [d]
    frags.append(cur)
    for i, fr in enumerate(frags):
        start, end = fr[0], fr[-1]
        types = Counter()
        for d in fr:
            types.update(by_date[d])
        mix = "/".join("%s:%d" % (k, v) for k, v in types.most_common())
        gap_after = "" if i + 1 >= len(frags) else \
            (frags[i + 1][0] - end).days - 1
        fragments.append([t, start.isoformat(), end.isoformat(),
                          (end - start).days + 1, sum(types.values()),
                          len(types), mix, len(fr), gap_after])

print("base2_day:", len(base2_day), "строк, событий", sum(r[2] for r in base2_day),
      "территорий", len({r[1] for r in base2_day}))
print("base2_week:", len(base2_week), "строк, недель", len({r[1] for r in base2_week}))
print("index_types:", index_types, "сумма", sum(n for _, n in index_types))
print("sync_weekly:", len(sync_weekly), "недель, событий",
      sum(n for _, n in sync_weekly))
print("radar:", len(radar_weekly), "недель,", sum(v for _, v in radar_weekly),
      "событий;", min(w for w, _ in radar_weekly), "...",
      max(w for w, _ in radar_weekly))
print("аэропорты:", len(airports_weekly), "недель,",
      sum(v for _, v in airports_weekly), "эпизодов;", len(air_reg),
      "пар регион×неделя")
print("фрагменты:", len(fragments), "строк, территорий",
      len({r[0] for r in fragments}))
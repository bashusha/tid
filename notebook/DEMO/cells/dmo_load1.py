# dmo.load1 v1 (источник: s1.load1 v1, verbatim)
base_day = pd.read_csv(SERIES2 / "base_day.csv", sep=";", encoding="utf-8-sig")
base_week = pd.read_csv(SERIES2 / "base_week_v2.csv", sep=";", encoding="utf-8-sig")
layer_day = pd.read_csv(SERIES2 / "layer_day.csv", sep=";", encoding="utf-8-sig")

print("base_day: строк %d, событий %d, территорий %d"
      % (len(base_day), int(base_day["events"].sum()),
         base_day["territory"].nunique()))
print("base_week_v2: строк %d, событий %d, ISO-недель %d"
      % (len(base_week), int(base_week["events"].sum()),
         base_week["week"].nunique()))
print("layer_day: строк %d, событий %d, слоёв %d"
      % (len(layer_day), int(layer_day["events"].sum()),
         layer_day["layer"].nunique()))
print("слои:", sorted(layer_day["layer"].unique()))
print("домен (период наблюдений) base_day:", base_day["date"].min(), "...",
      base_day["date"].max())
print("артефакты на диске:", SERIES2)

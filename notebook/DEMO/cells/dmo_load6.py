# dmo.load6 v1
# Аэропорты: реальный favt-ряд T37 (read-only).
ap37 = pd.read_csv(PROJECT / "tasks" / "T37_airports_real" /
                   "airports_episode_rate_real.csv", sep=";", encoding="utf-8-sig")
weeks6 = list(ap37["week"])
starts6 = list(ap37["starts"])
print("аэропорты T37: %d недель (%s…%s), стартов %d"
      % (len(ap37), weeks6[0], weeks6[-1], int(ap37["starts"].sum())))
ap37.head(3)

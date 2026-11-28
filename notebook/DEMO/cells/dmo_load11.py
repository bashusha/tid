# dmo.load11 v1
# Сценарии частоты: наблюдаемый текущий уровень + модельная стационарная величина.
import json

t38b = json.load(open(PROJECT / "tasks" / "T38_hawkes_baseline" /
                      "fit_piecewise.json", encoding="utf-8"))
model_stat = t38b["forecast"]["piecewise"]["mean"]      # модельная стационарная
sw = pd.read_csv(PROJECT / "work" / "index2" / "sync_weekly.csv",
                 sep=";", encoding="utf-8-sig")
recent = sw[sw["week"].isin(["2026W044", "2026W045", "2026W046", "2026W047"])]
recent_day = float(recent["events"].sum()) / 28.0
base_year = recent_day * 365.0
print("текущий факт (W44–W47): %.1f/день → %.0f/год; модельная стационарная: %.0f/год"
      % (recent_day, base_year, model_stat))

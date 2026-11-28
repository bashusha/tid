# dmo.load13 v1
import json

c44 = json.load(open(PROJECT / "tasks" / "T44_spatial_contagion" /
                     "contagion_results.json", encoding="utf-8"))["contagion"]
lags44 = c44["lags"]
print("лаги:", [(l["lag_weeks"], round(l["r_neighbor"], 3), round(l["r_non"], 3))
                for l in lags44])

# dmo.load10 v1
import json

t38 = json.load(open(PROJECT / "tasks" / "T38_hawkes_baseline" /
                     "fit_piecewise.json", encoding="utf-8"))
pr = t38["profile_resolution"]      # лестница K
fc = t38["forecast"]                # прогноз baseline vs piecewise
pw = t38["piecewise"]
print("T38: K-лестница", [(r["K"], round(r["branch_ratio"], 3)) for r in pr])
print("прогноз: эталон", fc["baseline"]["mean"], "vs кусочный", fc["piecewise"]["mean"],
      "| width ratio", round(fc.get("width_ratio", 0), 2))

# dmo.load12 v1
import json

lab = json.load(open(PROJECT / "tasks" / "T40_messages_mse" /
                     "label_summary.json", encoding="utf-8"))["by_year"]
years = sorted(lab.keys())
share = {k: [lab[y]["share"].get(k, 0) for y in years]
         for k in ("alert", "fact", "other", "duplicate")}
print("годы:", years, "| алерты:", share["alert"])

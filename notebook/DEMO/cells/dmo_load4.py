# dmo.load4 v1 (источник: s3.load2 v1, verbatim)
# Квартальный прогон (tools/compare_quarters.py): читаем, считаем свойства.
btq = pd.read_csv(CMP / "backtest_quarters.csv", sep=";", encoding="utf-8")
smq = pd.read_csv(CMP / "summary_quarters.csv", sep=";", encoding="utf-8")

qlab = {(2024, 1): "24Q1", (2024, 2): "24Q2", (2024, 3): "24Q3", (2024, 4): "24Q4",
        (2025, 1): "25Q1", (2025, 2): "25Q2", (2025, 3): "25Q3", (2025, 4): "25Q4"}
btq["qlabel"] = [qlab.get((int(y), int(q)), "%dQ%d" % (y, q))
                 for y, q in zip(btq["year"], btq["quarter"])]

rows = []
for m in ORDER:
    g = btq[btq["model"] == m]
    cov = float(((g["q05"] <= g["actual"]) & (g["actual"] <= g["q95"])).mean())
    width = float(((g["q95"] - g["q05"]) / g["predicted"]).mean())
    rows.append({"model": m, "label": LABEL[m], "cov90": cov, "width": width,
                 "crps": float(smq.loc[smq["model"] == m, "crps_mean"].iloc[0]),
                 "pit": float(smq.loc[smq["model"] == m, "pit_mean"].iloc[0]),
                 "bias": float(smq.loc[smq["model"] == m, "rel_bias"].iloc[0])})
propq = pd.DataFrame(rows)
propq

# dmo.load3 v1 (источник: s3.load1 v1, verbatim)
# Сравнение уже посчитано tools/compare_models.py (4 000 симуляций, expanding
# 2024/2025). Здесь только читаем результат — ноутбук не переобучает модели.
bt = pd.read_csv(CMP / "backtest_compare.csv", sep=";", encoding="utf-8")
sm = pd.read_csv(CMP / "summary.csv", sep=";", encoding="utf-8")

# свойства предиктива (не рейтинг): покрытие 90% и относительная ширина
rows = []
for m in ORDER:
    g = bt[bt["model"] == m]
    cov = float(((g["q05"] <= g["actual"]) & (g["actual"] <= g["q95"])).mean())
    width = float(((g["q95"] - g["q05"]) / g["predicted"]).mean())
    rows.append({"model": m, "label": LABEL[m], "cov90": cov, "width": width,
                 "crps": float(sm.loc[sm["model"] == m, "crps_mean"].iloc[0]),
                 "pit": float(sm.loc[sm["model"] == m, "pit_mean"].iloc[0]),
                 "bias": float(sm.loc[sm["model"] == m, "rel_bias"].iloc[0])})
prop = pd.DataFrame(rows)
prop

# dmo.plot1 v1
# Fig0. Состав событий по слоям каналов (таблица вместо графика).
lay = layer_day.copy()
if "layer" not in lay.columns:
    lay["layer"] = "все"
tab = (lay.groupby("layer")["events"].sum().sort_values(ascending=False)
       .reset_index())
tab["доля"] = (100 * tab["events"] / tab["events"].sum()).round(1)
print("Состав событий по слоям каналов:")
print(tab.to_string(index=False))

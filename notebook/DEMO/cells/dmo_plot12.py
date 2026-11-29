# dmo.plot12 v1
# Fig13. Объекты: переключатели классов.
ukl2 = ukl.copy()
ukl2["date"] = pd.to_datetime(ukl2["date"])
ukl2["ws"] = ukl2["date"] - pd.to_timedelta(ukl2["date"].dt.weekday, unit="D")
classes = {"НПЗ": "нпз", "Заводы": "завод", "Аэродромы": "аэродром",
           "Склады/базы": "склад_база", "Энергетика": "энергетика"}
names = ["Сумма (все сообщения)"] + list(classes)
series = [ukl2.groupby("ws").size()]
for k in classes.values():
    series.append(ukl2[ukl2["objects"].str.contains(k, regex=False)].groupby("ws").size())
fig12 = go.Figure()
for i, nm in enumerate(names):
    s = series[i]
    fig12.add_trace(go.Bar(x=list(s.index), y=list(s.values), name=nm, visible=(i == 0)))
buttons = [dict(label=nm, method="update",
                args=[{"visible": [j == i for j in range(len(names))]}]) for i, nm in enumerate(names)]
fig12.update_layout(height=440, template="plotly_white",
                    updatemenus=[dict(type="buttons", direction="right", x=0, y=1.15, buttons=buttons)],
                    title="Объектные сообщения по классам (переключатель); классы пересекаются")
fig12.update_yaxes(title_text="сообщений/нед")
fig12.show()

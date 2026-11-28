# dmo.plot15 v1
# Fig13. Объекты (украинские источники): переключатели классов (plotly updatemenus).
ukl2 = ukl.copy()
ukl2["date"] = pd.to_datetime(ukl2["date"])
ukl2["week_start"] = ukl2["date"] - pd.to_timedelta(ukl2["date"].dt.weekday, unit="D")
classes = {"НПЗ": "нпз", "Заводы": "завод", "Аэродромы": "аэродром",
           "Склады/базы": "склад_база", "Энергетика": "энергетика"}
series = {}
series["Сумма (все сообщения)"] = ukl2.groupby("week_start").size()
for label, key in classes.items():
    series[label] = ukl2[ukl2["objects"].str.contains(key, regex=False)] \
        .groupby("week_start").size()
all_dates = sorted(set(ukl2["week_start"]))
fig13 = go.Figure()
names = ["Сумма (все сообщения)"] + list(classes)
for i, nm in enumerate(names):
    s = series[nm].reindex(all_dates, fill_value=0)
    fig13.add_trace(go.Bar(x=all_dates, y=list(s.values), name=nm,
                           visible=(i == 0), marker_color="#c01c28"))
buttons = []
for i, nm in enumerate(names):
    vis = [j == i for j in range(len(names))]
    buttons.append(dict(label=nm, method="update",
                        args=[{"visible": vis}, {"title": "Объекты (украинские источники): %s" % nm}]))
fig13.update_layout(height=460, template="plotly_white",
                    updatemenus=[dict(type="buttons", direction="right",
                                      x=0, y=1.15, buttons=buttons)],
                    title="Объекты (украинские источники): переключатели классов (одно сообщение может входить в несколько классов)")
fig13.update_xaxes(title_text="неделя")
fig13.update_yaxes(title_text="сообщений/нед")
fig13.show()

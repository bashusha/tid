# dmo.plot2 v1
# Fig1. Дневной ряд и среднее 7 дней.
d2 = base_day.copy()
d2["date"] = pd.to_datetime(d2["date"])
daily = d2.groupby("date")["events"].sum().reset_index()
roll = daily["events"].rolling(7, min_periods=1).mean()
fig1 = go.Figure()
fig1.add_trace(go.Scatter(x=daily["date"], y=daily["events"], name="день",
                          line=dict(color="#1a5fb4", width=1)))
fig1.add_trace(go.Scatter(x=daily["date"], y=roll, name="среднее 7 дней",
                          line=dict(color="#1a5fb4", width=2.2)))
fig1.update_layout(height=420, template="plotly_white",
                   title="Дневной ряд событий и среднее за 7 дней")
fig1.update_yaxes(title_text="событий/день")
fig1.show()

# dmo.plot17 v1
# Fig15. Соседство: корреляции соседей vs несоседей по лагам (T44).
fig15 = go.Figure()
fig15.add_trace(go.Bar(x=[str(l["lag_weeks"]) for l in lags44],
                       y=[l["r_neighbor"] for l in lags44], name="соседи",
                       marker_color="#c01c28"))
fig15.add_trace(go.Bar(x=[str(l["lag_weeks"]) for l in lags44],
                       y=[l["r_non"] for l in lags44], name="несоседи",
                       marker_color="#94a1b2"))
fig15.update_layout(height=420, template="plotly_white", barmode="group",
                    title="Соседство и лаги: превышение есть лишь на лаге 0; после AR(1) — исчезает (передачи нет)")
fig15.update_xaxes(title_text="лаг, недель")
fig15.update_yaxes(title_text="корреляция недельных счётчиков")
fig15.show()

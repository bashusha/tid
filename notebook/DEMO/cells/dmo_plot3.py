# dmo.plot3 v1
# Fig3. Индекс (неделя), радар и аэропорты.
fig3 = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                     subplot_titles=("Индекс (неделя)", "Радар и аэропорты (неделя)"))
fig3.add_trace(go.Bar(x=sync_weekly["week"], y=sync_weekly["events"], name="индекс",
                      marker_color="#1a5fb4"), row=1, col=1)
try:
    fig3.add_trace(go.Scatter(x=radar_day["week"], y=radar_day["events"], mode="lines",
                              name="радар", line=dict(color="#e5a50a", width=1.4)), row=2, col=1)
except Exception:
    pass
fig3.update_layout(height=520, template="plotly_white", showlegend=True,
                   title="Индекс и независимые контуры (неделя)")
fig3.update_yaxes(title_text="событий/нед", row=1, col=1)
fig3.update_yaxes(title_text="событий/нед", row=2, col=1)
fig3.show()

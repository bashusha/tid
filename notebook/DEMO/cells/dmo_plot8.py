# dmo.plot8 v1
# Fig6. Валидация (T35): покрытие 90% и смещение — год vs квартал.
fig6 = make_subplots(rows=1, cols=2, subplot_titles=(
    "Покрытие 90%: год (2024–2025) vs квартал (8 целей), 0,90 = идеал",
    "Смещение (bias): (прогноз−факт)/факт"))
fig6.add_trace(go.Bar(x=list(prop["label"]), y=list(prop["cov90"]), name="год",
                      marker_color="#1a5fb4"), row=1, col=1)
fig6.add_trace(go.Bar(x=list(propq["label"]), y=list(propq["cov90"]), name="квартал",
                      marker_color="#26a269"), row=1, col=1)
fig6.add_hline(y=0.90, line=dict(color="#111", dash="dash"), row=1, col=1)
fig6.add_trace(go.Bar(x=list(prop["label"]), y=[100 * v for v in prop["bias"]],
                      name="год", marker_color="#1a5fb4", showlegend=False), row=1, col=2)
fig6.add_trace(go.Bar(x=list(propq["label"]), y=[100 * v for v in propq["bias"]],
                      name="квартал", marker_color="#26a269", showlegend=False),
               row=1, col=2)
fig6.add_hline(y=0, line=dict(color="#111", width=1), row=1, col=2)
fig6.update_layout(height=520, template="plotly_white", barmode="group",
                   title="Валидация банка: год не калибруется ни у кого, квартал — только Hawkes")
fig6.update_yaxes(title_text="доля попаданий", row=1, col=1)
fig6.update_yaxes(title_text="bias, %", row=1, col=2)
fig6.show()

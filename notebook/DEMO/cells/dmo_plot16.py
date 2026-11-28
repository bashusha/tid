# dmo.plot16 v1
# Fig14. Доли классов сообщений по годам (T40): смена состава корпуса.
fig14 = go.Figure()
labels = {"alert": "алерт", "fact": "факт", "other": "прочее", "duplicate": "дубль"}
colors = {"alert": "#c01c28", "fact": "#26a269", "other": "#94a1b2", "duplicate": "#e5a50a"}
for k in ("fact", "alert", "duplicate", "other"):
    fig14.add_trace(go.Bar(x=years, y=[100 * v for v in share[k]], name=labels[k],
                           marker_color=colors[k]))
fig14.update_layout(height=420, template="plotly_white", barmode="stack",
                    title="Классы сообщений по годам: рост доли алертов — состав корпуса, не эскалация (T40)")
fig14.update_yaxes(title_text="доля, %")
fig14.show()

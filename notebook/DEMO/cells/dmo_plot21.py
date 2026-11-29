# dmo.plot21 v1
# Fig20. Валидация: доля попаданий и CRPS по горизонтам.
fig20 = make_subplots(rows=1, cols=2, subplot_titles=(
    "Доля попаданий в 90 % интервал (0,90 = номинал)",
    "CRPS (меньше — лучше)"))
COLORS = {"poisson": "#1a5fb4", "nb": "#c01c28", "trend": "#e5a50a"}
for m in ("poisson", "nb", "trend"):
    g = summ[summ["model"] == m]
    fig20.add_trace(go.Bar(x=[str(h) for h in g["h"]], y=g["cov"], name=m, marker_color=COLORS[m],
                           text=[("%.2f" % v) for v in g["cov"]], textposition="outside"),
               row=1, col=1)
    fig20.add_trace(go.Bar(x=[str(h) for h in g["h"]], y=g["crps"], name=m, marker_color=COLORS[m], showlegend=False),
               row=1, col=2)
fig20.add_hline(y=0.90, line=dict(color="#111", dash="dash"), row=1, col=1)
fig20.update_layout(height=440, template="plotly_white", barmode="group",
                    title="Внутренняя оценка: NB2 держит номинал на всех горизонтах, Пуассон — только неделю")
fig20.update_xaxes(title_text="горизонт, недель", row=1, col=1)
fig20.update_yaxes(title_text="доля попаданий", row=1, col=1)
fig20.update_xaxes(title_text="горизонт, недель", row=1, col=2)
fig20.update_yaxes(title_text="CRPS", row=1, col=2)
fig20.show()

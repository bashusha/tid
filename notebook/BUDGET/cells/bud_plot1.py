# bud.plot1 v1
# Fig1. Год: план против факта (доходы, расходы, дефицит).
fig1 = make_subplots(rows=1, cols=3, subplot_titles=("Доходы", "Расходы", "Дефицит"))
years = sorted(ann["year"].unique())
for j, ind in enumerate(["доходы", "расходы", "дефицит"], start=1):
    sub = ann[ann["indicator"] == ind].set_index("year").reindex(years)
    fig1.add_trace(go.Bar(x=years, y=list(sub["plan"]), name="план",
                          marker_color="#1a5fb4", showlegend=(j == 1)), row=1, col=j)
    fig1.add_trace(go.Bar(x=years, y=list(sub["fact"]), name="факт",
                          marker_color="#26a269", showlegend=(j == 1)), row=1, col=j)
fig1.update_layout(height=420, template="plotly_white", barmode="group",
                   title="Украина, млрд грн: план против факта (2026 — только план и 9М-факт, 2027 — проект)")
fig1.show()

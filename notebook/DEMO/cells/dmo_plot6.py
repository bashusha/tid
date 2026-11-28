# dmo.plot6 v1 (источник: s3.plot4 v1, verbatim; fig4 S3 = Fig6 DEMO)
# Fig4. Квартал: прогноз по кварталам (сверху) и покрытие 90% (снизу).
fig4 = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.14,
                     subplot_titles=("Прогноз суммы квартала vs факт (8 кварталов)",
                                     "Покрытие 90% предиктива (0,90 = идеал)"))
colors = {"poisson": "#1a5fb4", "nb": "#3584e4", "markov": "#62a0ea",
          "hawkes": "#c01c28", "hier": "#26a269", "trends": "#e5a50a"}
for m in ORDER:
    g = btq[btq["model"] == m].sort_values(["year", "quarter"])
    fig4.add_trace(go.Scatter(
        x=list(g["qlabel"]), y=list(g["predicted"]), mode="lines+markers",
        name=LABEL[m], line=dict(color=colors[m], width=2)), row=1, col=1)
gact = btq.groupby("qlabel", sort=False)["actual"].first()
fig4.add_trace(go.Scatter(x=list(gact.index), y=list(gact.values), mode="markers",
                          name="факт", marker=dict(symbol="line-ns", size=14,
                                                     color="#111")), row=1, col=1)
fig4.add_trace(go.Bar(x=list(propq["label"]), y=list(propq["cov90"]),
                      marker_color="#c01c28", name="покрытие", showlegend=False),
               row=2, col=1)
fig4.add_hline(y=0.90, line=dict(color="#26a269", dash="dash"), row=2, col=1)
fig4.update_layout(height=640, template="plotly_white",
                   title="Квартальный горизонт: Hawkes единственная калибруется (покрытие 0,75)")
fig4.update_yaxes(title_text="событий/квартал", row=1, col=1)
fig4.update_yaxes(title_text="доля попаданий", row=2, col=1)
fig4.show()

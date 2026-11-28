# dmo.plot5 v1 (источник: s3.plot2 v1, verbatim; fig2 S3 = Fig5 DEMO)
# Fig2. Калибровка: покрытие 90%-интервала (0,5 = идеал) и ширина интервала.
fig2 = make_subplots(rows=1, cols=2, subplot_titles=(
    "Покрытие 90% предиктива (0,90 = идеал)",
    "Ширина 90% интервала / точечный прогноз"))
fig2.add_trace(go.Bar(x=prop["label"], y=prop["cov90"], name="покрытие",
                      marker_color="#c01c28",
                      text=[("%.0f%%" % (100 * v)) for v in prop["cov90"]],
                      textposition="outside"), row=1, col=1)
fig2.add_trace(go.Bar(x=prop["label"], y=prop["width"], name="ширина",
                      marker_color="#1a5fb4",
                      text=[("%.2f" % v) for v in prop["width"]],
                      textposition="outside"), row=1, col=2)
fig2.add_hline(y=0.90, line=dict(color="#26a269", dash="dash"), row=1, col=1)
fig2.update_layout(height=520, template="plotly_white", showlegend=False,
                   title="Калибровка предиктива: пять моделей из шести не покрывают факт")
fig2.update_yaxes(title_text="доля попаданий", row=1, col=1)
fig2.update_yaxes(title_text="доля от прогноза", row=1, col=2)
fig2.show()

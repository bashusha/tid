# s3.plot3 v1
# Fig3. Один и тот же факт (2025) — шесть разных предсказаний.
# Видно, что модели расходятся не «на проценты», а в разы.
g25 = bt[bt["year"] == 2025].set_index("model").loc[ORDER]
fig3 = go.Figure()
fig3.add_trace(go.Bar(
    x=list(g25.index), y=list(g25["predicted"]), name="точечный прогноз",
    marker_color=["#1a5fb4", "#3584e4", "#62a0ea", "#c01c28", "#26a269", "#e5a50a"],
    text=[("%.0f" % v) for v in g25["predicted"]], textposition="outside"))
fig3.add_trace(go.Scatter(
    x=list(g25.index), y=list(g25["actual"]), mode="markers", name="факт 2025",
    marker=dict(symbol="line-ns", size=14, color="#111"), showlegend=True))
fig3.add_trace(go.Scatter(
    x=list(g25.index), y=list(g25["q05"]), mode="lines", name="5–95%",
    line=dict(color="rgba(120,120,120,0.5)"), showlegend=False))
fig3.add_trace(go.Scatter(
    x=list(g25.index), y=list(g25["q95"]), mode="lines", name="5–95%",
    line=dict(color="rgba(120,120,120,0.5)"), fill="tonexty",
    fillcolor="rgba(200,200,200,0.25)", showlegend=False))
fig3.update_layout(height=520, template="plotly_white",
                   title="Прогноз на 2025: шесть моделей, один факт (5 203)",
                   yaxis_title="событий за год")
fig3.show()
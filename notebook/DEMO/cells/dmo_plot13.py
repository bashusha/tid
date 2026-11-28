# dmo.plot13 v1
# Fig11. T38: α/β падает с разрешением фона; прогноз — ширина интервалов.
fig11 = make_subplots(rows=1, cols=2,
                      subplot_titles=("α/β vs разрешение фона K (1, 3, 8, 16, 47)",
                                      "Прогноз 365 дн: эталон vs кусочный (90 % интервалы)"))
ks = [r["K"] for r in pr]
br = [r["branch_ratio"] for r in pr]
se = [r.get("se_branch_ratio", 0) for r in pr]
fig11.add_trace(go.Scatter(x=ks, y=br, mode="lines+markers+text",
                           text=[("%.3f" % v) for v in br], textposition="bottom right",
                           error_y=dict(type="data", array=se, visible=True),
                           line=dict(color="#c01c28", width=2), showlegend=False),
                row=1, col=1)
fig11.add_hline(y=1.0, line=dict(color="#888", dash="dash"), row=1, col=1)
fig11.add_hline(y=0.4565, line=dict(color="#1a5fb4", dash="dot"), row=1, col=1)
for name, q, col in (("эталон", fc["baseline"], "#94a1b2"),
                     ("кусочный", fc["piecewise"], "#26a269")):
    fig11.add_trace(go.Scatter(x=[q["q05"], q["q95"]], y=[name, name],
                               mode="lines+markers", name=name,
                               line=dict(color=col, width=6),
                               marker=dict(size=8, color=col)), row=1, col=2)
fig11.add_trace(go.Scatter(x=[fc["baseline"]["mean"], fc["piecewise"]["mean"]],
                           y=["эталон", "кусочный"], mode="markers", showlegend=False,
                           marker=dict(symbol="line-ns", size=16, color="#111")), row=1, col=2)
fig11.update_layout(height=420, template="plotly_white",
                    title="Чем точнее учитываем смену уровней, тем ниже α/β: 0,98 (один уровень) → 0,46 (режимы); 1,0 = взрывной рост")
fig11.update_xaxes(title_text="K — число уровней фона (1 = один уровень, 3 = режимы)", row=1, col=1)
fig11.update_yaxes(title_text="α/β — вторичных событий на одно событие", row=1, col=1)
fig11.update_xaxes(title_text="событий за 365 дней", row=1, col=2)
fig11.show()

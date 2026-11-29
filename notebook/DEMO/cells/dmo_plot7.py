# dmo.plot7 v1
# Fig5. Кампании: факт по годам, прогноз на 2026 (полный) и 2027.
import numpy as np

rng7 = np.random.default_rng(42)
labels = ["2023", "2024", "2025", "2026*", "2027 (прогноз)"]
fact = [int(frag_year.loc[y, "n_fragments"]) if y in frag_year.index else 0 for y in (2023, 2024, 2025, 2026)]
fig5 = go.Figure()
fig5.add_trace(go.Bar(x=labels[:4], y=fact, name="факт, кампаний/год",
                      marker_color=["#26a269"] * 3 + ["#a6d189"], text=fact,
                      textposition="outside"))
for i, yr in enumerate((2026, 2027)):
    draws = rng7.poisson(frag_lam52 * 52, 4000)
    fig5.add_trace(go.Scatter(x=[labels[3 + i]], y=[float(np.mean(draws))], mode="markers",
                              name="прогноз (текущая интенсивность)",
                              marker=dict(symbol="diamond", size=13, color="#c01c28")))
    fig5.data[-1].showlegend = (i == 0)
    fig5.add_trace(go.Scatter(x=[labels[3 + i]] * 2,
                              y=[float(np.quantile(draws, 0.05)), float(np.quantile(draws, 0.95))],
                              mode="lines", showlegend=False,
                              line=dict(width=9, color="rgba(192,28,40,0.25)")))
fig5.add_annotation(x=3, y=1.0, yref="paper", text="2026 — неполный год",
                    showarrow=False, font=dict(size=9, color="#888"))
fig5.update_layout(height=430, template="plotly_white", showlegend=True,
                   title="Кампании (серии событий): факт и прогноз по текущей интенсивности")
fig5.update_yaxes(title_text="кампаний/год")
fig5.show()

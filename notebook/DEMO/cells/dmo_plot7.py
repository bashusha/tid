# dmo.plot7 v1
# Fig5. Кампании: факт по годам, прогноз 2026 (полный) и 2027.
import numpy as np

sd = pd.to_datetime(frag["start"])
yrs = sorted(sd.dt.year.unique().tolist())
fact = [int((sd.dt.year == y).sum()) for y in yrs]
labels = [str(y) for y in yrs[:-1]] + [str(yrs[-1]) + "*", "2027 (прогноз)"]
rng7 = np.random.default_rng(42)
fig5 = go.Figure()
fig5.add_trace(go.Bar(x=labels[:len(yrs)], y=fact, name="факт, кампаний/год",
                      marker_color="#26a269", text=fact, textposition="outside"))
for i, yr in enumerate((2026, 2027)):
    draws = rng7.poisson(frag_lam52 * 52, 4000)
    lab = labels[len(yrs) - 1] if yr == 2026 else labels[-1]
    fig5.add_trace(go.Scatter(x=[lab], y=[float(np.mean(draws))], mode="markers",
                              name="прогноз (текущая интенсивность)",
                              marker=dict(symbol="diamond", size=13, color="#c01c28")))
    fig5.data[-1].showlegend = (i == 0)
    fig5.add_trace(go.Scatter(x=[lab] * 2, y=[float(np.quantile(draws, 0.05)),
                                              float(np.quantile(draws, 0.95))],
                              mode="lines", showlegend=False,
                              line=dict(width=9, color="rgba(192,28,40,0.25)")))
fig5.update_layout(height=430, template="plotly_white",
                   title="Кампании: факт и прогноз по текущей интенсивности (2026* — неполный год)")
fig5.update_yaxes(title_text="кампаний/год")
fig5.show()

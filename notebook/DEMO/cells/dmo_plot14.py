# dmo.plot14 v1
# Fig12. Годовая частота при текущем режиме (CDF).
import numpy as np

rng12 = np.random.default_rng(7)
N = 200000
r = 1.0 / an
draws = rng12.negative_binomial(r, r / (r + base_year), N)
q05, q50, q95 = np.quantile(draws, [0.05, 0.5, 0.95])
xs = np.sort(draws)
ys = np.arange(1, N + 1) / N
fig12 = go.Figure()
fig12.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="текущий режим",
                           line=dict(color="#1a5fb4", width=2)))
fig12.update_layout(height=440, template="plotly_white",
                    title="Годовая частота при текущем режиме (NB2): медиана %.0f, 90 %% [%.0f; %.0f]"
                          % (q50, q05, q95))
fig12.update_xaxes(title_text="событий за год")
fig12.update_yaxes(title_text="накопленная вероятность")
fig12.show()

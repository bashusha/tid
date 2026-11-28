# dmo.plot14 v1
# Fig12. Годовая частота при текущем режиме: 90% интервал и сценарии.
import numpy as np

rng12 = np.random.default_rng(7)
N = 200000
r = base_year
draws = rng12.negative_binomial(r, r / (r + base_year), N)
q05, q50, q95 = np.quantile(draws, [0.05, 0.5, 0.95])
p20 = float((draws > 20000).mean())
xs = np.sort(draws)
ys = np.arange(1, N + 1) / N
fig12 = go.Figure()
fig12.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="текущий режим",
                           line=dict(color="#1a5fb4", width=2)))
fig12.add_vline(x=q50, line=dict(color="#111", width=2),
                annotation_text="медиана %.0f" % q50)
fig12.add_vline(x=q05, line=dict(color="#888", dash="dash"),
                annotation_text="q05 %.0f" % q05)
fig12.add_vline(x=q95, line=dict(color="#888", dash="dash"),
                annotation_text="q95 %.0f" % q95)
fig12.add_vline(x=base_year * 2.57, line=dict(color="#e5a50a", dash="dot"),
                annotation_text="скачок x2,57")
fig12.add_vline(x=base_year * 4.2, line=dict(color="#c01c28", dash="dot"),
                annotation_text="скачок x4,2")
fig12.update_layout(height=460, template="plotly_white",
                    title="Годовая частота при текущем режиме: 90%% интервал [%.0f; %.0f]; P(>20 тыс.)=%.1f %%" % (q05, q95, 100 * p20))
fig12.update_xaxes(title_text="событий за год")
fig12.update_yaxes(title_text="накопленная вероятность")
fig12.show()

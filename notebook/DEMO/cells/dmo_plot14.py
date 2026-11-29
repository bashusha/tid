# dmo.plot14 v1
# Fig12. Годовая частота: предиктив Hawkes с неопределённостью параметров.
q = np.quantile(haw_q52, [0.05, 0.5, 0.95])
xs = np.sort(haw_q52)
ys = np.arange(1, len(xs) + 1) / len(xs)
fig12 = go.Figure()
fig12.add_trace(go.Scatter(x=xs, y=ys, mode="lines", name="предиктив Hawkes",
                           line=dict(color="#1a5fb4", width=2)))
fig12.update_layout(height=440, template="plotly_white",
                    title="Годовая частота: предиктив Hawkes (с неопределённостью параметров): "
                          "медиана %.0f, 90 %% [%.0f; %.0f], P(>20 тыс.)=%.1f %%"
                          % (q[1], q[0], q[2], 100 * float((haw_q52 > 20000).mean())))
fig12.update_xaxes(title_text="событий за год")
fig12.update_yaxes(title_text="накопленная вероятность")
fig12.show()

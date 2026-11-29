# dmo.plot9 v1
# Fig7. Аэропорты (T37, реальные favt): недельные старты + break 2026W10.
widx = {w: i for i, w in enumerate(weeks6)}


def _w(d):
    y, w, _ = d.isocalendar()
    return "%dW%03d" % (y, w)


    i = widx[w]
    fig.add_shape(type="line", x0=i, x1=i, y0=0, y1=1, yref="paper",
                  line=dict(color=color, width=width, dash=dash))
    fig.add_annotation(x=i, y=1.02, yref="paper", text=text, showarrow=False,
                       font=dict(size=9, color=color))


fig7 = go.Figure()
fig7.add_trace(go.Bar(x=weeks6, y=starts6, name="старты эпизодов/нед",
                      marker_color="#26a269"))
fig7.update_layout(height=460, template="plotly_white",
                   title="Аэропорты (реальные favt, T37): break 2026W10; 2024–2025 — ramp захвата канала",
                   xaxis_title="неделя (ISO, MSK)", yaxis_title="стартов/нед")
fig7.update_xaxes(nticks=14)
fig7.show()

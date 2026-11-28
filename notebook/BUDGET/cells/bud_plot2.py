# bud.plot2 v1
# Fig2. 9 месяцев: расходы, оборона+безопасность и их доля.
fig2 = make_subplots(specs=[[{"secondary_y": True}]])
fig2.add_trace(go.Bar(x=list(nine.index), y=list(nine["расходы"]), name="расходы (9М)",
                      marker_color="#94a1b2"), secondary_y=False)
fig2.add_trace(go.Bar(x=list(nine.index), y=list(nine["оборона+безопасность"]),
                      name="оборона+безопасность (9М)", marker_color="#c01c28"),
               secondary_y=False)
fig2.add_trace(go.Scatter(x=list(nine.index), y=list(nine["доля_об_без"]),
                          mode="lines+markers+text", name="доля, %",
                          text=[("%.1f%%" % v) for v in nine["доля_об_без"]],
                          textposition="top center",
                          line=dict(color="#111", width=2)), secondary_y=True)
fig2.update_layout(height=440, template="plotly_white", barmode="group",
                   title="9 месяцев: доля обороны и безопасности в расходах 55,9 % → 73,0 %")
fig2.update_yaxes(title_text="млрд грн", secondary_y=False)
fig2.update_yaxes(title_text="доля, %", secondary_y=True, range=[40, 80])
fig2.show()

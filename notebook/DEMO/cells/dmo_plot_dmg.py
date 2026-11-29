# dmo.plot_dmg v1
# Fig15. Атаки и поражения (v1, верхняя граница) + доля по годам.
figd = make_subplots(rows=2, cols=1, shared_xaxes=False, vertical_spacing=0.12,
                     subplot_titles=("Атаки и поражения по неделям (v2 (текущая))",
                                     "Доля поражений по годам (разметка 400 сообщений)"))
figd.add_trace(go.Bar(x=wk_dmg["week"], y=wk_dmg["attacks"], name="атаки",
                      marker_color="#94a1b2"), row=1, col=1)
figd.add_trace(go.Bar(x=wk_dmg["week"], y=wk_dmg["damage"], name="поражения",
                      marker_color="#c01c28"), row=1, col=1)
yrs = sorted({w[:4] for w in wk_dmg["week"]})
sh = [100 * wk_dmg[wk_dmg["week"].str.startswith(y)]["damage"].sum() /
      max(wk_dmg[wk_dmg["week"].str.startswith(y)]["attacks"].sum(), 1) for y in yrs]
figd.add_trace(go.Bar(x=yrs, y=sh, name="доля, %", marker_color="#e5a50a",
                      text=["%.0f%%" % v for v in sh], textposition="outside"), row=2, col=1)
figd.update_layout(height=560, template="plotly_white", showlegend=True,
                   title="Поражения (v1): 5 312 (27,2 %) — верхняя граница; v2: дедуп (канал,id), mixed отдельно, правило 48 ч")
figd.update_yaxes(title_text="событий/нед", row=1, col=1)
figd.update_yaxes(title_text="доля, %", row=2, col=1)
figd.show()

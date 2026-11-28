# bud.plot3 v1
# Fig3. 2027 проект против плана 2026.
p26 = ann[(ann["year"] == 2026) & (ann["indicator"].isin(["доходы", "расходы", "дефицит"]))]
p27 = ann[(ann["year"] == 2027) & (ann["indicator"].isin(["доходы", "расходы", "дефицит"]))]
inds = ["доходы", "расходы", "дефицит"]
fig3 = go.Figure()
fig3.add_trace(go.Bar(x=inds, y=[float(p26[p26["indicator"] == i]["plan"].iloc[0]) for i in inds],
                      name="план 2026", marker_color="#1a5fb4"))
fig3.add_trace(go.Bar(x=inds, y=[float(p27[p27["indicator"] == i]["plan"].iloc[0]) for i in inds],
                      name="проект 2027", marker_color="#e5a50a"))
fig3.update_layout(height=420, template="plotly_white", barmode="group",
                   title="2027 проект против плана 2026: расходы +52,5 %, дефицит ниже плана")
fig3.update_yaxes(title_text="млрд грн")
fig3.show()

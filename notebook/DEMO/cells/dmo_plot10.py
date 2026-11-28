# dmo.plot10 v1
# Fig8. Бюджет UA: коридор трендов (факт vs планы, расходы).
import numpy as np

r = ann[ann["indicator"] == "расходы"].set_index("year").sort_index()
fy = np.array([y for y in r.index if not np.isnan(r.loc[y, "fact"])], dtype=float)
fv = r.loc[fy, "fact"].to_numpy(dtype=float)
py = np.array(list(r.index), dtype=float)
pv = r["plan"].to_numpy(dtype=float)
ok = ~np.isnan(pv)
cf = np.polyfit(fy, np.log(fv), 1)
cp = np.polyfit(py[ok], np.log(pv[ok]), 1)
yy = np.arange(2022, 2028)
fact_tr = np.exp(np.polyval(cf, yy))
plan_tr = np.exp(np.polyval(cp, yy))
fig8 = go.Figure()
fig8.add_trace(go.Bar(x=py, y=pv, name="план", marker_color="#94a1b2"))
fig8.add_trace(go.Bar(x=fy, y=fv, name="факт", marker_color="#26a269"))
fig8.add_trace(go.Scatter(x=yy, y=fact_tr, name="тренд факта +24,9 %/год",
                          line=dict(color="#c01c28", width=2)))
fig8.add_trace(go.Scatter(x=yy, y=plan_tr, name="тренд планов +32,7 %/год",
                          line=dict(color="#e5a50a", width=2, dash="dash")))
fig8.add_trace(go.Scatter(
    x=list(yy) + list(yy[::-1]),
    y=list(np.maximum(fact_tr, plan_tr)) + list(np.minimum(fact_tr, plan_tr)[::-1]),
    fill="toself", name="коридор", line=dict(width=0),
    fillcolor="rgba(200,200,200,0.25)"))
fig8.update_layout(height=460, template="plotly_white",
                   title="Расходы UA: коридор трендов (сценарий, не прогноз; проект 2027 — политическое решение)")
fig8.update_yaxes(title_text="млрд грн")
fig8.show()

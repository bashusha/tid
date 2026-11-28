# bud.trend v1
# Fig4. Коридор: экспоненциальный тренд по факту vs по планам (расходы).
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
print("тренд факта: %.1f %% / год; тренд планов: %.1f %% / год"
      % (100 * (np.exp(cf[0]) - 1), 100 * (np.exp(cp[0]) - 1)))
print("расходы-2027: факт-тренд %.0f, план-тренд %.0f, проект 7272" %
      (fact_tr[-1], plan_tr[-1]))
fig4 = go.Figure()
fig4.add_trace(go.Bar(x=py, y=pv, name="план", marker_color="#94a1b2"))
fig4.add_trace(go.Bar(x=fy, y=fv, name="факт", marker_color="#26a269"))
fig4.add_trace(go.Scatter(x=yy, y=fact_tr, name="тренд факта (эксп.)",
                          line=dict(color="#c01c28", width=2)))
fig4.add_trace(go.Scatter(x=yy, y=plan_tr, name="тренд планов (эксп.)",
                          line=dict(color="#e5a50a", width=2, dash="dash")))
fig4.add_trace(go.Scatter(x=list(yy) + list(yy[::-1]),
                          y=list(np.maximum(fact_tr, plan_tr)) + list(np.minimum(fact_tr, plan_tr)[::-1]),
                          fill="toself", name="коридор", line=dict(width=0),
                          fillcolor="rgba(200,200,200,0.25)"))
fig4.update_layout(height=460, template="plotly_white",
                   title="Расходы: коридор трендов — факт vs планы (сценарий, не прогноз; проект 2027 — политическое решение)")
fig4.update_yaxes(title_text="млрд грн")
fig4.show()

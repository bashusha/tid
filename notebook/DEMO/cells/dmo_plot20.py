# dmo.plot20 v1
# Fig19. Бюджет РФ: исполнение 2011–2026 и детализация до 2021.
fig19 = make_subplots(rows=1, cols=2, subplot_titles=(
    "Доходы, расходы, дефицит (трлн руб.; 2026 — 9 мес.)",
    "Оборона и безопасность, % расходов (детализация до 2021)"))
ys = sorted(rf_exp)
fig19.add_trace(go.Bar(x=ys, y=[rf_inc[y][0] / 1000 for y in ys], name="доходы",
                       marker_color="#26a269"), row=1, col=1)
fig19.add_trace(go.Bar(x=ys, y=[rf_exp[y][0] / 1000 for y in ys], name="расходы",
                       marker_color="#1a5fb4"), row=1, col=1)
fig19.add_trace(go.Scatter(x=ys, y=[rf_def[y][0] / 1000 for y in ys], name="дефицит",
                           line=dict(color="#c01c28", width=2)), row=1, col=1)
def_s = rfb[rfb["section_code"] == "Национальная оборона"].copy()
sec_s = rfb[rfb["section_code"] == "Национальная безопасность и правоохранительная деятельность"].copy()
for df in (def_s, sec_s):
    df["year"] = df["period"].str[:4].astype(int)
    df["q"] = df["period"].str[-1].astype(int)
exp_q4 = {y: v for y, (v, q) in rf_exp.items()}
share = {}
for y in sorted(set(def_s["year"])):
    d = def_s[(def_s["year"] == y)].sort_values("q").iloc[-1]["rub_mlrd"]
    s = sec_s[(sec_s["year"] == y)].sort_values("q").iloc[-1]["rub_mlrd"]
    if y in exp_q4:
        share[y] = 100 * (d + s) / exp_q4[y]
fig19.add_trace(go.Scatter(x=list(share), y=list(share.values()),
                           mode="lines+markers", name="оборона+безопасность, %",
                           line=dict(color="#e5a50a", width=2)), row=1, col=2)
fig19.update_layout(height=460, template="plotly_white",
                    title="Бюджет РФ: исполнение (план не публикуется); детализация 03/04 закрыта с 2022")
fig19.update_yaxes(title_text="трлн руб.", row=1, col=1)
fig19.update_yaxes(title_text="% расходов", row=1, col=2)
fig19.show()

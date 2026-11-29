# dmo.plot19 v1
# Fig17. Регионы: события по годам, переключатель (2023–2026).
b = base2_day.copy()
b["year"] = pd.to_datetime(b["date"]).dt.year
b["events"] = pd.to_numeric(b["events"])
top = b.groupby("territory")["events"].sum().sort_values(ascending=False).head(20).index
bb = b[b["territory"].isin(top)]
tot = bb.groupby(["territory", "year"])["events"].sum().unstack(fill_value=0)
tot = tot.loc[top]
fig17 = go.Figure()
for i, yr in enumerate(sorted(tot.columns)):
    fig17.add_trace(go.Bar(x=list(tot.index), y=list(tot[yr]), name=str(yr),
                           visible=(i == 0), marker_color="#1a5fb4"))
buttons = [dict(label=str(yr), method="update",
                args=[{"visible": [j == i for j in range(len(tot.columns))]},
                      {"title": "События по регионам, %s" % yr}])
           for i, yr in enumerate(sorted(tot.columns))]
fig17.update_layout(height=480, template="plotly_white",
                    updatemenus=[dict(type="buttons", direction="right", x=0, y=1.15, buttons=buttons)],
                    title="События по регионам (топ-20) — переключатель по годам")
fig17.update_xaxes(tickangle=-40)
fig17.update_yaxes(title_text="событий за год")
fig17.show()

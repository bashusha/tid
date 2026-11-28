# s2.plot2 v1
terr_total = (day_df.groupby("territory", as_index=False)["events"].sum()
              .sort_values("events", ascending=False).reset_index(drop=True))
top = terr_total.head(15)
month_type = Counter()
for e in base2:
    month_type[("%04d-%02d" % (e["t"].year, e["t"].month), e["ty"])] += 1
months = sorted({m for m, _ in month_type})
types = ["бпла", "ракетная", "эвакуация", "минирование", "перекрытие"]
colors = ["#1a5fb4", "#e66100", "#26a269", "#a51d2d", "#77767b"]

fig2 = make_subplots(rows=1, cols=2, column_widths=[0.42, 0.58],
                     subplot_titles=("Топ-15 территорий (всё время, все типы)",
                                     "Месяцы по типам (индекс = бпла + ракетная)"))
fig2.add_trace(go.Bar(x=top["events"], y=top["territory"], orientation="h",
                      marker_color="#1a5fb4", name="события",
                      text=top["events"], textposition="outside"),
               row=1, col=1)
for ty, c in zip(types, colors):
    fig2.add_trace(go.Bar(x=months, y=[month_type.get((m, ty), 0) for m in months],
                          name=ty, marker_color=c), row=1, col=2)
fig2.update_layout(barmode="stack", height=520, template="plotly_white",
                   title="S2. Топ территорий и типовая структура по месяцам")
fig2.update_xaxes(title_text="событий", row=1, col=1)
fig2.update_yaxes(title_text="событий/месяц", row=1, col=2)
fig2.show()

share = {ty: month_type_sum for ty, month_type_sum in
         ((ty, sum(month_type.get((m, ty), 0) for m in months)) for ty in types)}
idx_share = (share["бпла"] + share["ракетная"]) / sum(share.values())
print("топ-5:", ", ".join("%s %d" % (r.territory, r.events)
                          for r in top.head(5).itertuples()))
print("индексные типы: бпла %d + ракетная %d = %d (%.1f%% базы)"
      % (share["бпла"], share["ракетная"], share["бпла"] + share["ракетная"],
         100 * idx_share))
print("вне индекса: эвакуация %d, минирование %d, перекрытие %d"
      % (share["эвакуация"], share["минирование"], share["перекрытие"]))
print("месяцев:", len(months), months[0], "...", months[-1])
# s2.plot1 v1
idx_day = Counter(e["t"].date() for e in base2 if e["ty"] in INDEX_TYPES)
alldays = []
cur = d0
while cur <= d1:
    alldays.append(cur)
    cur += timedelta(days=1)
daily = [idx_day.get(d, 0) for d in alldays]
roll = []
for i in range(len(daily)):
    lo = max(0, i - 6)
    roll.append(round(sum(daily[lo:i + 1]) / (i + 1 - lo), 2))
weekly = dict(sync_weekly)

fig1 = make_subplots(rows=2, cols=1, shared_xaxes=False,
                     vertical_spacing=0.12,
                     subplot_titles=("Индекс-события по дням (бпла + ракетная),"
                                     " тонкая линия — день, толстая — среднее 7д",
                                     "Суммарный недельный ряд (ISO, понедельник)"))
fig1.add_trace(go.Scatter(x=alldays, y=daily, mode="lines",
                          name="день", line=dict(width=1, color="#1a5fb4")),
               row=1, col=1)
fig1.add_trace(go.Scatter(x=alldays, y=roll, mode="lines", name="среднее 7д",
                          line=dict(width=2.2, color="#1a5fb4")), row=1, col=1)
fig1.add_trace(go.Bar(x=list(weekly), y=[weekly[w] for w in weekly],
                      name="неделя", marker_color="#26a269"), row=2, col=1)
for d in EYE_PRIOR:
    for r in (1, 2):
        fig1.add_vline(x=pd.Timestamp(d), line=dict(color="#b00", dash="dash", width=1), row=r,
                       col=1)
fig1.add_annotation(x=pd.Timestamp(EYE_PRIOR[0]), y=1.0, xref="x", yref="paper",
                    text="2024-08-01", showarrow=False, font=dict(color="#b00"),
                    yshift=8)
fig1.add_annotation(x=pd.Timestamp(EYE_PRIOR[1]), y=1.0, xref="x", yref="paper",
                    text="2026-05-30", showarrow=False, font=dict(color="#b00"),
                    yshift=8)
fig1.update_layout(height=620, template="plotly_white",
                   title="S2. Индекс частоты: день и неделя (events2)")
fig1.update_xaxes(title_text="период наблюдений (MSK)", row=2, col=1)
fig1.update_yaxes(title_text="событий/день", row=1, col=1)
fig1.update_yaxes(title_text="событий/неделю", row=2, col=1)
fig1.show()

print("дней в ряду:", len(alldays), "| недель:", len(weekly))
print("событий индекса:", sum(daily), "| максимум дня:", max(daily),
      "| максимум недели:", max(weekly.values()))
print("среднее/день: %.2f | среднее/неделю: %.2f"
      % (sum(daily) / len(daily), sum(weekly.values()) / len(weekly)))
# dmo.plot11 v1
# Fig9. Внешние контуры: общая ось дат, средние до/после tau (форма — рампа).
fig9 = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                     subplot_titles=("Индекс (events2), нед — two_lines tau 2026W23",
                                     "ACLED (Battles/Expl/Remote/VAC), нед — tau 2025-11-08 (рампа!)",
                                     "Energy (удары по объектам), мес — tau 2025-08"))
fig9.add_trace(go.Bar(x=idxw["date"], y=idxw["events"], name="индекс",
                      marker_color="#1a5fb4"), row=1, col=1)
fig9.add_trace(go.Scatter(x=acl["date"], y=acl["events"], mode="lines",
                          name="ACLED", line=dict(color="#c01c28", width=1.4)), row=2, col=1)
fig9.add_trace(go.Bar(x=en["date"], y=en["events"], name="energy",
                      marker_color="#e5a50a"), row=3, col=1)


def _seg_mean(fig, x, y, lo, hi, row):
    m = y[(x >= pd.Timestamp(lo)) & (x < pd.Timestamp(hi))].mean()
    fig.add_hline(y=float(m), line=dict(color="#444", dash="dot", width=1), row=row, col=1)


_seg_mean(fig9, acl["date"], acl["events"], "2021-01-01", "2025-11-08", 2)
_seg_mean(fig9, acl["date"], acl["events"], "2025-11-08", "2027-01-01", 2)
fig9.add_vline(x=pd.Timestamp("2025-11-08"), line=dict(color="#111", dash="dash"),
               row=2, col=1)
fig9.add_vline(x=pd.Timestamp("2026-07-15"), line=dict(color="#888", dash="dot"),
               row=2, col=1, annotation_text="визуальное ускорение",
               annotation_font_size=9)
fig9.add_vline(x=pd.Timestamp("2026-05-30"), line=dict(color="#111", dash="dash"),
               row=1, col=1)
fig9.add_vline(x=pd.Timestamp("2025-08-01"), line=dict(color="#111", dash="dash"),
               row=3, col=1)
fig9.update_layout(height=720, template="plotly_white", showlegend=False,
                   title="Рост постепенный: two_lines ставит tau, но форма — рампа (точки — средние до/после)")
fig9.update_yaxes(title_text="событий/нед", row=1, col=1)
fig9.update_yaxes(title_text="событий/нед", row=2, col=1)
fig9.update_yaxes(title_text="событий/мес", row=3, col=1)
fig9.update_xaxes(range=["2021-06-01", "2027-01-01"])
fig9.show()

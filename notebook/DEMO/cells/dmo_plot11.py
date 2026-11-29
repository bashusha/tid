# dmo.plot11 v1
# Fig9. Внешние контуры: индекс, ACLED, энергетика (общая ось).
fig9 = make_subplots(rows=3, cols=1, shared_xaxes=True, vertical_spacing=0.08,
                     subplot_titles=("Индекс (неделя)", "ACLED (неделя)", "Энергетика (месяц)"))
fig9.add_trace(go.Bar(x=idxw["date"], y=idxw["events"], name="индекс",
                      marker_color="#1a5fb4"), row=1, col=1)
fig9.add_trace(go.Scatter(x=acl["date"], y=acl["events"], mode="lines",
                          name="ACLED", line=dict(color="#c01c28", width=1.4)), row=2, col=1)
fig9.add_trace(go.Bar(x=en["date"], y=en["events"], name="энергетика",
                      marker_color="#e5a50a"), row=3, col=1)
fig9.add_annotation(x=pd.Timestamp("2026-05-30"), y=1.0, yref="paper", xref="x",
                    text="two_lines ×4,2 (logml −975 vs line −1066)", showarrow=True,
                    arrowhead=2, font=dict(size=9), row=1, col=1)
fig9.add_annotation(x=pd.Timestamp("2025-11-08"), y=1.0, yref="paper", xref="x",
                    text="рампа (two_lines −1517 vs line −1551)", showarrow=True,
                    arrowhead=2, font=dict(size=9), row=2, col=1)
fig9.add_annotation(x=pd.Timestamp("2025-08-01"), y=1.0, yref="paper", xref="x",
                    text="two_lines −181 vs line −194", showarrow=True,
                    arrowhead=2, font=dict(size=9), row=3, col=1)
fig9.update_layout(height=700, template="plotly_white", showlegend=False,
                   title="Внешние контуры: рост постепенный (рампа), не ступень")
fig9.update_yaxes(title_text="событий/нед", row=1, col=1)
fig9.update_yaxes(title_text="событий/нед", row=2, col=1)
fig9.update_yaxes(title_text="событий/мес", row=3, col=1)
fig9.show()

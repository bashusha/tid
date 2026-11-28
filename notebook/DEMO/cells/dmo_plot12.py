# dmo.plot12 v1
# Fig10. Объектный контур (украинские источники): упоминания объектов по неделям + tau 2026W24.
mix = ukl["objects"].value_counts()
fig10 = make_subplots(rows=1, cols=2, column_widths=[0.72, 0.28],
                      subplot_titles=("Сообщения с объектами/нед (tau 2026W24)",
                                      "Микс объектов"))
fig10.add_trace(go.Bar(x=uk["date"], y=uk["messages"], name="сообщений/нед",
                       marker_color="#c01c28"), row=1, col=1)
fig10.add_vline(x=pd.Timestamp("2026-06-08"), line=dict(color="#111", dash="dash"),
                row=1, col=1)
fig10.add_trace(go.Bar(y=list(mix.index), x=list(mix.values), orientation="h",
                       marker_color="#1a5fb4", showlegend=False), row=1, col=2)
fig10.update_layout(height=440, template="plotly_white",
                    title="Укр. источники: объектный контур (K5), 5 565 сообщений; tau W24 — синхронно с индексом (репортинг)")
fig10.update_xaxes(title_text="неделя", row=1, col=1)
fig10.show()

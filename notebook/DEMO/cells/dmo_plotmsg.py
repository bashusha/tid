# dmo.plotmsg v1
# Fig14. Сообщения и события: один процесс, разные задержки.
figm = make_subplots(rows=2, cols=1, shared_xaxes=True, vertical_spacing=0.1,
                     subplot_titles=("Сообщения/нед (tau 2026W18)", "Склеенные события/нед (tau 2026W23)"))
figm.add_trace(go.Bar(x=mw["date"], y=mw["messages"], name="сообщения",
                      marker_color="#c01c28"), row=1, col=1)
figm.add_trace(go.Bar(x=ew["date"], y=ew["events"], name="события",
                      marker_color="#26a269"), row=2, col=1)
figm.update_layout(height=560, template="plotly_white", showlegend=False,
                   title="Сообщения реагируют на ~5 недель раньше склеенных событий (φ 37 против 7,5)")
figm.update_yaxes(title_text="сообщений/нед", row=1, col=1)
figm.update_yaxes(title_text="событий/нед", row=2, col=1)
figm.show()

# dmo.plot7 v1 (источник: s3.plot5 v1, verbatim; fig5 S3 = Fig7 DEMO)
# Fig5. Фрагменты: факт vs прогноз (сверху) и λ по территориям (снизу).
fig5 = make_subplots(
    rows=2, cols=1, shared_xaxes=False, vertical_spacing=0.18,
    subplot_titles=("Фрагменты (кампании) по годам: факт vs прогноз Пуассона "
                    "без тренда (2026 — неполный год)",
                    "λ фрагментов по территориям (топ-15), фрагментов/день"),
    row_heights=[0.45, 0.55])
fig5.add_trace(go.Bar(x=list(frag_year["year"]), y=list(frag_year["n_fragments"]),
                      name="факт, фрагментов/год", marker_color="#26a269"),
               row=1, col=1)
fig5.add_trace(go.Scatter(x=list(bt_frag["year"]), y=list(bt_frag["predicted"]),
                          mode="markers", name="прогноз (λ из train)",
                          marker=dict(symbol="x", size=13, color="#c01c28",
                                      line=dict(width=2))), row=1, col=1)
fig5.add_trace(go.Bar(y=list(frag_top["territory"]),
                      x=list(frag_top["lambda_per_day"]), orientation="h",
                      name="λ фрагментов/день", marker_color="#1a5fb4",
                      showlegend=False), row=2, col=1)
fig5.update_layout(height=680, template="plotly_white",
                   title="Модель фрагментов: своя шкала (число кампаний); "
                         "кампании растут, модель без тренда — нет")
fig5.update_yaxes(title_text="фрагментов/год", row=1, col=1)
fig5.update_yaxes(title_text="фрагментов/день (λ)", row=2, col=1)
fig5.show()

import numpy as np

# прогноз числа кампаний на 2026 (полный год) и 2027 — по текущей интенсивности
rng7 = np.random.default_rng(42)
for yr in (2026, 2027):
    draws = rng7.poisson(frag_lam52 * 52, 4000)
    fig5.add_trace(go.Scatter(x=[yr], y=[float(np.mean(draws))], mode="markers",
                              name="прогноз (текущая интенсивность)",
                              marker=dict(symbol="diamond", size=12, color="#c01c28")),
                   row=1, col=1)
    fig5.add_trace(go.Scatter(x=[yr, yr], y=[float(np.quantile(draws, 0.05)),
                                             float(np.quantile(draws, 0.95))],
                              mode="lines", showlegend=False,
                              line=dict(width=8, color="rgba(192,28,40,0.25)")),
                   row=1, col=1)
fig5.add_annotation(x=2026, y=1.0, yref="paper", text="2026 неполный",
                    showarrow=False, font=dict(size=9, color="#888"))

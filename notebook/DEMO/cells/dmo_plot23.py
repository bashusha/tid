# dmo.plot23 v1
# Fig13. Иерархия: кто тянется вверх (θ>1), кто к общему уровню (θ<1).
hh = fit_hier(dates, terr, yp)
a, lam = hh["a"], hh["lam"]
e1, e2 = math.exp(hh["d1"]), math.exp(hh["d1"] + hh["d2"])
da = [date.fromisoformat(d) for d in dates]
per = np.where(np.array([x >= REGIMES[1][1] for x in da])[:, None], 2,
               np.where(np.array([x >= REGIMES[0][1] for x in da])[:, None], 1, 0))
n = np.stack([(per == j).sum(axis=0) for j in range(3)], axis=1)
Y = yp.sum(axis=0)
m = lam * (n[:, 0] + e1 * n[:, 1] + e2 * n[:, 2])
th = (a + Y) / (a + m)
POS = {"Белгородская область": (1, 5), "Курская область": (2, 5), "Брянская область": (1, 4),
       "Орловская область": (2, 4), "Воронежская область": (3, 5), "Ростовская область": (3, 6),
       "Краснодарский край": (2, 7), "Ставропольский край": (3, 7), "Крым и Севастополь": (1, 7),
       "Москва": (2, 3), "Московская область": (3, 3), "Калужская область": (2, 4),
       "Тульская область": (3, 4), "Рязанская область": (4, 4), "Тамбовская область": (4, 5),
       "Мурманская область": (1, 1), "Республика Коми": (2, 1), "Нижегородская область": (4, 3),
       "Республика Татарстан": (5, 4), "Самарская область": (5, 5), "Саратовская область": (5, 6),
       "Волгоградская область": (4, 6), "Чеченская Республика": (3, 8), "Республика Дагестан": (4, 8),
       "Кабардино-Балкарская Республика": (3, 9), "Республика Саха (Якутия)": (5, 2),
       "Алтайский край": (5, 7), "Калининградская область": (1, 2), "Новгородская область": (1, 3),
       "Санкт-Петербург": (1, 4), "Мурманская область ": (1, 1)}
xs, ys, txt, col = [], [], [], []
for i, t in enumerate(terr):
    if t == "Федеральный контур" or t not in POS and i > 40:
        continue
    x, yv = POS.get(t, (i % 6, i // 6))
    xs.append(x); ys.append(yv); txt.append("%.2f" % th[i]); col.append(th[i])
fig13 = go.Figure(go.Scatter(x=xs, y=ys, mode="markers+text", text=txt,
                             textposition="bottom center",
                             marker=dict(size=26, color=col, colorscale="RdYlGn",
                                         cmin=0.5, cmax=3.0, line=dict(width=1, color="#333"))))
fig13.update_layout(height=520, template="plotly_white", showlegend=False,
                    title="Иерархия: θ по территориям (зелёный = тянутся вверх, красный = к общему уровню); схема-плитки")
fig13.update_xaxes(visible=False); fig13.update_yaxes(visible=False)
fig13.show()

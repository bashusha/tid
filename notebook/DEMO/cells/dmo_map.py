# dmo.map v1
# Fig13. Иерархия θ на контурной карте (geoBoundaries ADM1, ODbL).
import json
import math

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
MAP = {
    "Белгородская область": "Belgorod Oblast", "Брянская область": "Bryansk Oblast",
    "Воронежская область": "Voronezh Oblast", "Калужская область": "Kaluga Oblast",
    "Краснодарский край": "Krasnodar Krai", "Курская область": "Kursk Oblast",
    "Московская область": "Moscow Oblast", "Мурманская область": "Murmansk Oblast",
    "Нижегородская область": "Nizhny Novgorod Oblast", "Орловская область": "Oryol Oblast",
    "Республика Дагестан": "Republic of Dagestan", "Ростовская область": "Rostov Oblast",
    "Рязанская область": "Ryazan Oblast", "Самарская область": "Samara Oblast",
    "Саратовская область": "Saratov Oblast", "Ставропольский край": "Stavropol Krai",
    "Тамбовская область": "Tambov Oblast", "Тульская область": "Tula Oblast",
    "Чеченская Республика": "Chechen Republic", "Республика Коми": "Republic of Komi",
    "Республика Татарстан": "Republic of Tatarstan",
    "Республика Саха (Якутия)": "Republic of Sakha (Yakutia)",
    "Алтайский край": "Altai Krai", "Калининградская область": "Kaliningrad Oblast",
    "Новгородская область": "Novgorod Oblast", "Пензенская область": "Penza Oblast",
    "Москва": "Moscow", "Санкт-Петербург": "Saint Petersburg",
    "Крым и Севастополь": "Republic of Crimea",
}

TOK = {
    "Волгоградская область": "Volgograd", "Кабардино-Балкарская Республика": "Kabardino",
    "Калининградская область": "Kaliningrad", "Крым и Севастополь": "Crimea",
    "Новосибирская область": "Novosibirsk", "Оренбургская область": "Orenburg",
    "Республика Башкортостан": "Bashkortostan", "Республика Дагестан": "Dagestan",
    "Республика Коми": "Komi", "Республика Саха (Якутия)": "Sakha",
    "Республика Татарстан": "Tatarstan", "Севастополь": "Sevastopol",
    "Челябинская область": "Chelyabinsk", "Чеченская Республика": "Chechnya",
}

geo = json.load(open(PROJECT / "data" / "geo" / "rus_adm1_simplified.geojson", encoding="utf-8"))
names = [f["properties"]["shapeName"] for f in geo["features"]]
z, loc, txt, unmapped = [], [], [], []
for i, t in enumerate(terr):
    nm = MAP.get(t)
    if (not nm or nm not in names) and t in TOK:
        nm = next((x for x in names if TOK[t].lower() in x.lower()), None)
    if nm and nm in names:
        loc.append(nm); z.append(float(th[i])); txt.append("%.2f" % th[i])
    else:
        unmapped.append(t)
fig_map = go.Figure(go.Choropleth(
    geojson=geo, locations=loc, z=z, text=txt, featureidkey="properties.shapeName",
    colorscale="RdYlGn", zmin=0.5, zmax=3.0,
    marker=dict(line=dict(width=0.4, color="#333"))))
fig_map.update_layout(height=560, template="plotly_white", geo=dict(visible=False),
                      title="Иерархия: θ по территориям (зелёный — тянутся вверх, красный — к общему уровню)")
fig_map.show()
print("сопоставлено:", len(loc), "из", len(terr), "| нет соответствия:", unmapped)

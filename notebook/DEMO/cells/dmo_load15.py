# dmo.load15 v1
rfb = pd.read_csv(PROJECT / "work" / "budget_rf" / "probe" / "mf_q3_2026_long.csv",
                  sep=";", encoding="utf-8-sig")
rfb["rub_mlrd"] = pd.to_numeric(rfb["rub_mlrd"], errors="coerce")


def _annual(series_code):
    sub = rfb[rfb["section_code"] == series_code].copy()
    sub["year"] = sub["period"].str[:4].astype(int)
    sub["q"] = sub["period"].str[-1].astype(int)
    out = {}
    for y, g in sub.groupby("year"):
        g = g.sort_values("q")
        out[y] = (float(g.iloc[-1]["rub_mlrd"]), int(g.iloc[-1]["q"]))
    return out


rf_inc = _annual("Доходы, всего")
rf_exp = _annual("Расходы, всего")
rf_def = _annual("Дефицит (-)/Профицит (+)")
print("РФ бюджет: лет", len(rf_exp), "| 2026 квартал:", rf_exp[2026][1])

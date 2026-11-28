# dmo.load7 v1
bud = pd.read_csv(PROJECT / "work" / "ua_budget" / "plan_fact_quarters.csv",
                  sep=";", encoding="utf-8-sig")


def _num(x):
    try:
        return float(str(x).replace("\u00a0", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return float("nan")


bud["plan_n"] = bud["plan"].map(_num)
bud["fact_n"] = bud["fact"].map(_num)
ann = bud[bud["quarter"].isin(["12M", "год"])][["year", "indicator", "plan_n", "fact_n"]]
ann = ann.rename(columns={"plan_n": "plan", "fact_n": "fact"})
ann.loc[ann["year"] == 2027, "fact"] = float("nan")
print("бюджет: строк", len(bud), "| годов", sorted(bud["year"].unique()))

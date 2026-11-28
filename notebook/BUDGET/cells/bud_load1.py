# bud.load1 v1
bud = pd.read_csv(BUD / "plan_fact_quarters.csv", sep=";", encoding="utf-8-sig")


def num(x):
    try:
        return float(str(x).replace("\u00a0", "").replace(" ", "").replace(",", "."))
    except ValueError:
        return float("nan")


bud["plan_n"] = bud["plan"].map(num)
bud["fact_n"] = bud["fact"].map(num)
# кварталы в источнике — КУМУЛЯТИВНЫЕ контрольные точки: Q1, H1, 9M, 12M
# (2027 — строка «год», проект; факта нет — fact_n -> NaN)
ann = bud[bud["quarter"].isin(["12M", "год"])].copy()
ann.loc[ann["year"] == 2027, "fact_n"] = float("nan")
ann = ann[["year", "indicator", "plan_n", "fact_n"]].rename(
    columns={"plan_n": "plan", "fact_n": "fact"})
nine = bud[bud["quarter"] == "9M"].pivot_table(
    index="year", columns="indicator", values="fact_n", aggfunc="first")
nine["оборона+безопасность"] = nine["оборона"] + nine["безопасность"]
nine["доля_об_без"] = 100 * nine["оборона+безопасность"] / nine["расходы"]
print("строк:", len(bud), "| годов:", sorted(bud["year"].unique()))
print(nine[["расходы", "оборона+безопасность", "доля_об_без"]].round(1))
nine.round(1).head()

# dmo.load_dmg v2
dmg = pd.read_csv(PROJECT / "tasks" / "T45_damage_classifier" / "damage_weekly_v2.csv",
                  sep=";", encoding="utf-8-sig")
dmg["week"] = dmg["week"].astype(str)
wk_dmg = dmg.groupby("week").agg(attacks=("attacks_n", "sum"), damage=("damage_n", "sum"),
                                 mixed=("mixed_n", "sum")).reset_index()
wk_dmg["share"] = 100 * wk_dmg["damage"] / wk_dmg["attacks"].replace(0, np.nan)
print("недель:", len(wk_dmg), "| атак:", int(wk_dmg["attacks"].sum()),
      "| поражений:", int(wk_dmg["damage"].sum()), "| смешано:", int(wk_dmg["mixed"].sum()))

reg = (dmg.groupby("territory")
       .agg(attacks=("attacks_n", "sum"), damage=("damage_n", "sum")))
reg["share"] = 100 * reg["damage"] / reg["attacks"].replace(0, np.nan)
print("доля поражений по территориям (топ-5):")
print(reg.sort_values("share", ascending=False).head(5).round(1).to_string())

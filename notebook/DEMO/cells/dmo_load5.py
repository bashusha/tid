# dmo.load5 v1 (источник: s3.load3 v1, verbatim)
# Фрагменты (кампании): свой предиктант — число фрагментов, не события.
frag = pd.read_csv(PROJECT / "work" / "index2" / "fragments.csv", sep=";",
                   encoding="utf-8-sig")
frag["start"] = pd.to_datetime(frag["start"])
frag["year"] = frag["start"].dt.year
frag_year = frag.groupby("year").size().rename("n_fragments").reset_index()
# λ по территориям: n_i / 1427 дней (единое окно, как в принятом fit T31c)
lam = frag.groupby("territory").size() / 1427.0
frag_top = (lam.sort_values(ascending=False).head(15).reset_index()
            .rename(columns={0: "lambda_per_day"}))
# бэктест фрагментной модели (Пуассон λ из обучающего окна, без тренда)
bt_h = pd.read_csv(MODELS / "hawkes" / "backtest.csv", sep=";",
                   encoding="utf-8")
bt_frag = bt_h[bt_h["model"] == "fragments"][["year", "predicted", "actual",
                                              "pit"]].reset_index(drop=True)
# качество декомпозиции: длинные (незакрытые) фрагменты
dur = frag["duration_days"].astype(int)
long_stats = {"n_fragments": int(len(frag)),
              "n_dur_gt30": int((dur > 30).sum()),
              "events_in_dur_gt30": int(frag.loc[dur > 30, "events"].sum()),
              "n_dur_gt90": int((dur > 90).sum()),
              "events_in_dur_gt90": int(frag.loc[dur > 90, "events"].sum()),
              "max_duration": int(dur.max())}
print("фрагментов всего:", len(frag), "; событий в них:", int(frag["events"].sum()))
print(frag_year)
print(bt_frag)
print("длинные фрагменты (>30 дн):", long_stats)
frag_year.head()

# интенсивность кампаний за последние 52 недели (для прогноза 2026/2027)
last52 = frag[frag["start"] >= frag["start"].max() - pd.Timedelta(weeks=52)]
frag_lam52 = len(last52) / 52.0
print("кампаний за последние 52 нед: %d -> lambda %.2f/нед" % (len(last52), frag_lam52))

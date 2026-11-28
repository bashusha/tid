# dmo.prep1 v1 (источник: s1.prep1 v1, verbatim)
daily = (base_day.groupby("date", as_index=False)["events"].sum()
         .sort_values("date").reset_index(drop=True))
monthly = (base_day.assign(month=base_day["date"].str[:7])
           .groupby("month", as_index=False)["events"].sum()
           .sort_values("month").reset_index(drop=True))
terr_total = (base_day.groupby("territory", as_index=False)["events"].sum()
              .sort_values("events", ascending=False).reset_index(drop=True))
type_total = (base_week.groupby("type", as_index=False)["events"].sum()
              .sort_values("events", ascending=False).reset_index(drop=True))
month_layer = (layer_day.assign(month=layer_day["date"].str[:7])
               .groupby(["month", "layer"], as_index=False)["events"].sum()
               .sort_values(["month", "layer"]).reset_index(drop=True))

d0 = date.fromisoformat(daily["date"].min())
d1 = date.fromisoformat(daily["date"].max())
before = int(daily.loc[daily["date"] < REGIME_DAY.isoformat(), "events"].sum())
after = int(daily.loc[daily["date"] >= REGIME_DAY.isoformat(), "events"].sum())
days_before = (REGIME_DAY - d0).days
days_after = (d1 - REGIME_DAY).days + 1
y26 = date(2026, 1, 1)
before26 = int(daily.loc[(daily["date"] >= y26.isoformat())
                         & (daily["date"] < REGIME_DAY.isoformat()),
                         "events"].sum())
after26 = int(daily.loc[(daily["date"] >= REGIME_DAY.isoformat())
                        & (daily["date"] < "2027-01-01"), "events"].sum())
days_before26 = (REGIME_DAY - y26).days
days_after26 = days_after
m12 = date(2025, 6, 1)
before12 = int(daily.loc[(daily["date"] >= m12.isoformat())
                         & (daily["date"] < REGIME_DAY.isoformat()),
                         "events"].sum())
days_before12 = (REGIME_DAY - m12).days

print("месяцев в ряду:", len(monthly), "домен (период наблюдений):",
      monthly["month"].min(), "...", monthly["month"].max())
print("[весь период] до режима:", before, "событий /", days_before,
      "дней ->", round(before / days_before, 2), "событий/день")
print("[весь период] с режима:", after, "событий /", days_after,
      "дней ->", round(after / days_after, 2), "событий/день")
print("[2026] до режима (01-01..05-29):", before26, "/", days_before26,
      "дней ->", round(before26 / days_before26, 2), "событий/день")
print("[2026] с режима (05-30..11-27):", after26, "/", days_after26,
      "дней ->", round(after26 / days_after26, 2), "событий/день")
print("[2026] отношение средних:",
      round((after26 / days_after26) / (before26 / days_before26), 2))
print("[12 мес до] 2025-06-01..2026-05-29:", before12, "/", days_before12,
      "дней ->", round(before12 / days_before12, 2), "событий/день")
print("[12 мес] отношение к режиму:",
      round((after / days_after) / (before12 / days_before12), 2))
print("типы:", {r["type"]: int(r["events"])
                for r in type_total.to_dict("records")})
print("топ территорий:", [(r["territory"], int(r["events"]))
                           for r in terr_total.head(8).to_dict("records")])
for m in sorted(month_layer["month"].unique())[-6:]:
    row = month_layer[month_layer["month"] == m]
    print("  месяц", m, {L: int(row.loc[row["layer"] == L, "events"].sum())
                         for L in LAYERS})

# --- R5: три окна по daily (средние события/день, календарные дни) ----------
w1 = int(daily.loc[daily["date"] < "2024-08-01", "events"].sum())
w2 = int(daily.loc[(daily["date"] >= "2024-08-01")
                   & (daily["date"] < "2026-05-30"), "events"].sum())
w3 = int(daily.loc[daily["date"] >= "2026-05-30", "events"].sum())
days1 = (date(2024, 8, 1) - d0).days
days2 = (date(2026, 5, 30) - date(2024, 8, 1)).days
days3 = (d1 - REGIME_DAY).days + 1
print("[режим 2024-08] до 2024-08 (%s..%s): %d / %d дней -> %.3f событий/день"
      % (d0.isoformat(), "2024-07-31", w1, days1, w1 / days1))
print("[режим 2024-08] 2024-08..2026-05-29: %d / %d дней -> %.3f событий/день"
      % (w2, days2, w2 / days2))
print("[режим 2026-05-30] с 2026-05-30 (%s..%s): %d / %d дней -> %.3f"
      " событий/день" % ("2026-05-30", d1.isoformat(), w3, days3, w3 / days3))
print("[режимы] шаг 2024-08: x%.2f; шаг 2026-05-30: x%.2f"
      % ((w2 / days2) / (w1 / days1), (w3 / days3) / (w2 / days2)))

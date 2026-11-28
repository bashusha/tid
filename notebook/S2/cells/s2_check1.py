# s2.check1 v1
problems = []
n_checks = [0]


def check(cond, msg):
    n_checks[0] += 1
    if not cond:
        problems.append(msg)


check(len(base2) == PIN["base2_events"], "base2 %d != %d"
      % (len(base2), PIN["base2_events"]))
check(len(raw_terr) == PIN["base2_terr"], "территорий base2 %d != %d"
      % (len(raw_terr), PIN["base2_terr"]))
check(raw_terr.get("Москва") == PIN["moscow"], "Москва != 1 215")
check(raw_terr.get("Московская область") == PIN["mo"], "МО != 6")
check(raw_terr.get("Республика Крым") == PIN["crimea"], "Крым != 529")
check(raw_terr.get("Севастополь") == PIN["sevastopol"], "Севастополь != 334")

check(sum(r[2] for r in base2_day) == PIN["base2_events"],
      "base2_day сумма != 17 432")
check(len({r[1] for r in base2_day}) == PIN["base2_terr"],
      "base2_day территорий != 36")
kr = sum(r[2] for r in base2_day if r[1] == CRIMEA_AGG)
check(kr == PIN["crimea_agg"], "Крым+Сев %d != 863" % kr)
check(all(r[1] not in ("не определено", "РФ (федеральный)")
          and "страховой" not in r[1] for r in base2_day),
      "посторонняя территория в base2_day")
check(sum(r[3] for r in base2_week) == PIN["base2_events"],
      "base2_week сумма != 17 432")
check(all(len(r[1]) == 8 and r[1][4] == "W" and r[1][5:] != "00"
          for r in base2_week), "ISO-недели/W00 в base2_week")
check(sum(n for _, n in index_types) == sum(
      1 for e in base2 if e["ty"] in INDEX_TYPES),
    "индекс != пересчёт по типам")
check(all(ty in dict(index_types) for ty in INDEX_TYPES),
      "в index_types нет бпла/ракетная")

check(len(sync_weekly) >= 150, "sync_weekly недель %d < 150" % len(sync_weekly))
check(sum(n for _, n in sync_weekly) == sum(n for _, n in index_types),
      "sync_weekly сумма != индекс")
check(all(len(w) == 8 and w[4] == "W" and w[5:] != "00"
          for w, _ in sync_weekly), "ISO-недели в sync_weekly")

months = Counter("%04d-%02d" % (e["t"].year, e["t"].month) for e in base2)
for m, want in PIN["months_2026"].items():
    check(months.get(m) == want, "месяц %s %d != %d"
          % (m, months.get(m), want))

check(len(fragments) >= 100, "фрагментов %d < 100" % len(fragments))
check(all(len(r) >= 4 for r in fragments), "фрагмент: колонок < 4")
check(sum(r[4] for r in fragments) == PIN["base2_events"],
      "сумма событий фрагментов != 17 432")

if __name__ == "__main__":
    if problems:
        print("проверки s2.check1 НЕ ПРОЙДЕНЫ:")
        for m in problems:
            print(" -", m)
        raise SystemExit(1)
    print("проверки s2.check1: все пройдены (%d)" % n_checks[0])
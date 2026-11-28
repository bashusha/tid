# s2.load1 v1
import tdlib.events2 as e2

msgs2 = e2.load_messages2(str(DATA_TG))
events2 = e2.cluster2(msgs2)
base2 = e2.base_events2(events2)

raw_terr = Counter(e["terr"] for e in base2)
print("msgs2 (danger + итог):", len(msgs2))
print("events2 (кластеры):", len(events2), "территорий",
      len({e["terr"] for e in events2}))
print("base2 (¬spec, ¬прочее, official, без фед./страх.):", len(base2),
      "территорий", len(raw_terr))
print("Москва:", raw_terr.get("Москва"), "| МО:", raw_terr.get("Московская область"))
print("Крым:", raw_terr.get("Республика Крым"), "+ Севастополь:",
      raw_terr.get("Севастополь"), "=", raw_terr.get("Республика Крым", 0)
      + raw_terr.get("Севастополь", 0))
print("типы:", dict(Counter(e["ty"] for e in base2).most_common()))
print("период наблюдений:", min(e["t"] for e in base2).date(), "...",
      max(e["t"] for e in base2).date())
print("федеральный/страховой в базе:", [t for t in raw_terr
      if "федеральный" in t or "страховой" in t] or "нет")
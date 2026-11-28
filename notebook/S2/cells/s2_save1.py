# s2.save1 v1
import hashlib

IDX.mkdir(parents=True, exist_ok=True)
write_csv(IDX / "base2_day.csv", ["date", "territory", "events"], base2_day)
write_csv(IDX / "base2_week.csv", ["territory", "week", "type", "events"],
          base2_week)
write_csv(IDX / "index_types.csv", ["type", "events"], index_types)
write_csv(IDX / "sync_weekly.csv", ["week", "events"], sync_weekly)
write_csv(IDX / "fragments.csv",
          ["territory", "start", "end", "duration_days", "events", "n_types",
           "type_mix", "n_active_days", "gap_after_days"], fragments)

print("записано в", IDX)
for name in ("base2_day.csv", "base2_week.csv", "index_types.csv",
             "sync_weekly.csv", "fragments.csv"):
    p = IDX / name
    h = hashlib.sha256(p.read_bytes()).hexdigest()[:16]
    print("  %-16s %7d байт  sha256 %s" % (name, p.stat().st_size, h))
print("поля base2_day: date;territory;events | base2_week: territory;week;type;events")
print("поля index_types: type;events | sync_weekly: week;events")
print("поля fragments: territory;start;end;duration_days;events;n_types;type_mix;"
      "n_active_days;gap_after_days")
# dmo.load8 v1
acl = pd.read_csv(PROJECT / "work" / "sources" / "acled_relevant_weekly.csv",
                  sep=";", encoding="utf-8-sig")
acl["date"] = pd.to_datetime(acl["week"])
en = pd.read_csv(PROJECT / "work" / "sources" / "energy_monthly.csv",
                 sep=";", encoding="utf-8-sig")
en["date"] = pd.to_datetime(en["month"] + "-01")
idxw = pd.read_csv(PROJECT / "work" / "index2" / "sync_weekly.csv",
                   sep=";", encoding="utf-8-sig")
from datetime import date as _d
idxw["date"] = pd.to_datetime([_d.fromisocalendar(int(w[:4]), int(w[5:]), 1)
                               for w in idxw["week"]])
print("ACLED: %d нед, %d событий; energy: %d мес, %d; индекс: %d нед"
      % (len(acl), acl["events"].sum(), len(en), en["events"].sum(), len(idxw)))

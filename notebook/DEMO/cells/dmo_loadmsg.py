# dmo.loadmsg v1
mw = pd.read_csv(PROJECT / "work" / "compare" / "msg_weekly.csv", sep=";", encoding="utf-8-sig")
ew = pd.read_csv(PROJECT / "work" / "compare" / "events_weekly.csv", sep=";", encoding="utf-8-sig")
from datetime import date as _d
mw["date"] = pd.to_datetime([_d.fromisocalendar(int(w[:4]), int(w[5:]), 1) for w in mw["week"]])
ew["date"] = pd.to_datetime([_d.fromisocalendar(int(w[:4]), int(w[5:]), 1) for w in ew["week"]])
print("сообщения:", len(mw), "нед,", int(mw["messages"].sum()), "| события:", len(ew), "нед,", int(ew["events"].sum()))

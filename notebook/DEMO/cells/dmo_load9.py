# dmo.load9 v1
uk = pd.read_csv(PROJECT / "work" / "sources" / "ukr_objects_weekly.csv",
                 sep=";", encoding="utf-8-sig")
uk["date"] = pd.to_datetime([pd.Timestamp.fromisocalendar(int(w[:4]), int(w[5:]), 1)
                             for w in uk["week"]]) if hasattr(pd.Timestamp, "fromisocalendar") \
    else pd.to_datetime(uk["week"].map(lambda w: "%s-W%s-1" % (w[:4], w[5:])))
ukl = pd.read_csv(PROJECT / "work" / "sources" / "ukr_objects_list.csv",
                  sep=";", encoding="utf-8-sig")
print("объектные сообщения: %d нед, %d сообщений, координаты %d"
      % (len(uk), uk["messages"].sum(), ukl["lat"].notna().sum()))

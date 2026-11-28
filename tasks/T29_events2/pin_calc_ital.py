import csv
import io
import re
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(STEND))

import tdlib.channels as tc
import tdlib.detector as det
import tdlib.events as te
import tdlib.territories as tmod

PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA = PROJECT / "data" / "tg"
OUT = Path(__file__).resolve().parent

PAT_FACT = re.compile(r"СБИЛ|СБИЛА|СБИЛИ|УНИЧТОЖ|НЕЙТРАЛИЗ|ОБЛОМК|ВЗРЫВ|СНАРЯД", re.I)
PAT_TARGET = re.compile(r"БПЛА|БЕСПИЛОТНИК|ПВО|РАКЕТ|КИНЖАЛ|ИСКАНДЕР|КАЛИБР|ОБСТРЕЛ|УДАР", re.I)

reg = tc.load()
msgs_danger = te.load_messages(str(DATA))

ital = []
seen = set()
for ch in reg:
    path = DATA / ch / "messages.csv"
    if not path.exists():
        continue
    with io.open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            text = (r.get("text") or "").strip()
            dt = (r.get("datetime") or "").strip()
            if not text or not dt:
                continue
            if det.kind(text) == "danger":
                continue
            terr, _ = tmod.territory(ch, text)
            if terr == "не определено":
                continue
            if not (PAT_FACT.search(text) and PAT_TARGET.search(text)):
                continue
            t = det.when(dt, text)
            ty = det.ttype(text)
            key = (terr, ty, t.strftime("%Y-%m-%d %H:%M"), text[:60])
            if key in seen:
                continue
            seen.add(key)
            ital.append({"ch": ch, "id": r["msg_id"], "t": t, "k": "итог",
                         "ty": ty, "terr": terr, "text": text,
                         "cls": te.channel_class(reg[ch]["status"]),
                         "spec": det.speculative(text)})

msgs2 = msgs_danger + ital
msgs2.sort(key=lambda x: x["t"])


def cluster2(msgs, cluster_min=None):
    from datetime import timedelta
    if cluster_min is None:
        cluster_min = det.CLUSTER_MIN
    dangers = [m for m in msgs if m["k"] in ("danger", "итог")]
    dangers.sort(key=lambda x: x["t"])
    events, cur = [], []
    for m in dangers:
        if cur and (m["t"] - cur[-1]["t"]) <= timedelta(minutes=cluster_min) \
                and m["terr"] == cur[-1]["terr"] and m["ty"] == cur[-1]["ty"]:
            cur.append(m)
        else:
            if cur:
                events.append(cur)
            cur = [m]
    if cur:
        events.append(cur)
    out = []
    for grp in events:
        out.append({"t": grp[0]["t"], "ty": grp[0]["ty"], "terr": grp[0]["terr"],
                    "ch": ",".join(sorted({g["ch"] for g in grp})),
                    "n": len(grp), "text": grp[0]["text"],
                    "cls": grp[0]["cls"], "spec": any(g["spec"] for g in grp)})
    return out


events2 = cluster2(msgs2)
official = {"official_gov", "official_mchs"}
base2 = [e for e in events2
         if (not e["spec"]) and e["ty"] != "прочее"
         and any(reg[c]["status"] in official for c in e["ch"].split(","))
         and e["terr"] != "РФ (федеральный)"
         and "страховой" not in e["terr"]]

lines = []
lines.append("итог-сообщений: %d" % len(ital))
lines.append("msgs2 (danger+итог): %d" % len(msgs2))
lines.append("events2: %d, территорий %d" % (len(events2), len({e["terr"] for e in events2})))
lines.append("base2: %d, территорий %d" % (len(base2), len({e["terr"] for e in base2})))
lines.append("base2 Москва: %d, МО: %d" % (
    sum(1 for e in base2 if e["terr"] == "Москва"),
    sum(1 for e in base2 if e["terr"] == "Московская область")))
lines.append("итог по каналам top: %s" % Counter(m["ch"] for m in ital).most_common(10))
lines.append("base2 top: %s" % Counter(e["terr"] for e in base2).most_common(15))
lines.append("base2 месяцы top: %s" % Counter(
    (e["t"].year, e["t"].month) for e in base2).most_common(8))
with io.open(OUT / "pin_ital_out.txt", "w", encoding="utf-8-sig") as f:
    f.write("\n".join(lines) + "\n")
print("written", OUT / "pin_ital_out.txt")
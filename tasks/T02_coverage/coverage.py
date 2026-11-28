import csv
import io
import os
import sys
from collections import Counter

TASKDIR = os.path.dirname(os.path.abspath(__file__))
PROJECT = os.path.dirname(os.path.dirname(TASKDIR))
TOOLS = os.path.join(PROJECT, "tools")
COVDIR = os.path.join(PROJECT, "work", "coverage")
SERIES = os.path.join(PROJECT, "work", "series")
sys.path.insert(0, TOOLS)
import tg_series as ts
import tg_territory as tt

CHANNELS26 = ["RDFradar", "Radar_Moscow_99", "YakutiaOpershtab", "coronavirus_stavropol",
              "fedorishchev_official", "gubernator_46", "insurancenew", "mchs_mo",
              "mchs_official", "mchs_sevastopol", "mchs_sochi", "mchsdagestan", "mchskbr",
              "mchstomsk", "mos_sobyanin", "operativ_crimea", "operativno31", "opershtab23",
              "opershtab_murmansk", "radar_moscoww", "radar_russia_monitor", "radarrrussi",
              "radarrussiia", "ryazanoblast_official", "shtabkrsk", "tatar_opershtab"]
MISSED_WORDS = ["УДАР", "БПЛА", "БЕСПИЛОТ", "РАКЕТ", "ОБСТРЕЛ", "МИНЕР", "ЭВАКУАЦИ",
                "ПЕРЕКРЫТ", "ТРЕВОГ", "АТАК", "ВЗРЫВ", "ЗАХВАТ"]
README_COUNTS = {"RDFradar": 16998, "Radar_Moscow_99": 4978, "YakutiaOpershtab": 4793,
                 "coronavirus_stavropol": 2034, "fedorishchev_official": 763,
                 "gubernator_46": 12097, "insurancenew": 2869, "mchs_mo": 5538,
                 "mchs_official": 16063, "mchs_sevastopol": 3621, "mchs_sochi": 1471,
                 "mchsdagestan": 6332, "mchskbr": 4310, "mchstomsk": 4456,
                 "mos_sobyanin": 6257, "operativ_crimea": 10510, "operativno31": 13119,
                 "opershtab23": 7388, "opershtab_murmansk": 6749, "radar_moscoww": 10127,
                 "radar_russia_monitor": 3636, "radarrrussi": 7877, "radarrussiia": 16680,
                 "ryazanoblast_official": 371, "shtabkrsk": 1183, "tatar_opershtab": 4933}
FAILS = []


def channelCls(ch):
    if ch in ts.OFFICIAL:
        return "official"
    if "radar" in ch.lower():
        return "radar"
    return "other"


def readRows(path):
    with io.open(path, encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh, delimiter=";"))


def writeCsv(path, header, rows):
    with io.open(path, "w", encoding="utf-8-sig", newline="") as fh:
        wtr = csv.writer(fh, delimiter=";")
        wtr.writerow(header)
        wtr.writerows(rows)


def loadMessages():
    msgs, seen = [], set()
    raw = 0
    for ch in sorted(CHANNELS26):
        for r in readRows(os.path.join(PROJECT, "data", "tg", ch, "messages.csv")):
            text = (r.get("text") or "").strip()
            dt = (r.get("datetime") or "").strip()
            if not text or not dt:
                continue
            k = ts.kind(text)
            if not k:
                continue
            raw += 1
            t = ts.when(dt, text)
            terr, how = tt.territory(ch, text)
            key = (terr, ts.ttype(text), t.strftime("%Y-%m-%d %H:%M"), text[:60])
            if key in seen:
                continue
            seen.add(key)
            msgs.append({"ch": ch, "id": r["msg_id"], "t": t, "k": k, "ty": ts.ttype(text),
                         "terr": terr, "text": text, "cls": channelCls(ch),
                         "spec": any(x in text.upper() for x in ts.SPEC)})
    msgs.sort(key=lambda m: m["t"])
    return msgs, raw


def check(name, got, want):
    ok = got == want
    if not ok:
        FAILS.append(name)
    print("[%s] %s: %s (ожидалось %s)" % ("OK" if ok else "FAIL", name, got, want))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    os.makedirs(COVDIR, exist_ok=True)
    msgs, rawS1 = loadMessages()
    events = ts.cluster(msgs)
    s3 = [e for e in events if e["cls"] == "official"]
    s4 = [e for e in s3 if not e["spec"]]
    s5 = [e for e in s4 if e["ty"] != "прочее"]
    s4other = [e for e in s4 if e["ty"] == "прочее"]
    specOfficial = [e for e in s3 if e["spec"]]
    s2c = Counter(e["terr"] for e in events)
    s3c = Counter(e["terr"] for e in s3)
    s4c = Counter(e["terr"] for e in s4)
    s5c = Counter(e["terr"] for e in s5)
    allTerr = sorted(set(s2c) | set(s3c) | set(s4c) | set(s5c))
    evFirst = Counter(e["ch"].split(",")[0] for e in events)
    baseFirst = Counter(e["ch"].split(",")[0] for e in s5)
    msgCount = {ch: len(readRows(os.path.join(PROJECT, "data", "tg", ch, "messages.csv")))
                for ch in CHANNELS26}

    yieldRows = [[ch, channelCls(ch), msgCount[ch], evFirst.get(ch, 0), baseFirst.get(ch, 0)]
                 for ch in CHANNELS26]
    writeCsv(os.path.join(COVDIR, "channel_yield.csv"),
             ["channel", "cls", "messages", "events_first", "base_first"], yieldRows)

    chainRows = [[t, s2c.get(t, 0), s3c.get(t, 0), s4c.get(t, 0), s5c.get(t, 0)] for t in allTerr]
    chainRows.sort(key=lambda r: -r[1])
    writeCsv(os.path.join(COVDIR, "territory_chain.csv"),
             ["territory", "s2_all", "s3_official", "s4_nonspec", "s5_base"], chainRows)

    evRows = readRows(os.path.join(SERIES, "events.csv"))
    buckets = {"РФ (федеральный)": Counter(), "не определено": Counter(),
               "РФ (страховой контур)": Counter()}
    for r in evRows:
        if r["territory"] in buckets:
            buckets[r["territory"]][channelCls(r["channels"].split(",")[0])] += 1
    bucketRows = [[b, c.get("radar", 0), c.get("official", 0), c.get("other", 0), sum(c.values())]
                  for b, c in buckets.items()]
    writeCsv(os.path.join(COVDIR, "federal_bucket.csv"),
             ["bucket", "radar", "official", "other", "total"], bucketRows)

    missed = []
    for r in readRows(os.path.join(PROJECT, "data", "tg", "mchs_official", "messages.csv")):
        text = (r.get("text") or "").strip()
        word = next((x for x in MISSED_WORDS if x in text.upper()), "") if text and not ts.kind(text) else ""
        if word:
            missed.append([r["msg_id"], r["datetime"], text, word])
    missed.sort(key=lambda r: (r[1], r[0]))
    writeCsv(os.path.join(COVDIR, "mchs_missed.csv"),
             ["msg_id", "datetime", "text", "matched_word"], missed[:30])

    yakRows = [[e["terr"], e["ty"], e["spec"], e["ch"], e["t"].strftime("%Y-%m-%d %H:%M"),
                e["text"][:150]] for e in events if e["ch"].split(",")[0] == "YakutiaOpershtab"]
    writeCsv(os.path.join(COVDIR, "yakutia_events.csv"),
             ["territory", "type", "spec", "channels", "event_time", "text"], yakRows)

    lost = [t for t in allTerr if t not in s5c]
    lostRows = []
    for t in sorted(lost, key=lambda x: -s2c[x]):
        first = min((e for e in events if e["terr"] == t), key=lambda e: e["t"])
        lostRows.append([t, s2c[t], s3c.get(t, 0), s4c.get(t, 0), 0, first["text"][:150]])
    writeCsv(os.path.join(COVDIR, "lost_territories.csv"),
             ["territory", "s2_all", "s3_official", "s4_nonspec", "s5_base", "sample_text"],
             lostRows)

    print("== цепочка ==")
    print("S1 %d (raw %d, дедуп -%d; danger %d, lift %d)" % (
        len(msgs), rawS1, rawS1 - len(msgs),
        len([m for m in msgs if m["k"] == "danger"]), len([m for m in msgs if m["k"] == "lift"])))
    print("S2 %d / %d; S3 %d / %d; S4 %d / %d; S5 %d / %d" % (
        len(events), len(s2c), len(s3), len(s3c), len(s4), len(s4c), len(s5), len(s5c)))
    print("прочее в S4: %d / %d территорий; спекулятивных официальных: %d" % (len(s4other), len({e["terr"] for e in s4other}), len(specOfficial)))

    print("== контрольные числа ==")
    for name, got, want in [
            ("S1", len(msgs), 66693), ("S2 события", len(events), 35709),
            ("S2 территории", len(s2c), 62), ("S3", len(s3), 8326),
            ("S3 территории", len(s3c), 37), ("S4", len(s4), 7652),
            ("S4 территории", len(s4c), 33), ("S5", len(s5), 6763),
            ("S5 территории", len(s5c), 19), ("прочее S4", len(s4other), 889),
            ("прочее S4 территории", len({e["terr"] for e in s4other}), 30),
            ("spec official", len(specOfficial), 674),
            ("events_first mchs_official", evFirst.get("mchs_official", 0), 101),
            ("base_first mchs_official", baseFirst.get("mchs_official", 0), 12),
            ("messages mchs_official", msgCount["mchs_official"], 16063),
            ("events_first mchs_sevastopol", evFirst.get("mchs_sevastopol", 0), 210),
            ("base_first mchs_sevastopol", baseFirst.get("mchs_sevastopol", 0), 2),
            ("events_first YakutiaOpershtab", evFirst.get("YakutiaOpershtab", 0), 9),
            ("base_first YakutiaOpershtab", baseFirst.get("YakutiaOpershtab", 0), 0),
            ("events_first coronavirus_stavropol", evFirst.get("coronavirus_stavropol", 0), 270),
            ("base_first coronavirus_stavropol", baseFirst.get("coronavirus_stavropol", 0), 177),
            ("base_first operativno31", baseFirst.get("operativno31", 0), 2940),
            ("base_first gubernator_46", baseFirst.get("gubernator_46", 0), 2996),
            ("lost territories", len(lost), 43), ("yakutia events", len(yakRows), 9)]:
        check(name, got, want)

    print("== инварианты ==")
    rec = [(e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"], e["n"], e["text"][:150]) for e in events]
    got = [(r["territory"], r["type"], r["event_time"], r["channels"], int(r["n_messages"]), r["text"]) for r in evRows]
    check("пересчёт == events.csv", rec == got, True)
    baseRows = readRows(os.path.join(SERIES, "base_index.csv"))
    bi = Counter()
    for r in baseRows:
        bi[r["territory"]] += int(r["events"])
    check("S5 == base_index.csv по территориям", dict(s5c) == dict(bi), True)
    check("сумма S5", sum(s5c.values()), 6763)
    check("mchs_missed все kind пуст", all(ts.kind(r[2]) == "" for r in missed[:30]), True)

    print("== README каналов ==")
    for ch in CHANNELS26:
        if msgCount[ch] != README_COUNTS[ch]:
            print("  расхождение %s: README %d, факт %d (+%d)" % (
                ch, README_COUNTS[ch], msgCount[ch], msgCount[ch] - README_COUNTS[ch]))
    check("README совпадает для 23 каналов",
          sum(1 for ch in CHANNELS26 if msgCount[ch] == README_COUNTS[ch]), 23)

    print("== yield каналов (сообщения -> события -> база) ==")
    for ch in ["mchs_official", "mchs_sevastopol", "coronavirus_stavropol", "YakutiaOpershtab",
               "operativno31", "gubernator_46", "mos_sobyanin", "insurancenew"]:
        print("  %-22s %d -> %d -> %d" % (ch, msgCount[ch], evFirst.get(ch, 0), baseFirst.get(ch, 0)))

    print("== buckets ==")
    for r in bucketRows:
        print("  %s: radar=%d official=%d other=%d total=%d" % tuple(r))

    print("== потерянные территории с S3>=5 ==")
    for t in sorted(lost, key=lambda x: -s2c[x]):
        if s3c.get(t, 0) >= 5:
            print("  %s: s2=%d s3=%d s4=%d s5=0" % (t, s2c[t], s3c.get(t, 0), s4c.get(t, 0)))

    print("== mchs_missed ==  всего %d, недатированных %d" % (len(missed), len([m for m in missed if not m[1].strip()])))
    print("  по словам:", Counter(m[3] for m in missed).most_common())

    print("== прочее 889: состав ==")
    print("  по первому каналу:", Counter(e["ch"].split(",")[0] for e in s4other).most_common(8))
    print("  по территориям (топ-8):", Counter(e["terr"] for e in s4other).most_common(8))

    print("== сложные случаи (кандидаты) ==")
    specConcrete = [e for e in specOfficial if e["ty"] != "прочее"]
    print("  spec official с конкретным типом: %d" % len(specConcrete))
    for e in specConcrete[:3]:
        print("    *", e["t"], e["terr"], e["ty"], e["ch"], "|", e["text"][:100].replace("\n", " "))
    oddBase = [e for e in s5 if e["ty"] in ("эвакуация", "минирование", "перекрытие")]
    print("  базовые события с типами эвакуация/минирование/перекрытие: %d" % len(oddBase))
    for e in oddBase[:5]:
        print("    *", e["t"], e["terr"], e["ty"], e["ch"], "|", e["text"][:100].replace("\n", " "))
    quirkTerr = [e for e in s5 if e["ch"].split(",")[0] == "coronavirus_stavropol"
                 and e["terr"] != "Ставропольский край"]
    print("  базовые coronavirus_stavropol с territory != Ставрополь:", len(quirkTerr))
    for e in quirkTerr:
        print("    *", e["t"], e["terr"], "|", e["text"][:100].replace("\n", " "))

    print("== ИТОГ ==")
    if FAILS:
        print("СБОИ: %s" % ", ".join(FAILS))
        sys.exit(1)
    print("все контрольные числа и инварианты совпали")


if __name__ == "__main__":
    main()

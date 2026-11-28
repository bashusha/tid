import csv
import io
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[4]))
import tdlib
STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA_TG = PROJECT / "data" / "tg"
COV = PROJECT / "work" / "coverage_v2"
SERIES = PROJECT / "work" / "series"
COV1 = PROJECT / "work" / "coverage"
RECON = PROJECT / "tasks" / "T21_merge_registry" / "registry_reconciliation.csv"
FOUNDTSV = PROJECT / "tasks" / "T19_governor_channels_v2" / "b_search" / "found.tsv"
REGFOUND = PROJECT / "tasks" / "T19_governor_channels_v2" / "b_search" / "registry_found.csv"
LEADS = PROJECT / "work" / "lead_sources.md"
ORIG26 = ["RDFradar", "Radar_Moscow_99", "YakutiaOpershtab", "coronavirus_stavropol", "fedorishchev_official", "gubernator_46", "insurancenew", "mchs_mo", "mchs_official", "mchs_sevastopol", "mchs_sochi", "mchsdagestan", "mchskbr", "mchstomsk", "mos_sobyanin", "operativ_crimea", "operativno31", "opershtab23", "opershtab_murmansk", "radar_moscoww", "radar_russia_monitor", "radarrrussi", "radarrussiia", "ryazanoblast_official", "shtabkrsk", "tatar_opershtab"]
DARK17 = ["Ивановская область", "Ярославская область", "Астраханская область", "Пензенская область", "Ульяновская область", "Смоленская область", "Оренбургская область", "Новгородская область", "Костромская область", "Владимирская область", "Псковская область", "Свердловская область", "Курганская область", "ХМАО", "Архангельская область", "ЯНАО", "Калининградская область"]
METHOD = ("добор-воркер тем же методом (T19b): verify-guessing по шаблонам (<фамилия главы региона>; "
          "mchs<код ГИБДД>/mcs<код>; mchs_<код>; gu_mchs_<код>; <код>_mchs; <регион>_mchs) + web-поиск "
          "jina.ai/DDG («<регион> губернатор телеграм канал», «ГУ МЧС <регион> телеграм канал официальный») "
          "+ verify_tg.py (title непустой, subs>100); лимит 15 pulls/сессию")
LAYER = {"official_gov": "official_base", "official_mchs": "official_base", "radar_private": "radar", "independent_media": "independent", "insurance": "insurance"}
LAYERS = ["official_base", "radar", "independent", "insurance", "all"]
def isowk(t):
    i = t.isocalendar(); return "%d-W%02d" % (i[0], i[1])
def wcsv(path, cols, rows):
    with io.open(str(path), "w", encoding="utf-8-sig", newline="") as f:
        csv.writer(f, delimiter=";").writerows([cols] + rows)
def read_csv(path, delimiter=";"):
    with io.open(str(path), encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, delimiter=delimiter))
reg = tdlib.channels.load()
def layer_of(ch):
    return LAYER[reg[ch]["status"]]
msgs = tdlib.events.load_messages(str(DATA_TG))
for m in msgs:
    m["layer"] = layer_of(m["ch"])
events = tdlib.events.cluster(msgs)
base = tdlib.events.base_events(events)
dmap = {}
for m in msgs:
    if m["k"] == "danger":
        dmap[(m["t"], m["terr"], m["ty"], m["text"])] = m
def first_ch(e):
    return dmap[(e["t"], e["terr"], e["ty"], e["text"])]["ch"]
def elayer(e):
    return layer_of(first_ch(e))
official = [e for e in events if elayer(e) == "official_base"]
nonspec = [e for e in official if not e["spec"]]
s5v2 = [e for e in nonspec if e["ty"] != "прочее"]
radar_conc = [e for e in events if elayer(e) == "radar" and not e["spec"]]
ind_conc = [e for e in events if elayer(e) == "independent" and not e["spec"]]
ins_conc = [e for e in events if elayer(e) == "insurance" and not e["spec"]]
os.makedirs(str(COV), exist_ok=True)
chain_rows = []
for layer in LAYERS:
    if layer == "all":
        lmsgs, levents = msgs, events
    else:
        lmsgs = [m for m in msgs if m["layer"] == layer]
        levents = [e for e in events if elayer(e) == layer]
    off = [e for e in levents if elayer(e) == "official_base"] if layer in ("official_base", "all") else []
    s4 = [e for e in off if not e["spec"]]
    s5 = [e for e in s4 if e["ty"] != "прочее"]
    for st, ev, ms, te in [("S1", "", len(lmsgs), len({m["terr"] for m in lmsgs})),
                           ("S2", len(levents), sum(e["n"] for e in levents), len({e["terr"] for e in levents})),
                           ("S3", len(off), sum(e["n"] for e in off), len({e["terr"] for e in off})),
                           ("S4", len(s4), sum(e["n"] for e in s4), len({e["terr"] for e in s4})),
                           ("S5v2", len(s5), sum(e["n"] for e in s5), len({e["terr"] for e in s5}))]:
        chain_rows.append([st, layer, ms, ev, te])
chain_rows.append(["S4rad", "radar", sum(e["n"] for e in radar_conc), len(radar_conc), len({e["terr"] for e in radar_conc})])
chain_rows.append(["S4ind", "independent", sum(e["n"] for e in ind_conc), len(ind_conc), len({e["terr"] for e in ind_conc})])
wcsv(COV / "chain_layers.csv", ["stage", "layer", "messages", "events", "territories"], chain_rows)
gagg = defaultdict(int)
for layer, evs in (("official_base", base), ("radar", radar_conc), ("independent", ind_conc), ("insurance", ins_conc)):
    for e in evs:
        gagg[(e["terr"], isowk(e["t"]), layer)] += 1
grid_rows = [[t, w, layer, n] for (t, w, layer), n in sorted(gagg.items())]
wcsv(COV / "grid_week_layer.csv", ["territory", "week", "layer", "events"], grid_rows)
recon = {r["username"]: r for r in read_csv(RECON)}
frozen = set()
for u, r in recon.items():
    note = (r["note"] or "").lower()
    if "заморож" in note and "последний пост" in note:
        frozen.add(u)
for r in read_csv(STEND / "tdlib" / "channels.csv"):
    if "заморож" in (r["basis"] or "").lower():
        frozen.add(r["username"])
newch = {u for u, r in recon.items() if r["source_task"] != "T00"}
chan_by_terr = defaultdict(set)
for u, r in reg.items():
    chan_by_terr[r["default_territory"]].add(u)
bt = Counter(e["terr"] for e in base)
radc = Counter(e["terr"] for e in radar_conc)
indc = Counter(e["terr"] for e in ind_conc)
allterr = sorted({e["terr"] for e in events})
sum_rows = []
for t in allterr:
    if bt.get(t, 0) > 0:
        cov = "official_base"
    elif radc.get(t, 0) + indc.get(t, 0) > 0:
        cov = "auxiliary_only"
    else:
        cov = "темно"
    chs = chan_by_terr.get(t, set())
    sum_rows.append([t, bt.get(t, 0), radc.get(t, 0), indc.get(t, 0), cov,
                     "заморозка канала: %s; новый канал: %s" % ("да" if chs & frozen else "нет", "да" if chs & newch else "нет")])
sum_rows.sort(key=lambda r: (-r[1], -r[2], r[0]))
wcsv(COV / "territory_summary.csv", ["territory", "s5v2_events", "radar_events", "independent_events", "layer_coverage", "note"], sum_rows)
regfound = read_csv(REGFOUND)
notdl = [r for r in regfound if r["downloaded"] == "нет"]
found_rows = read_csv(FOUNDTSV, delimiter="\t")
lead_lines = [ln for ln in io.open(str(LEADS), encoding="utf-8").read().splitlines() if re.search(r"—\s*@", ln)]
dark_rows = []
for t in DARK17:
    short = t.replace(" область", "")
    cand, rej = [r["username"] for r in notdl if r["default_territory"] == t], []
    for r in found_rows:
        blob = (r["region"] or "") + " " + (r["note"] or "")
        if short in blob:
            if r["verify_status"] == "OK" and "мусор" not in (r["note"] or "").lower():
                cand.append(r["username"])
            else:
                rej.append(r["username"])
    for ln in lead_lines:
        if short in ln:
            cand += re.findall(r"@([A-Za-z0-9_]+)", ln)
    cell = "; ".join(sorted(set(cand))) if cand else "нет открытых кандидатов"
    if rej:
        cell += "; отвергнуты в found.tsv: " + ", ".join(sorted(set(rej)))
    dark_rows.append([t, METHOD, cell, "без официального источника"])
wcsv(COV / "dark17.csv", ["territory", "метод_доливки", "каналы_кандидаты", "status"], dark_rows)
print("== pins ==")
print("S1 %d (84191); S2 %d (44830); territories %d (63); base %d (>6763); base terr %d (>=28); Курск %d (>=2997); Белгород %d (>=2944)"
      % (len(msgs), len(events), len(allterr), len(base), len(bt), bt["Курская область"], bt["Белгородская область"]))
msgs26 = tdlib.events.load_messages(str(DATA_TG), usernames=ORIG26)
ev26 = tdlib.events.cluster(msgs26)
off26 = [e for e in ev26 if e["cls"] == "official"]
s426 = [e for e in off26 if not e["spec"]]
s526 = [e for e in s426 if e["ty"] != "прочее"]
print("v1 reproduction (26 channels): S1 %d (66693); S2 %d/%d (35709/62); S3 %d/%d (8326/37); S4 %d/%d (7652/33); S5 %d/%d (6763/19)"
      % (len(msgs26), len(ev26), len({e["terr"] for e in ev26}), len(off26), len({e["terr"] for e in off26}), len(s426), len({e["terr"] for e in s426}), len(s526), len({e["terr"] for e in s526})))
print("frozen channels %d: %s; new channels %d (source_task != T00)" % (len(frozen), sorted(frozen), len(newch)))
print("== chain by layer ==")
for layer in LAYERS:
    row = {r[0]: r for r in chain_rows if r[1] == layer}
    print("%-13s S1 %6s  S2 %6s/%s  S3 %6s/%s  S4 %6s/%s  S5v2 %6s/%s"
          % (layer, row["S1"][2], row["S2"][3], row["S2"][4], row["S3"][3], row["S3"][4], row["S4"][3], row["S4"][4], row["S5v2"][3], row["S5v2"][4]))
lmsg = {ly: [m for m in msgs if m["layer"] == ly] for ly in LAYERS[:4]}
print("S4rad %d/%d; S4ind %d/%d; spec official %d; прочее in S4 %d\nS1 messages by layer: %s"
      % (len(radar_conc), len({e["terr"] for e in radar_conc}), len(ind_conc), len({e["terr"] for e in ind_conc}), len(official) - len(nonspec), len(nonspec) - len(s5v2),
         "; ".join("%s %d msgs / %d terr" % (ly, len(v), len({m["terr"] for m in v})) for ly, v in lmsg.items())))
print("== invariants ==")
danger = [m for m in msgs if m["k"] == "danger"]
print("danger %d == sum(n) %d; base==s5v2 filter: %s; cls mismatches %d"
      % (len(danger), sum(e["n"] for e in events), len(base) == len(s5v2), sum(1 for e in events if e["cls"] != tdlib.events.channel_class(reg[first_ch(e)]["status"]))))
print("grid rows %d; layers %s; weeks %s..%s; W00: %s"
      % (len(grid_rows), sorted({r[2] for r in grid_rows}), min(r[1] for r in grid_rows), max(r[1] for r in grid_rows),
         any(r[1].endswith("W00") for r in grid_rows)))
cov_count = Counter(r[4] for r in sum_rows)
print("summary 63 rows: official_base %d, auxiliary_only %d, темно %d; sum s5v2 %d == base %d"
      % (cov_count["official_base"], cov_count["auxiliary_only"], cov_count["темно"], sum(r[1] for r in sum_rows), len(base)))
print("== межканальный дедуп ==")
multi = [e for e in events if "," in e["ch"]]
print("multi-channel events %d of %d; messages in them %d; merged %d"
      % (len(multi), len(events), sum(e["n"] for e in multi), sum(e["n"] for e in multi) - len(multi)))
print("mixed official+radar multi %d; radar-first-with-official %d; official-first-with-radar %d; base multi %d of %d"
      % (sum(1 for e in multi if "official_base" in {layer_of(c) for c in e["ch"].split(",")} and "radar" in {layer_of(c) for c in e["ch"].split(",")}),
         sum(1 for e in events if e["cls"] == "radar" and any(layer_of(c) == "official_base" for c in e["ch"].split(","))),
         sum(1 for e in events if e["cls"] == "official" and any(layer_of(c) == "radar" for c in e["ch"].split(","))),
         sum(1 for e in base if "," in e["ch"]), len(base)))
msg_by = Counter((m["terr"], m["ch"]) for m in msgs)
evpart = defaultdict(Counter)
for e in events:
    evpart[e["terr"]].update(e["ch"].split(","))
regions = {"Республика Крым": ["operativ_crimea", "Aksenov82", "razvozhaev", "alertsev"], "Севастополь": ["mchs_sevastopol", "razvozhaev", "alertsev"], "Москва": ["mchs_mo", "mos_sobyanin", "radar_moscoww"], "Московская область": ["mchs_mo", "mos_sobyanin", "radar_moscoww"], "Курская область": ["gubernator_46"], "Белгородская область": ["operativno31"]}
for t, chs in regions.items():
    evs = [e for e in events if e["terr"] == t]
    mu = [e for e in evs if "," in e["ch"]]
    print("%s: s2 %d; multi %d; merged %d; %s"
          % (t, len(evs), len(mu), sum(e["n"] for e in mu) - len(mu), [(c, msg_by.get((t, c), 0), evpart[t].get(c, 0)) for c in chs]))
print("== 25 территорий S3=0 (v1) -> v2 ==")
v1chain = {r["territory"]: r for r in read_csv(COV1 / "territory_chain.csv")}
v1base = Counter()
for r in read_csv(SERIES / "base_index.csv"):
    v1base[r["territory"]] += int(r["events"])
watch = ["Воронежская область", "Ростовская область", "Брянская область", "Тульская область", "Саратовская область", "Орловская область", "Калужская область", "Нижегородская область", "Волгоградская область", "Тамбовская область", "Ставропольский край"]
for t in watch:
    v1 = v1chain.get(t, {})
    print("%s: v1 %s/%s/%s/%s -> v2 s2 %d s3 %d s4 %d s5v2 %d"
          % (t, v1.get("s2_all"), v1.get("s3_official"), v1.get("s4_nonspec"), v1.get("s5_base"),
             sum(1 for e in events if e["terr"] == t), sum(1 for e in official if e["terr"] == t),
             sum(1 for e in nonspec if e["terr"] == t), bt.get(t, 0)))
old19 = set(v1base)
print("old-19 base: v1 %d -> v2 %d; regressions: %s; new base territories vs v1: %d"
      % (sum(v1base.values()), sum(bt.get(t, 0) for t in old19), [(t, v1base[t], bt.get(t, 0)) for t in sorted(old19) if bt.get(t, 0) < v1base[t]], len(bt) - len(bt.keys() & old19)))
print("== 17 тёмных (base/radar_conc/ind_conc/s2) ==")
print("; ".join("%s %d/%d/%d/%d" % (t, bt.get(t, 0), radc.get(t, 0), indc.get(t, 0), sum(1 for e in events if e["terr"] == t)) for t in DARK17))
print("== insurance / independent ==")
print("insurance: S1 %d, S2 %d (spec %d), concrete %d, base %d; independent: S1 %d, S2 %d (spec %d), concrete %d/%d, base %d"
      % (len(lmsg["insurance"]), sum(1 for e in events if elayer(e) == "insurance"),
         sum(1 for e in events if elayer(e) == "insurance" and e["spec"]), len(ins_conc),
         sum(1 for e in base if elayer(e) == "insurance"), len(lmsg["independent"]),
         sum(1 for e in events if elayer(e) == "independent"),
         sum(1 for e in events if elayer(e) == "independent" and e["spec"]), len(ind_conc),
         len({e["terr"] for e in ind_conc}), sum(1 for e in base if elayer(e) == "independent")))
print("dark17 candidates check: registry_found downloaded=нет -> %s; lead_sources governor rows matched dark: %s"
      % ([(r["username"], r["default_territory"]) for r in notdl], sum(1 for ln in lead_lines if any(short in ln for short in [t.replace(" область", "") for t in DARK17]))))
print("== 'не определено' атрибуция ==")
nd = [e for e in base if e["terr"] == "не определено"]
print("base %d (%.1f%%); top %s; official S3 %d; official msgs %d"
      % (len(nd), 100.0 * len(nd) / len(base), Counter(first_ch(e) for e in nd).most_common(5),
         sum(1 for e in official if e["terr"] == "не определено"),
         sum(1 for m in msgs if m["layer"] == "official_base" and m["terr"] == "не определено")))
print("== тренды v2 base ==")
q = Counter()
for e in base:
    t = e["t"]; q["%d-Q%d" % (t.year, (t.month - 1) // 3 + 1)] += 1
mo = Counter("%d-%02d" % (e["t"].year, e["t"].month) for e in base)
print("quarterly: %s; 2026 monthly: %s" % (sorted(q.items()), sorted(kv for kv in mo.items() if kv[0].startswith("2026"))))
day = Counter(e["t"].date() for e in base)
def davg(a, b):
    return sum(v for k, v in day.items() if a <= k <= b)
print("daily base avg: apr %.1f; may1-29 %.1f; may30-jun %.1f; jul %.1f; aug %.1f"
      % (davg(date(2026, 4, 1), date(2026, 4, 30)) / 30, davg(date(2026, 5, 1), date(2026, 5, 29)) / 29,
         davg(date(2026, 5, 30), date(2026, 6, 30)) / 32, davg(date(2026, 7, 1), date(2026, 7, 31)) / 31,
         davg(date(2026, 8, 1), date(2026, 8, 31)) / 31))
for ch in ("operativno31", "gubernator_46"):
    b1 = sum(1 for e in base if first_ch(e) == ch and date(2026, 5, 1) <= e["t"].date() <= date(2026, 5, 29))
    b2 = sum(1 for e in base if first_ch(e) == ch and date(2026, 5, 30) <= e["t"].date() <= date(2026, 6, 30))
    print("%s base/day: 1-29.05 %.1f -> 30.05-30.06 %.1f" % (ch, b1 / 29, b2 / 32))
povt = Counter("%d-%02d" % (m["t"].year, m["t"].month) for m in msgs if m["ch"] == "operativno31" and "ПОВТОРНОЙ" in m["text"].upper())
print("operativno31 «УГРОЗА ПОВТОРНОЙ» by month:", sorted(povt.items()))
wk = Counter(isowk(e["t"]) for e in base)
print("base ISO weeks %d (%s..%s); 2025-W01 %d (v1 W53+W00: 14+32); 2026-W01 %d (v1 W00: 15)"
      % (len(wk), min(wk), max(wk), wk.get("2025-W01", 0), wk.get("2026-W01", 0)))
v1w = Counter()
for r in read_csv(SERIES / "base_index.csv"):
    v1w[r["week"]] += int(r["events"])
print("v1 base_index W00: меток %d событий %d; W53: меток %d событий %d"
      % (sum(1 for k in v1w if k.endswith("W00")), sum(v for k, v in v1w.items() if k.endswith("W00")),
         sum(1 for k in v1w if "W53" in k), sum(v for k, v in v1w.items() if "W53" in k)))
print("== files ==")
for name in ("chain_layers.csv", "grid_week_layer.csv", "territory_summary.csv", "dark17.csv"):
    print("   %s: %d bytes" % (COV / name, (COV / name).stat().st_size))

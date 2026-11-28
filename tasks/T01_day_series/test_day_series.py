#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T01 (дневной ряд base по реестру v2).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T01_day_series/test_day_series.py
(из корня стенда). Независимый пересчёт через tdlib v2 + territories v2 воркера:
пины messages/events/base/day/week/layers, инвариант T00 побайтово, содержание
territories.py (29 новых DEFAULT, 3 v1-радара отсутствуют, 23 старые intact),
структуры и мультимножества трёх CSV. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import re
import sys
from collections import Counter
from datetime import date
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T01_day_series"
SERIES2 = PROJECT / "work" / "series2"
DATA_TG = PROJECT / "data" / "tg"
TDLIB = STEND / "tdlib"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/channels.py": "e6100c664d22b32f9c1f95631a4b6255f480e1a67fe35e91c2a67b0fcef7f2b9",
    "tdlib/channels.csv": "2f281c573f061d00a0c40fef523cc2b34411642fcb720e1759ad18e22282ba4c",
    "tdlib/events.py": "a964e2cb57b9383cd02c829703a0a3c3a3a00661f552a69b67938a662a64befe",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "work/series/events.csv": "aa298ebe2a0cc40dbc2ec12f9389e245ec50915c4b7b24691c6af90cfd2dd147",
    "work/series/base_index.csv": "d65339791306694f82a2b8cdb176e37d7ca66a9ddae3146bc55d0a377001bd51",
    "data/tg/Aksenov82/messages.csv": "0acc9164e0ff92995c000f5e0a3038adcbffea51e68fb2d068f945703d472fcd",
    "data/tg/E_V_Kovalchuk/messages.csv": "c3ba55ab8bf49ff6d92a612e3739df2b8b811aeed047614b313009838ba11705",
    "data/tg/Klychkov_Andrey/messages.csv": "7c28b9400a8efbeef9c765fb082265dad7afad7c6e2ff053568774aae9b21fff",
    "data/tg/PervyshovEA/messages.csv": "453ea6d7509039088f759a9c43e4c11f43d7f3f23f21dd5680b1f783b689781a",
    "data/tg/RDFradar/messages.csv": "264e0b69ce8dc69fa0341c95915b5ed8b6b70a6e997d66efbe5b011ffe4386cd",
    "data/tg/Radar_Moscow_99/messages.csv": "c666fc78d80b56810a97ba230c121ce082eb2f998a8f7a151ee42975cdb922cc",
    "data/tg/Shapsha_VV/messages.csv": "67b9d9e93ca5a66a175a125001451db8778b3648e795335f74308d85495c3e60",
    "data/tg/YakutiaOpershtab/messages.csv": "4ce759aebb67e2ce6e229f8f62c9b5a9e86bc1cb2c23c66ec7d5230dfb05bc5d",
    "data/tg/Yuri_Slusar/messages.csv": "b1c30f284118010070eae343ebeb92b827d8e706672339a9ef383ba38bcc976b",
    "data/tg/alertsev/messages.csv": "a8e3102568b1af9dd18b4dd9842dfec46f99a3d95402ae2cd88ee1cd1894d78c",
    "data/tg/astrapress/messages.csv": "27cd92b16e8b58a5b95cbb4500465d39542cf54ffc424d7b34cadf4a599d9bc7",
    "data/tg/busargin_r/messages.csv": "e5da81e7c9d67d7f4931e779ddd03e7220664077e287dacd7007ccf8c5a3f345",
    "data/tg/coronavirus_stavropol/messages.csv": "8de918795328f12e082ec26b4e4af04505184affa1eb2952e4289a405b8cbf90",
    "data/tg/dmilyaev/messages.csv": "16379e3740e7dd0f484291c236f7af855eae4d524a8bd8f8ef156f9a9894d4c9",
    "data/tg/fedorishchev_official/messages.csv": "bc24ead73106910483bd9f24154fdba57c9729606b2c5f4bed793e9f198aafcf",
    "data/tg/glebnikitin_nn/messages.csv": "6b36a2e5f997d464891808f870260cf7aef236c17e16e8f41ef84ebe10932227",
    "data/tg/govvrn36/messages.csv": "b0698fe233368c46e3e9a3252813a552515e1062c482d7cd28fa536eb9c275c1",
    "data/tg/gu_mchs_tambov/messages.csv": "a46f78f56a916f52b4b169bb0aae9289acb1add5c0b81734a4f7d2c1acae2fca",
    "data/tg/gubernator_46/messages.csv": "c5e54476e9ace355e8ce291eb7d38e7b94617acbab47c42c88f0d69fb57672c1",
    "data/tg/gusev_36/messages.csv": "b48806e21ff123830251c1c38aafb28d7fd77efad7245f40e72cee70dd02354f",
    "data/tg/insurancenew/messages.csv": "4b63db0c696e94a642b35b108bcbcbfa245cf47e2a9edcceedf9d4ea043e8a78",
    "data/tg/mchs34/messages.csv": "b6c4d9b3af54f3ec0e2794178266eae5380014466ae626607ad3f0f541e39544",
    "data/tg/mchs36/messages.csv": "e31064876bb79788d5e9b1a1f22057b6d2f235c8bb7e543c4db6b964a033c474",
    "data/tg/mchs40/messages.csv": "d7298fd31a0538901a903edb7a9e2e688f2b011dbe0272f82455a36fd7b8604f",
    "data/tg/mchs52/messages.csv": "460d02ef111508d9e28bcf6c1f617fa8048b559d7514f71ca77d127fdafbed7a",
    "data/tg/mchs71tula/messages.csv": "efa3f8bc3b90d042ce54a4964eb5abdfaf6138690ca491bb903db645c1fc29f2",
    "data/tg/mchs_64/messages.csv": "ea7cf15c477c486647a2692c4ead03242ca509d7a2dc0ba9c6d663a65a7efa99",
    "data/tg/mchs_bryansk/messages.csv": "98159e6293cb9e0c30e388f34df173825f33003c501f6d6f0df870d859b91a62",
    "data/tg/mchs_mo/messages.csv": "1f02d742c33488fbc4fcb7c348fe161c8c4eb75b382f6641fb1ec3998329b629",
    "data/tg/mchs_official/messages.csv": "b9e774334f7f5b5828bcee9869d1cc9bf06c94e6cfc9eb71fdd9ea779dbacf9c",
    "data/tg/mchs_orel/messages.csv": "3a28f92afc750aec427e785b5e2107d4343935e5a7a0112c2723c7797ae16426",
    "data/tg/mchs_rostov/messages.csv": "cf0e35fa40f3057d860ee7da4cc96ceb1983b02180265250dbc83665914aeeca",
    "data/tg/mchs_sevastopol/messages.csv": "8a85120b8584442eeb57d33666129052139100e633b34a1b2792bb4be9b6725e",
    "data/tg/mchs_sochi/messages.csv": "abf8251bc5433364e624b5cd67bc1cbd2485389a5fe64c6af0d8b6b3f9600361",
    "data/tg/mchs_volgograd/messages.csv": "79e30de8fffc9dbb33313d743eb03b1c59fa2d4e4d1d91fd853decaab292ba61",
    "data/tg/mchsdagestan/messages.csv": "d60395af861642e9fc271dbf55ca1f22ad3ff0aa08734c67d490459df33c9389",
    "data/tg/mchskbr/messages.csv": "d6b324853bf0d7a4ccd30531fef246275468892da873e81ea730af4984af20c7",
    "data/tg/mchstomsk/messages.csv": "93d21c4449c3100dfdaa4a5359d2bef8fe7face1f90c3bf954f5f80d00bffc35",
    "data/tg/mos_sobyanin/messages.csv": "c11a42ea15442576d3b04fee8b061795107c02cd8a3c1cdb72395528dec93a5f",
    "data/tg/operativ_crimea/messages.csv": "70030bc9a484f44f1d4bd7bc4284c933ad91990e11a1664bbc56b67eb4787cad",
    "data/tg/operativno31/messages.csv": "b6153ce2185ffc2d71b29984120d354bbb3f63a839319a3459cb58034d53ec82",
    "data/tg/opershtab23/messages.csv": "153c305abec08f3ef86bd29977d6b7cfb9a7b321aeff2ea582fc5fa8377fec93",
    "data/tg/opershtab_murmansk/messages.csv": "dcf980052043767b988c412cc0b43323ca42a94b8a8b953d6af6b34b2c91319a",
    "data/tg/radar_moscoww/messages.csv": "c099a71ac02d24cc3e242459376963463b40d86bd5069e7211afd3ccdf03311b",
    "data/tg/radar_plus_bpla/messages.csv": "ded08adfd78ed2c872ab4314ae8b39f27cfe44967478b792494e012cda2b0d02",
    "data/tg/radar_russia_monitor/messages.csv": "12452d2af9a29a2682114b52e6fa9892a54d0637c7ecee6b5fd33944a224ce90",
    "data/tg/radarrrussi/messages.csv": "c8c063023a9a190d2572a8359655ddc4f695b30a74dd1f188bb5ff2da64b6f39",
    "data/tg/radarrussiia/messages.csv": "07bd22d2fcdce2b49695f1f9d33674b7954f1b7c963b6b5d842ae7af5a24f1e6",
    "data/tg/razvozhaev/messages.csv": "67e4135a488a483b581bf21bdddbba5ac91728683338260210664ff577a66b70",
    "data/tg/rostovregion/messages.csv": "06509208a5938ac0eaae4254ca5f370fb511ce4fac279b8f1765698e70c62691",
    "data/tg/ryazanoblast_official/messages.csv": "13d32681b2188e41fcc2c08f89c5419bb6d6699e49470fdadd46b912be72e750",
    "data/tg/shtabkrsk/messages.csv": "6f17e26901c229e451624ed89924ddc9f08532ebed26c8f02d24ada0c2532d0c",
    "data/tg/ssluchay/messages.csv": "3aee3570a1a6acb87725ece1963db76d6eb35c14f86e7e0b30820c27e3d70a27",
    "data/tg/tatar_opershtab/messages.csv": "ccaac0c59de4df9f19171d8ba1203bf6dfca67332deeaacaab8a1630aef4a129",
    "data/tg/volgadmin/messages.csv": "68dbcb591f15f925b32a4b08829d766fa56f4d65498cf88533f9047052d807ec",
}

OLD23 = {
    "operativno31": "Белгородская область",
    "gubernator_46": "Курская область",
    "opershtab23": "Краснодарский край",
    "operativ_crimea": "Республика Крым",
    "opershtab_murmansk": "Мурманская область",
    "coronavirus_stavropol": "Ставропольский край",
    "tatar_opershtab": "Республика Татарстан",
    "shtabkrsk": "Красноярский край",
    "fedorishchev_official": "Самарская область",
    "YakutiaOpershtab": "Республика Саха (Якутия)",
    "ryazanoblast_official": "Рязанская область",
    "mchsdagestan": "Республика Дагестан",
    "mchskbr": "Кабардино-Балкарская Республика",
    "mchs_mo": "Московская область",
    "mchs_sevastopol": "Севастополь",
    "mchstomsk": "Томская область",
    "mchs_sochi": "Краснодарский край",
    "mchs_official": "РФ (федеральный)",
    "radarrussiia": "РФ (федеральный)",
    "radarrrussi": "РФ (федеральный)",
    "radar_russia_monitor": "РФ (федеральный)",
    "insurancenew": "РФ (страховой контур)",
    "mos_sobyanin": "Москва",
}

TERR_PINS = {
    "Белгородская область": 3061, "Курская область": 3020,
    "Воронежская область": 1110, "Тульская область": 498,
    "Брянская область": 347, "Краснодарский край": 229,
    "Ставропольский край": 217, "Республика Крым": 216,
    "Орловская область": 127, "Самарская область": 113,
    "Республика Дагестан": 66, "Республика Татарстан": 42,
    "Северный Кавказ (несколько субъектов)": 39,
    "Ростовская область": 15, "Севастополь": 13,
    "Калужская область": 11, "Саратовская область": 9,
    "Рязанская область": 7, "Москва": 3,
    "Республика Коми": 2, "Мурманская область": 2,
    "Тамбовская область": 2, "Нижегородская область": 2,
    "Волгоградская область": 2,
    "Кабардино-Балкарская Республика": 2,
    "Московская область": 2, "Чеченская Республика": 1,
    "Новосибирская область": 1,
}

WEEK_RE = re.compile(r"^\d{4}-W\d{2}$")
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
problems = []


def check(cond, msg):
    if not cond:
        problems.append(msg)


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def read_rows(csvp):
    with io.open(csvp, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        rows = list(rd)
    return cols, rows


for rel, want in INPUT_HASHES.items():
    p = STEND / rel if rel.startswith("tdlib/") else PROJECT / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

import tdlib.events as td_events  # noqa: E402
import tdlib.channels as td_channels  # noqa: E402
import tdlib.territories as td_terr  # noqa: E402

# --- territories v2: содержание (не хеш — выход задания) ---
with io.open(TDLIB / "channels.csv", encoding="utf-8-sig") as f:
    reg_rows = list(csv.DictReader(f, delimiter=";"))
new29 = reg_rows[26:]
check(len(new29) == 29, "реестр: новых каналов %d, ожидалось 29" % len(new29))
norm = {"astrapress": "РФ (федеральный)", "radar_plus_bpla": "РФ (федеральный)"}
for r in new29:
    want = norm.get(r["username"], r["default_territory"])
    check(td_terr.DEFAULT.get(r["username"]) == want,
          "territories v2: DEFAULT[%s]=%r, ожидалось %r"
          % (r["username"], td_terr.DEFAULT.get(r["username"]), want))
for u in ("RDFradar", "Radar_Moscow_99", "radar_moscoww"):
    check(u not in td_terr.DEFAULT,
          "territories v2: v1-радар %s получил DEFAULT (инвариант T00)" % u)
for u, t in OLD23.items():
    check(td_terr.DEFAULT.get(u) == t,
          "territories v2: старая запись %s изменена" % u)

# --- независимый пересчёт пинов ---
reg = td_channels.load()
msgs = td_events.load_messages(str(DATA_TG))
check(len(msgs) == 84180, "messages: %d, пин 84 180" % len(msgs))
events = td_events.cluster(msgs)
check(len(events) == 44682, "events: %d, пин 44 682" % len(events))
check(len({e["terr"] for e in events}) == 63, "territories: %d, пин 63"
      % len({e["terr"] for e in events}))
check(sum(1 for e in events if e["terr"] == "не определено") == 1438,
      "events neopred: %d, пин 1 438" % sum(1 for e in events
                                             if e["terr"] == "не определено"))


def st_of(ch):
    return reg[ch]["status"]


def any_status(e, statuses):
    return any(st_of(c) in statuses for c in e["ch"].split(","))


official = {"official_gov", "official_mchs"}
base_best = [e for e in events if (not e["spec"]) and e["ty"] != "прочее"
             and any_status(e, official)]
check(len(base_best) == 9165, "base_best: %d, пин 9 165" % len(base_best))
base_cls = td_events.base_events(events)
check(len(base_cls) == 8821, "base_cls: %d, пин 8 821" % len(base_cls))
day = [e for e in base_best
       if e["terr"] != "РФ (федеральный)" and "страховой" not in e["terr"]]
check(len(day) == 9159, "base_day: %d, пин 9 159" % len(day))
check(len({e["terr"] for e in day}) == 28, "base_day territories: %d, пин 28"
      % len({e["terr"] for e in day}))
check(sum(1 for e in day if e["terr"] == "не определено") == 0,
      "base_day neopred > 0")
check(sum(1 for e in base_best if e["terr"] == "РФ (федеральный)") == 6,
      "base_best federal: %d, пин 6"
      % sum(1 for e in base_best if e["terr"] == "РФ (федеральный)"))
terr_counts = Counter(e["terr"] for e in day)
for name, want in TERR_PINS.items():
    check(terr_counts.get(name, 0) == want,
          "territory %s: %d, пин %d" % (name, terr_counts.get(name, 0), want))
check(min(e["t"] for e in day).date() == date(2023, 2, 21),
      "base_day domain min != 2023-02-21")
check(max(e["t"] for e in day).date() == date(2026, 11, 27),
      "base_day domain max != 2026-11-27")
weeks = {e["t"].isocalendar()[:2] for e in day}
check(len(weeks) == 157, "iso_weeks: %d, пин 157" % len(weeks))
check(all(w[1] != 0 for w in weeks), "iso_weeks: W00 найден")

radar_concrete = [e for e in events if (not e["spec"])
                  and any_status(e, {"radar_private"})]
indep_concrete = [e for e in events if (not e["spec"])
                  and any_status(e, {"independent_media"})]
ins_any = [e for e in events if any_status(e, {"insurance"})]
check(len(radar_concrete) == 30841, "radar_concrete: %d, пин 30 841"
      % len(radar_concrete))
check(len(indep_concrete) == 309, "indep_concrete: %d, пин 309"
      % len(indep_concrete))
check(len(ins_any) == 8, "insurance_any: %d, пин 8" % len(ins_any))

# --- инвариант T00: rebuild 26 == events.csv побайтово ---
original26 = [r["username"] for r in reg_rows[:26]]
msgs26 = td_events.load_messages(str(DATA_TG), usernames=original26)
ev26 = td_events.cluster(msgs26)
check(len(ev26) == 35709, "rebuild26 events: %d, пин 35 709" % len(ev26))
check(len(td_events.base_events(ev26)) == 6763, "rebuild26 base_cls: %d, пин 6 763"
      % len(td_events.base_events(ev26)))
bb26 = [e for e in ev26 if (not e["spec"]) and e["ty"] != "прочее"
        and any_status(e, official)]
check(len(bb26) == 6964, "rebuild26 base_best: %d, пин 6 964" % len(bb26))
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"],
           str(e["n"]), e["text"][:150]] for e in ev26]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
check(rows26 == ref, "инвариант T00: rebuild 26 каналов != events.csv "
      "(%d vs %d строк)" % (len(rows26), len(ref)))

# --- base_day.csv ---
cols, rows = read_rows(SERIES2 / "base_day.csv")
check(cols == ["date", "territory", "events"], "base_day: колонки %s" % cols)
check(len(rows) == 3262, "base_day: строк %d, пин 3 262" % len(rows))
check(sum(int(r["events"]) for r in rows) == 9159, "base_day: сумма != 9 159")
check(all(DATE_RE.match(r["date"]) for r in rows), "base_day: формат date")
check(all(r["territory"] != "не определено" and "федеральный" not in r["territory"]
          and "страховой" not in r["territory"] for r in rows),
      "base_day: посторонняя территория")
check(rows == sorted(rows, key=lambda r: (r["date"], r["territory"])),
      "base_day: не отсортировано (date, territory)")
calc_day = {}
for e in day:
    k = (e["t"].date().isoformat(), e["terr"])
    calc_day[k] = calc_day.get(k, 0) + 1
file_day = {(r["date"], r["territory"]): int(r["events"]) for r in rows}
check(file_day == calc_day, "base_day: мультимножество != пересчёт")

# --- base_week_v2.csv ---
cols, rows = read_rows(SERIES2 / "base_week_v2.csv")
check(cols == ["territory", "week", "type", "events"], "base_week_v2: колонки %s"
      % cols)
check(len(rows) == 1276, "base_week_v2: строк %d, пин 1 276" % len(rows))
check(sum(int(r["events"]) for r in rows) == 9159, "base_week_v2: сумма != 9 159")
check(all(WEEK_RE.match(r["week"]) and not r["week"].endswith("W00")
          for r in rows), "base_week_v2: ISO-недели с артефактом")
check(rows == sorted(rows, key=lambda r: (r["territory"], r["week"], r["type"])),
      "base_week_v2: не отсортировано")
calc_week = {}
for e in day:
    iso = e["t"].isocalendar()
    k = (e["terr"], "%d-W%02d" % (iso[0], iso[1]), e["ty"])
    calc_week[k] = calc_week.get(k, 0) + 1
file_week = {(r["territory"], r["week"], r["type"]): int(r["events"])
             for r in rows}
check(file_week == calc_week, "base_week_v2: мультимножество != пересчёт")

# --- layer_day.csv ---
cols, rows = read_rows(SERIES2 / "layer_day.csv")
check(cols == ["date", "territory", "layer", "events"], "layer_day: колонки %s"
      % cols)
check(len(rows) == 11914, "layer_day: строк %d, пин 11 914" % len(rows))
check({r["layer"] for r in rows} == {"official_base", "radar", "independent"},
      "layer_day: слои вне vocab")
check(sum(int(r["events"]) for r in rows) == 34955,
      "layer_day: сумма events != 34 955")
calc_layer = {}
for (dt, terr), n in calc_day.items():
    calc_layer[(dt, terr, "official_base")] = n
for e in radar_concrete:
    if e["terr"] == "РФ (федеральный)":
        continue
    k = (e["t"].date().isoformat(), e["terr"], "radar")
    calc_layer[k] = calc_layer.get(k, 0) + 1
for e in indep_concrete:
    if e["terr"] == "РФ (федеральный)":
        continue
    k = (e["t"].date().isoformat(), e["terr"], "independent")
    calc_layer[k] = calc_layer.get(k, 0) + 1
file_layer = {(r["date"], r["territory"], r["layer"]): int(r["events"])
              for r in rows}
check(file_layer == calc_layer, "layer_day: мультимножество != пересчёт")
radar_rows = [r for r in rows if r["layer"] == "radar"]
check(len(radar_rows) == 8493, "layer_day radar: %d, пин 8 493" % len(radar_rows))
check(sum(1 for r in radar_rows if r["territory"] == "не определено") == 249,
      "layer_day radar neopred != 249")
check(sum(1 for r in rows if r["layer"] == "independent") == 159,
      "layer_day independent != 159")
check(sum(1 for r in rows if r["layer"] == "official_base") == 3262,
      "layer_day official_base != 3 262")
check(rows == sorted(rows, key=lambda r: (r["date"], r["territory"], r["layer"])),
      "layer_day: не отсортировано")

# --- REPORT ---
rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 4000,
      "REPORT.md отсутствует или слишком мал")
if rep.exists():
    txt = io.open(rep, encoding="utf-8").read()
    for word in ("best-layer", "territories v2", "Саратов", "9 159"):
        check(word in txt, "REPORT: нет слова %r" % word)

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

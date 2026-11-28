#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""LOCAL CHECK (scratch, НЕ замороженная проверка). Копия test_merge_registry.py
с единственным изменением: tools/* резолвятся в PROJECT/tools (как в T16/T20),
так как stand-root tools/ отсутствует в среде (перенесён в to_delete 13:33 сегодня).
Содержательные проверки — идентичны замороженному тесту."""

import csv
import hashlib
import io
import os
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T21_merge_registry"
DATA_TG = PROJECT / "data" / "tg"
DATA_UKR = PROJECT / "data" / "ukr"
TDLIB = STEND / "tdlib"

sys.path.insert(0, str(STEND))

FREEZE_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/territories.py": "9d9c17dc545665d3ba7122487bf33f4c1a71b00723ac90c967367b4a654a668a",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "tools/tg_pull.py": "b22afe7735b14d4cbd7ac5b83f60f3886863dbc3d2af8c7be47d3d63e4798276",
    "tools/tg_reparse.py": "57775a173ffecb208fd6ad512a4f835e156dca87c95734773f4066f5d57a315c",
    "tools/verify_tg.py": "6a5f7c991d567ac4442432602a88a6103931d97086cda1e8325f1ce0b3ce4eb9",
    "projects/2026-11_ru-terrorism/work/series/events.csv": "aa298ebe2a0cc40dbc2ec12f9389e245ec50915c4b7b24691c6af90cfd2dd147",
    "projects/2026-11_ru-terrorism/work/series/base_index.csv": "d65339791306694f82a2b8cdb176e37d7ca66a9ddae3146bc55d0a377001bd51",
    "data/tg/RDFradar/messages.csv": "264e0b69ce8dc69fa0341c95915b5ed8b6b70a6e997d66efbe5b011ffe4386cd",
    "data/tg/Radar_Moscow_99/messages.csv": "c666fc78d80b56810a97ba230c121ce082eb2f998a8f7a151ee42975cdb922cc",
    "data/tg/YakutiaOpershtab/messages.csv": "4ce759aebb67e2ce6e229f8f62c9b5a9e86bc1cb2c23c66ec7d5230dfb05bc5d",
    "data/tg/coronavirus_stavropol/messages.csv": "8de918795328f12e082ec26b4e4af04505184affa1eb2952e4289a405b8cbf90",
    "data/tg/fedorishchev_official/messages.csv": "bc24ead73106910483bd9f24154fdba57c9729606b2c5f4bed793e9f198aafcf",
    "data/tg/gubernator_46/messages.csv": "c5e54476e9ace355e8ce291eb7d38e7b94617acbab47c42c88f0d69fb57672c1",
    "data/tg/insurancenew/messages.csv": "4b63db0c696e94a642b35b108bcbcbfa245cf47e2a9edcceedf9d4ea043e8a78",
    "data/tg/mchs_mo/messages.csv": "1f02d742c33488fbc4fcb7c348fe161c8c4eb75b382f6641fb1ec3998329b629",
    "data/tg/mchs_official/messages.csv": "b9e774334f7f5b5828bcee9869d1cc9bf06c94e6cfc9eb71fdd9ea779dbacf9c",
    "data/tg/mchs_sevastopol/messages.csv": "8a85120b8584442eeb57d33666129052139100e633b34a1b2792bb4be9b6725e",
    "data/tg/mchs_sochi/messages.csv": "abf8251bc5433364e624b5cd67bc1cbd2485389a5fe64c6af0d8b6b3f9600361",
    "data/tg/mchsdagestan/messages.csv": "d60395af861642e9fc271dbf55ca1f22ad3ff0aa08734c67d490459df33c9389",
    "data/tg/mchskbr/messages.csv": "d6b324853bf0d7a4ccd30531fef246275468892da873e81ea730af4984af20c7",
    "data/tg/mchstomsk/messages.csv": "93d21c4449c3100dfdaa4a5359d2bef8fe7face1f90c3bf954f5f80d00bffc35",
    "data/tg/mos_sobyanin/messages.csv": "c11a42ea15442576d3b04fee8b061795107c02cd8a3c1cdb72395528dec93a5f",
    "data/tg/operativ_crimea/messages.csv": "70030bc9a484f44f1d4bd7bc4284c933ad91990e11a1664bbc56b67eb4787cad",
    "data/tg/operativno31/messages.csv": "b6153ce2185ffc2d71b29984120d354bbb3f63a839319a3459cb58034d53ec82",
    "data/tg/opershtab23/messages.csv": "153c305abec08f3ef86bd29977d6b7cfb9a7b321aeff2ea582fc5fa8377fec93",
    "data/tg/opershtab_murmansk/messages.csv": "dcf980052043767b988c412cc0b43323ca42a94b8a8b953d6af6b34b2c91319a",
    "data/tg/radar_moscoww/messages.csv": "c099a71ac02d24cc3e242459376963463b40d86bd5069e7211afd3ccdf03311b",
    "data/tg/radar_russia_monitor/messages.csv": "12452d2af9a29a2682114b52e6fa9892a54d0637c7ecee6b5fd33944a224ce90",
    "data/tg/radarrrussi/messages.csv": "c8c063023a9a190d2572a8359655ddc4f695b30a74dd1f188bb5ff2da64b6f39",
    "data/tg/radarrussiia/messages.csv": "07bd22d2fcdce2b49695f1f9d33674b7954f1b7c963b6b5d842ae7af5a24f1e6",
    "data/tg/ryazanoblast_official/messages.csv": "13d32681b2188e41fcc2c08f89c5419bb6d6699e49470fdadd46b912be72e750",
    "data/tg/shtabkrsk/messages.csv": "6f17e26901c229e451624ed89924ddc9f08532ebed26c8f02d24ada0c2532d0c",
    "data/tg/tatar_opershtab/messages.csv": "ccaac0c59de4df9f19171d8ba1203bf6dfca67332deeaacaab8a1630aef4a129",
}

# (username, status, default_territory) — первые 26 строк channels.csv v2 (порядок
# sorted(os.listdir) исходных 26, как зафиксировано приёмкой T00)
ORIGINAL26 = [
    ("RDFradar", "radar_private", "не определено"),
    ("Radar_Moscow_99", "radar_private", "не определено"),
    ("YakutiaOpershtab", "official_gov", "Республика Саха (Якутия)"),
    ("coronavirus_stavropol", "official_gov", "Ставропольский край"),
    ("fedorishchev_official", "official_gov", "Самарская область"),
    ("gubernator_46", "official_gov", "Курская область"),
    ("insurancenew", "insurance", "РФ (страховой контур)"),
    ("mchs_mo", "official_mchs", "Московская область"),
    ("mchs_official", "official_mchs", "РФ (федеральный)"),
    ("mchs_sevastopol", "official_mchs", "Севастополь"),
    ("mchs_sochi", "official_mchs", "Краснодарский край"),
    ("mchsdagestan", "official_mchs", "Республика Дагестан"),
    ("mchskbr", "official_mchs", "Кабардино-Балкарская Республика"),
    ("mchstomsk", "official_mchs", "Томская область"),
    ("mos_sobyanin", "official_gov", "Москва"),
    ("operativ_crimea", "official_gov", "Республика Крым"),
    ("operativno31", "official_gov", "Белгородская область"),
    ("opershtab23", "official_gov", "Краснодарский край"),
    ("opershtab_murmansk", "official_gov", "Мурманская область"),
    ("radar_moscoww", "radar_private", "не определено"),
    ("radar_russia_monitor", "radar_private", "РФ (федеральный)"),
    ("radarrrussi", "radar_private", "РФ (федеральный)"),
    ("radarrussiia", "radar_private", "РФ (федеральный)"),
    ("ryazanoblast_official", "official_gov", "Рязанская область"),
    ("shtabkrsk", "official_gov", "Красноярский край"),
    ("tatar_opershtab", "official_gov", "Республика Татарстан"),
]
ORIGINAL26_NAMES = [t[0] for t in ORIGINAL26]
VOCAB = {"official_gov", "official_mchs", "radar_private", "insurance", "independent_media"}
DT_RE = __import__("re").compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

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


for rel, want in FREEZE_HASHES.items():
    p = STEND / rel if rel.startswith("tdlib/") or rel.startswith("tools/") else PROJECT / rel
    if rel.startswith("projects/"):
        p = STEND / rel
    elif rel.startswith("data/"):
        p = PROJECT / rel
    elif rel.startswith("tools/"):
        p = PROJECT / rel
    else:
        p = STEND / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

import tdlib.channels as td_channels
import tdlib.events as td_events

# --- channels.csv v2 ---
ch_path = TDLIB / "channels.csv"
check(ch_path.exists(), "tdlib/channels.csv отсутствует")
if ch_path.exists():
    with io.open(ch_path, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        check(cols == ["username", "status", "author_role", "default_territory", "basis"],
              "channels.csv v2: колонки %s" % cols)
        v2rows = list(rd)
    check(len(v2rows) >= 55, "channels.csv v2: строк %d, ожидалось >= 55" % len(v2rows))
    first26 = [(r["username"], r["status"], r["default_territory"]) for r in v2rows[:26]]
    check(first26 == ORIGINAL26, "channels.csv v2: первые 26 строк ≠ эталону T00 "
          "(порядок/статусы/default_territory должны быть сохранены)")
    seen = set()
    for r in v2rows:
        check(r["status"] in VOCAB, "channels.csv v2: статус %s = %r" % (r["username"], r["status"]))
        check(r["username"] not in seen, "channels.csv v2: дубль username " + r["username"])
        seen.add(r["username"])
        check(r["basis"].strip() != "" and r["author_role"].strip() != ""
              and r["default_territory"].strip() != "",
              "channels.csv v2: пустые поля у " + r["username"])
    for u in ["ssluchay", "mchs_volgograd", "astrapress", "Aksenov82", "razvozhaev",
              "alertsev", "gusev_36", "Yuri_Slusar", "E_V_Kovalchuk", "PervyshovEA",
              "volgadmin", "govvrn36", "mchs36", "mchs71tula", "radar_plus_bpla"]:
        check(u in seen, "channels.csv v2: нет строки " + u)
    check("exilenova_plus" not in seen and "oko_gora" not in seen
          and "deepstateua" not in seen and "boroshno" not in seen
          and "cyberboroshno" not in seen,
          "channels.csv v2: data/ukr каналы не должны входить в реестр")

# --- reconciliation dirs <-> registry ---
dir_with_rows = set()
for ch in sorted(os.listdir(DATA_TG)):
    csvp = DATA_TG / ch / "messages.csv"
    if not csvp.exists() or csvp.stat().st_size == 0:
        continue
    with io.open(csvp, encoding="utf-8-sig") as f:
        n = sum(1 for _ in csv.DictReader(f, delimiter=";"))
    if n > 0:
        dir_with_rows.add(ch)
check(dir_with_rows <= seen, "reconciliation: каталоги без строки реестра: %s"
      % sorted(dir_with_rows - seen))
reg_rows = {r["username"] for r in v2rows} if ch_path.exists() else set()
extra = reg_rows - dir_with_rows
check(not extra, "reconciliation: строки реестра без каталога/сообщений: %s" % sorted(extra))

# --- reconciliation CSV артефакт ---
rec_path = TASK / "registry_reconciliation.csv"
check(rec_path.exists(), "registry_reconciliation.csv отсутствует")
if rec_path.exists():
    with io.open(rec_path, encoding="utf-8-sig") as f:
        rr = list(csv.DictReader(f, delimiter=";"))
    check(len(rr) >= 55, "registry_reconciliation: строк %d, ожидалось >= 55" % len(rr))

# --- пин-инвариант T00: 26 каналов == events.csv ---
msgs26 = td_events.load_messages(str(DATA_TG), usernames=ORIGINAL26_NAMES)
ev26 = td_events.cluster(msgs26)
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"], str(e["n"]),
           e["text"][:150]] for e in ev26]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
check(rows26 == ref, "пин-инвариант T00: rebuild 26 каналов ≠ events.csv "
      "(%d vs %d строк)" % (len(rows26), len(ref)))

# --- usernames-фильтр поведение ---
msgs1 = td_events.load_messages(str(DATA_TG), usernames=["mchs_official"])
check(all(m["ch"] == "mchs_official" for m in msgs1),
      "usernames-фильтр: load_messages(usernames=['mchs_official']) вернул не только mchs_official")
check(len(msgs1) > 0, "usernames-фильтр: пустой результат для mchs_official")

# --- полный rebuild (v2 registry) ---
msgs_full = td_events.load_messages(str(DATA_TG))
ev_full = td_events.cluster(msgs_full)
check(len(ev_full) > 6763, "полный rebuild: событий %d, ожидалось > 6 763" % len(ev_full))
check(len({e["terr"] for e in ev_full}) > 19, "полный rebuild: территорий %d, ожидалось > 19"
      % len({e["terr"] for e in ev_full}))

# --- глобальная схема по всем каналам (0-байт/отсутствующие пропускаем) ---
for ch in sorted(os.listdir(DATA_TG)):
    csvp = DATA_TG / ch / "messages.csv"
    if not csvp.exists() or csvp.stat().st_size == 0:
        continue
    with io.open(csvp, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        rows = list(rd)
    check(cols == ["msg_id", "datetime", "text"], "схема %s: колонки %s" % (ch, cols))
    bad = [r for r in rows if r.get("datetime") and not DT_RE.match(r["datetime"])]
    check(not bad, "схема %s: %d строк с неверным datetime" % (ch, len(bad)))

rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

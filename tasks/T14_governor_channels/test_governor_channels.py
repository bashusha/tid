#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T14 (добор каналов 10 регионов + независимый слой).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T14_governor_channels/test_governor_channels.py
(из корня стенда). Сверяет: ветвь 1 не тронутась, реестр кандидатов заполнен по правилу,
скачивание соответствует верификации. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import os
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T14_governor_channels"
DATA_TG = PROJECT / "data" / "tg"
TDLIB = STEND / "tdlib"

ORIGINAL26 = ["RDFradar", "Radar_Moscow_99", "YakutiaOpershtab", "coronavirus_stavropol",
              "fedorishchev_official", "gubernator_46", "insurancenew", "mchs_mo",
              "mchs_official", "mchs_sevastopol", "mchs_sochi", "mchsdagestan", "mchskbr",
              "mchstomsk", "mos_sobyanin", "operativ_crimea", "operativno31", "opershtab23",
              "opershtab_murmansk", "radar_moscoww", "radar_russia_monitor", "radarrrussi",
              "radarrussiia", "ryazanoblast_official", "shtabkrsk", "tatar_opershtab"]

CANDIDATES = ["gusev_36", "dmilyaev", "busargin_r", "Klychkov_Andrey", "Shapsha_VV",
              "glebnikitin_nn", "volgograd_adm", "mchs_bryansk", "mchs_voronezh",
              "mchs_rostov", "mchs_tula", "mchs_volgograd", "mchs_saratov", "mchs_orlov",
              "mchs_kaluga", "mchs_nizhny", "mchs_tambov", "astrapress",
              "radar_plus_bpla", "bpla_live"]

VOCAB = {"official_gov", "official_mchs", "independent_media", "radar_private", "insurance"}

INPUT_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/channels.py": "745e2dca968bd7d661e38cf456e18053573a1b1b9437bfa2c037095a513b4d56",
    "tdlib/channels.csv": "2661feb1b28126bb8985b53b7c9df627bd4c8f4fe18c3e983800a8bd3cccc957",
    "tdlib/territories.py": "9d9c17dc545665d3ba7122487bf33f4c1a71b00723ac90c967367b4a654a668a",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "tdlib/events.py": "b24520d9954190b98ebec375629e4b823a8b804df8baf05949e0380425e49481",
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


for rel, want in INPUT_HASHES.items():
    p = STEND / rel if not rel.startswith("projects/") else STEND / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

existing_tg = {d for d in os.listdir(DATA_TG) if os.path.isdir(DATA_TG / d)}
for ch in ORIGINAL26:
    check(ch in existing_tg, "удалён или переименован канал: " + ch)

verify_path = TASK / "verify_output.tsv"
check(verify_path.exists(), "verify_output.tsv отсутствует")
verify_text = verify_path.read_text(encoding="utf-8", errors="replace") if verify_path.exists() else ""
for u in ["gusev_36", "dmilyaev", "busargin_r", "Klychkov_Andrey", "Shapsha_VV",
          "glebnikitin_nn", "volgograd_adm", "astrapress", "radar_plus_bpla"]:
    check(u in verify_text, "verify_output.tsv: нет строки " + u)

reg_rows = list(csv.DictReader(io.open(TASK / "registry_update2.csv", encoding="utf-8-sig"),
                               delimiter=";"))
check(len(reg_rows) >= 10, "registry_update2: строк %d, ожидалось >= 10" % len(reg_rows))
reg = {}
for r in reg_rows:
    check(r["status"] in VOCAB, "registry_update2: статус %s = %r" % (r["username"], r["status"]))
    check(r["downloaded"] in ("да", "нет"), "registry_update2: downloaded %s = %r"
          % (r["username"], r["downloaded"]))
    check(r["basis"].strip() != "", "registry_update2: пустой basis у " + r["username"])
    reg[r["username"]] = r

for u, r in reg.items():
    if r["downloaded"] == "да":
        p = DATA_TG / u / "messages.csv"
        check(p.exists(), "registry: %s downloaded=да, но data/tg/%s/messages.csv нет" % (u, u))
        if p.exists():
            with io.open(p, encoding="utf-8-sig") as f:
                n = sum(1 for _ in csv.DictReader(f, delimiter=";"))
            check(n > 0, "data/tg/%s/messages.csv пуст" % u)
            check(r["messages_rows"] == str(n), "%s: messages_rows = %r, фактически %d"
                  % (u, r["messages_rows"], n))
    else:
        check(r["note"].strip() != "", "registry: %s downloaded=нет, note пуст" % u)

for u, want_status in [("gusev_36", "official_gov"), ("dmilyaev", "official_gov"),
                       ("busargin_r", "official_gov"), ("Klychkov_Andrey", "official_gov"),
                       ("Shapsha_VV", "official_gov"), ("glebnikitin_nn", "official_gov"),
                       ("volgograd_adm", "official_gov"), ("mchs_bryansk", "official_mchs"),
                       ("astrapress", "independent_media"), ("radar_plus_bpla", "radar_private")]:
    if u in reg and reg[u]["downloaded"] == "да":
        check(reg[u]["status"] == want_status,
              "registry: %s status = %s, ждали %s" % (u, reg[u]["status"], want_status))

new_dirs = existing_tg - set(ORIGINAL26)
check(len(new_dirs) <= 22, "data/tg: новых каталогов %d, ожидалось <= 22" % len(new_dirs))
downloaded_yes = {u for u, r in reg.items() if r["downloaded"] == "да"}
check(downloaded_yes <= new_dirs, "registry downloaded=да без каталога: %s" % (downloaded_yes - new_dirs))

rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T19a (скачивание известных губернаторов/ГУ МЧС/Радар ПЛЮС).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T19_governor_channels_v2/a_download/test_governors_known.py
(из корня стенда). Сверяет: ветвь 1 и скачанные ранее каналы не тронуты, глобальную
схему datetime, структуру и статусы registry_known.csv, соответствие скачиваний.
Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import os
import re
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[5]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T19_governor_channels_v2" / "a_download"
DATA_TG = PROJECT / "data" / "tg"

INPUT_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/channels.py": "745e2dca968bd7d661e38cf456e18053573a1b1b9437bfa2c037095a513b4d56",
    "tdlib/channels.csv": "2661feb1b28126bb8985b53b7c9df627bd4c8f4fe18c3e983800a8bd3cccc957",
    "tdlib/territories.py": "9d9c17dc545665d3ba7122487bf33f4c1a71b00723ac90c967367b4a654a668a",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "tdlib/events.py": "b24520d9954190b98ebec375629e4b823a8b804df8baf05949e0380425e49481",
    "tools/tg_pull.py": "b22afe7735b14d4cbd7ac5b83f60f3886863dbc3d2af8c7be47d3d63e4798276",
    "tools/tg_reparse.py": "57775a173ffecb208fd6ad512a4f835e156dca87c95734773f4066f5d57a315c",
    "tools/verify_tg.py": "6a5f7c991d567ac4442432602a88a6103931d97086cda1e8325f1ce0b3ce4eb9",
    "work/series/events.csv": "aa298ebe2a0cc40dbc2ec12f9389e245ec50915c4b7b24691c6af90cfd2dd147",
    "work/series/base_index.csv": "d65339791306694f82a2b8cdb176e37d7ca66a9ddae3146bc55d0a377001bd51",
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
    "data/tg/alertsev/messages.csv": "a8e3102568b1af9dd18b4dd9842dfec46f99a3d95402ae2cd88ee1cd1894d78c",
    "data/tg/Aksenov82/messages.csv": "0acc9164e0ff92995c000f5e0a3038adcbffea51e68fb2d068f945703d472fcd",
    "data/tg/razvozhaev/messages.csv": "67e4135a488a483b581bf21bdddbba5ac91728683338260210664ff577a66b70",
    "data/tg/astrapress/messages.csv": "27cd92b16e8b58a5b95cbb4500465d39542cf54ffc424d7b34cadf4a599d9bc7",
}

KNOWN9 = ["gusev_36", "dmilyaev", "busargin_r", "Klychkov_Andrey", "Shapsha_VV",
          "glebnikitin_nn", "mchs_bryansk", "mchs_rostov", "radar_plus_bpla"]
ROLE_STATUS = {
    "gusev_36": "official_gov", "dmilyaev": "official_gov", "busargin_r": "official_gov",
    "Klychkov_Andrey": "official_gov", "Shapsha_VV": "official_gov",
    "glebnikitin_nn": "official_gov", "mchs_bryansk": "official_mchs",
    "mchs_rostov": "official_mchs", "radar_plus_bpla": "radar_private",
    "astrapress": "independent_media",
}
VOCAB = {"official_gov", "official_mchs", "radar_private", "independent_media", "insurance"}
DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}$")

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


def pof(rel):
    return STEND / rel if not rel.startswith("projects/") else STEND / rel


for rel, want in INPUT_HASHES.items():
    if rel.startswith("tdlib/"):
        p = STEND / rel
    else:
        p = PROJECT / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

# --- глобальная схема (0-байтные и отсутствующие пропускаем: pull в процессе) ---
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

# --- verify_output.tsv ---
vpath = TASK / "verify_output.tsv"
check(vpath.exists(), "verify_output.tsv отсутствует")
if vpath.exists():
    vt = vpath.read_text(encoding="utf-8", errors="replace")
    for u in KNOWN9:
        check(u in vt, "verify_output.tsv: нет " + u)

# --- registry_known.csv ---
reg_rows = list(csv.DictReader(io.open(TASK / "registry_known.csv", encoding="utf-8-sig"),
                               delimiter=";"))
check(len(reg_rows) >= 10, "registry_known: строк %d, ожидалось >= 10 (9 + astrapress)"
      % len(reg_rows))
reg = {r["username"]: r for r in reg_rows}
for u in KNOWN9 + ["astrapress"]:
    check(u in reg, "registry_known: нет строки " + u)
for u, r in reg.items():
    check(r["status"] in VOCAB, "registry_known: статус %s = %r" % (u, r["status"]))
    check(r["downloaded"] in ("да", "нет"), "registry_known: downloaded %s = %r" % (u, r["downloaded"]))
    check(r["basis"].strip() != "", "registry_known: пустой basis у " + u)
for u, want_st in ROLE_STATUS.items():
    if u in reg:
        check(reg[u]["status"] == want_st, "registry_known: %s status = %s, ждали %s"
              % (u, reg[u]["status"], want_st))

downloaded_yes = {u for u, r in reg.items() if r["downloaded"] == "да"}
for u in downloaded_yes:
    csvp = DATA_TG / u / "messages.csv"
    check(csvp.exists(), "registry: %s downloaded=да, но messages.csv нет" % u)
    if csvp.exists():
        with io.open(csvp, encoding="utf-8-sig") as f:
            n = sum(1 for _ in csv.DictReader(f, delimiter=";"))
        check(n > 0, "data/tg/%s/messages.csv пуст" % u)
        check(reg[u]["messages_rows"] == str(n), "%s: messages_rows = %r, фактически %d"
              % (u, reg[u]["messages_rows"], n))
check("astrapress" in downloaded_yes, "astrapress должен быть в реестре с downloaded=да")
if "astrapress" in reg:
    check(int(reg["astrapress"]["messages_rows"]) >= 64709,
          "astrapress: messages_rows = %s, ожидалось >= 64709" % reg["astrapress"]["messages_rows"])

rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

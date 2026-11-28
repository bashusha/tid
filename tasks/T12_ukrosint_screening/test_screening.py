#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T12 (screening украинских OSINT).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T12_ukrosint_screening/test_screening.py   (из корня стенда)
Сверяет: входы не тронуты (incl. 26 каналов data/tg), probe-артефакт, соответствие
скачивания верификации, структуру выборки и screening.md. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import os
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T12_ukrosint_screening"
UKR = PROJECT / "work" / "ukrosint"
DATA_UKR = PROJECT / "data" / "ukr"
DATA_TG = PROJECT / "data" / "tg"

INPUT_HASHES = {
    "tools/verify_tg.py": "6a5f7c991d567ac4442432602a88a6103931d97086cda1e8325f1ce0b3ce4eb9",
    "tools/tg_pull.py": "ca1c755943a51cc14d071f7ead489a50d1bee9ffe6414bb03bd996896bc58c1d",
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
    check(sha(PROJECT / rel) == want, "вход изменён: " + rel)

existing_tg = {d for d in os.listdir(DATA_TG) if os.path.isdir(DATA_TG / d)}
check(len(existing_tg) == 26, "data/tg: каталогов %d, ожидалось 26" % len(existing_tg))

# --- access_check.tsv ---
ac_path = UKR / "access_check.tsv"
check(ac_path.exists(), "access_check.tsv отсутствует")
probe = []
if ac_path.exists():
    with io.open(ac_path, encoding="utf-8", errors="replace") as f:
        probe = [r for r in csv.reader(f, delimiter="\t") if r and not r[0].startswith("username")]
    probed = {r[0] for r in probe}
    check("exilenova_plus" in probed, "access_check: нет exilenova_plus")
    check(len(probed) >= 4, "access_check: протестировано %d username, ожидалось >= 4" % len(probed))

ok_users = {r[0] for r in probe if len(r) > 1 and r[1] == "OK"}
check(len(ok_users) >= 1, "access_check: ни один username не верифицировался (OK)")

# --- скачанные каналы: соответствие verify OK, непустые messages.csv ---
ukr_dirs = {d for d in os.listdir(DATA_UKR) if os.path.isdir(DATA_UKR / d)} if DATA_UKR.exists() else set()
check(len(ukr_dirs) <= 6, "data/ukr: каталогов %d, ожидалось <= 6" % len(ukr_dirs))
check(ukr_dirs <= ok_users, "data/ukr содержит каналы без verify OK: %s" % (ukr_dirs - ok_users))
pulled_rows = {}
for u in ukr_dirs:
    p = DATA_UKR / u / "messages.csv"
    check(p.exists(), "data/ukr/%s/messages.csv отсутствует" % u)
    if p.exists():
        with io.open(p, encoding="utf-8-sig") as f:
            pulled_rows[u] = sum(1 for _ in csv.DictReader(f, delimiter=";"))
        check(pulled_rows[u] > 0, "data/ukr/%s/messages.csv пуст" % u)

# --- channels_sample.csv ---
sample_path = UKR / "channels_sample.csv"
check(sample_path.exists(), "channels_sample.csv отсутствует")
if sample_path.exists():
    with io.open(sample_path, encoding="utf-8-sig") as f:
        reader = csv.DictReader(f, delimiter=";")
        cols = reader.fieldnames or []
        check(cols == ["channel", "datetime", "msg_id", "text"],
              "channels_sample: колонки %s" % cols)
        sample = list(reader)
    check(len(sample) > 0, "channels_sample: выборка пуста")
    check(all(len(r["text"]) <= 500 for r in sample), "channels_sample: text длиннее 500")
    sampled = {r["channel"] for r in sample}
    check(ukr_dirs <= sampled, "channels_sample: нет выборки по %s" % (ukr_dirs - sampled))
    for u in ukr_dirs:
        n = sum(1 for r in sample if r["channel"] == u)
        check(1 <= n <= 30, "channels_sample: %s строк %d, ожидалось 1..30" % (u, n))

# --- screening.md ---
scr = UKR / "screening.md"
check(scr.exists() and scr.stat().st_size > 2000, "screening.md отсутствует или слишком мал")
if scr.exists():
    text = scr.read_text(encoding="utf-8", errors="replace")
    for u in ukr_dirs:
        check(u in text, "screening.md: нет раздела по " + u)
    for word in ("пригодность", "объект", "период"):
        check(word in text.lower(), "screening.md: нет слова " + word)

rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

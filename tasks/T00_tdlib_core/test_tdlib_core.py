#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T00 (tdlib ядро).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T00_tdlib_core/test_tdlib_core.py   (из корня стенда)
Кода расчёта ответа нет: сверяет отпечатки входов, состав реестра, контрольные
случаи детектора/территорий и инвариант пересборки events.csv.
"""
import csv
import hashlib
import io
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TDLIB = STEND / "tdlib"
DATA_TG = PROJECT / "data" / "tg"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "tools/tg_series.py": "d0923a5aa57ebcc7bcc86c7b1eb21aa4dacca766be5efd350a67f48adba84b88",
    "tools/tg_territory.py": "a4207936594d2e4fb9d509d1705c67b9fc80d41fa07f3842c8361da2dcf32556",
    "work/series/events.csv": "aa298ebe2a0cc40dbc2ec12f9389e245ec50915c4b7b24691c6af90cfd2dd147",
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
    got = sha(PROJECT / rel)
    check(got == want, "вход изменён: " + rel)

import tdlib.channels as td_channels
import tdlib.detector as td_detector
import tdlib.events as td_events
import tdlib.territories as td_territories

reg = td_channels.load()
check(len(reg) == 26, "channels.csv: ожидалось 26 каналов, получено %d" % len(reg))
vocab = {"official_gov", "official_mchs", "radar_private", "insurance"}
for u, rec in reg.items():
    check(rec["status"] in vocab, "недопустимый статус у " + u)
    check(str(rec["basis"]).strip() != "", "пустой basis у " + u)
    check(str(rec["default_territory"]).strip() != "", "пустой default_territory у " + u)
check(reg["mos_sobyanin"]["status"] == "official_gov", "mos_sobyanin должен быть official_gov")
check(reg["operativ_crimea"]["status"] == "official_gov", "operativ_crimea должен быть official_gov")
check(reg["mchs_official"]["status"] == "official_mchs", "mchs_official должен быть official_mchs")
check(reg["RDFradar"]["status"] == "radar_private", "RDFradar должен быть radar_private")
check(reg["radarrussiia"]["status"] == "radar_private", "radarrussiia должен быть radar_private")
check(reg["insurancenew"]["status"] == "insurance", "insurancenew должен быть insurance")

check(td_detector.kind("ОПАСНОСТЬ! БПЛА") == "danger", "kind: danger")
check(td_detector.kind("БЕЗОПАСНОСТЬ на объекте") == "", "kind: lookbehind БЕЗ")
check(td_detector.kind("Опасность для жизни") == "", "kind: опасность для жизни")
check(td_detector.kind("Сохраняется высокая опасность") == "danger", "kind: сохраняется")
check(td_detector.kind("ОТБОЙ") == "lift", "kind: отбой")
check(td_detector.kind("УГРОЗА РАКЕТНОЙ АТАКИ") == "danger", "kind: threat")
check(td_detector.ttype("ОПАСНОСТЬ МИНИРОВАНИЯ") == "минирование", "ttype: минирование")
check(td_detector.ttype("Удар БЕСПИЛОТНИКОВ") == "бпла", "ttype: бпла")
check(td_detector.ttype("ПЕРЕКРЫТИЕ ДОРОГ") == "перекрытие", "ttype: перекрытие")
check(td_detector.speculative("опасность сохраняется") is True, "spec: True")
check(td_detector.speculative("ОПАСНОСТЬ! БПЛА") is False, "spec: False")
check(td_detector.when("2026-11-20 10:00:00", "в 14:35").strftime("%Y-%m-%d %H:%M")
      == "2026-11-20 14:35", "when: часы из текста")

check(td_territories.territory("operativno31", "ОПАСНОСТЬ в Белгородской области")
      == ("Белгородская область", "текст"), "territory: белгород")
check(td_territories.territory("mchs_official", "ОПАСНОСТЬ в Крыму")
      == ("Республика Крым", "текст"), "territory: крым")
check(td_territories.territory("RDFradar", "текст без региона")
      == ("не определено", "нет"), "territory: rdf не определено")
check(td_territories.territory("mchs_official", "текст без региона")
      == ("РФ (федеральный)", "канал"), "territory: федеральный по каналу")

msgs = td_events.load_messages(str(DATA_TG))
evs = td_events.cluster(msgs)
rows = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"], str(e["n"]),
         e["text"][:150]] for e in evs]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
check(len(rows) == 35709, "инвариант: событий %d, ожидалось 35709" % len(rows))
check(len(rows) == len(ref), "инвариант: число строк %d != %d" % (len(rows), len(ref)))
if rows != ref:
    for i, (a, b) in enumerate(zip(rows, ref)):
        if a != b:
            problems.append("инвариант: расхождение на строке %d:\n  tdlib: %r\n  events.csv: %r"
                            % (i, a, b))
            break

base = td_events.base_events(evs)
check(len(base) == 6763, "база: событий %d, ожидалось 6763" % len(base))
check(len({e["terr"] for e in base}) == 19, "база: территорий %d, ожидалось 19"
      % len({e["terr"] for e in base}))

for p in sorted(TDLIB.glob("*.py")):
    body = p.read_text(encoding="utf-8")
    check("bench9" not in body and "D:\\" not in body and "/d/misc" not in body,
          "константа пути в " + p.name)

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

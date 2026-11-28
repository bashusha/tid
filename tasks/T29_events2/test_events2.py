#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T29 (контур events2: алерты + итог-класс).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T29_events2/test_events2.py
(из корня стенда, системный python). Проверяет: замороженные входы; независимый
пересчёт (raw-скан итог + cluster2 + base_events2) == пины; import tdlib.events2
даёт те же числа; старый контур побайтово == events.csv (T00). Кода расчёта
ответа нет.
"""
import csv
import hashlib
import io
import re
import sys
from collections import Counter
from datetime import timedelta
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
DATA_TG = PROJECT / "data" / "tg"

sys.path.insert(0, str(STEND))

INPUT_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/channels.py": "e6100c664d22b32f9c1f95631a4b6255f480e1a67fe35e91c2a67b0fcef7f2b9",
    "tdlib/channels.csv": "2f281c573f061d00a0c40fef523cc2b34411642fcb720e1759ad18e22282ba4c",
    "tdlib/territories.py": "888913b50f96e5c073ce5573eaf0d308a2bddfed9817fab0b310492c214af818",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "tdlib/events.py": "a964e2cb57b9383cd02c829703a0a3c3a3a00661f552a69b67938a662a64befe",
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
    p = STEND / rel if rel.startswith("tdlib/") else PROJECT / rel
    check(p.exists(), "вход отсутствует: " + rel)
    if p.exists():
        check(sha(p) == want, "вход изменён: " + rel)

import tdlib.events as td_events  # noqa: E402
import tdlib.territories as td_terr  # noqa: E402
import tdlib.detector as td_det  # noqa: E402
import tdlib.channels as td_channels  # noqa: E402
import tdlib.events2 as td_events2  # noqa: E402

reg = td_channels.load()
PAT_FACT = re.compile(r"СБИЛ|СБИЛА|СБИЛИ|УНИЧТОЖ|НЕЙТРАЛИЗ|ОБЛОМК|ВЗРЫВ|СНАРЯД", re.I)
PAT_TARGET = re.compile(r"БПЛА|БЕСПИЛОТНИК|ПВО|РАКЕТ|КИНЖАЛ|ИСКАНДЕР|КАЛИБР|ОБСТРЕЛ|УДАР", re.I)

ital = []
seen = set()
for ch in reg:
    path = DATA_TG / ch / "messages.csv"
    if not path.exists():
        continue
    with io.open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f, delimiter=";"):
            text = (r.get("text") or "").strip()
            dt = (r.get("datetime") or "").strip()
            if not text or not dt:
                continue
            if td_det.kind(text) == "danger":
                continue
            terr, _ = td_terr.territory(ch, text)
            if terr == "не определено":
                continue
            if not (PAT_FACT.search(text) and PAT_TARGET.search(text)):
                continue
            t = td_det.when(dt, text)
            ty = td_det.ttype(text)
            key = (terr, ty, t.strftime("%Y-%m-%d %H:%M"), text[:60])
            if key in seen:
                continue
            seen.add(key)
            ital.append({"ch": ch, "id": r["msg_id"], "t": t, "k": "итог",
                         "ty": ty, "terr": terr, "text": text,
                         "cls": td_events.channel_class(reg[ch]["status"]),
                         "spec": td_det.speculative(text)})
check(len(ital) == 19530, "итог-сообщений: %d, пин 19 530" % len(ital))

msgs2 = td_events.load_messages(str(DATA_TG)) + ital
events2 = td_events2.cluster2(msgs2)
check(len(events2) == 62051, "events2: %d, пин 62 051" % len(events2))
base2 = td_events2.base_events2(events2)
check(len(base2) == 17432, "base2: %d, пин 17 432" % len(base2))
check(len({e["terr"] for e in base2}) == 36, "base2 terr: %d, пин 36"
      % len({e["terr"] for e in base2}))
check(sum(1 for e in base2 if e["terr"] == "Москва") == 1215,
      "base2 Москва: %d, пин 1 215"
      % sum(1 for e in base2 if e["terr"] == "Москва"))
check(sum(1 for e in base2 if e["terr"] == "Московская область") == 6,
      "base2 МО != 6")
top2 = Counter(e["terr"] for e in base2).most_common(15)
check(top2[0] == ("Белгородская область", 5783) and top2[1] == ("Курская область", 3992)
      and top2[3] == ("Москва", 1215), "base2 top не сходится: %s" % top2[:4])
months2 = Counter((e["t"].year, e["t"].month) for e in base2).most_common(8)
check(months2[0] == ((2026, 8), 1307) and months2[1] == ((2026, 7), 1290),
      "base2 месяцы не сходятся: %s" % months2[:2])

old26 = [r["username"] for r in list(csv.DictReader(
    io.open(str(STEND / "tdlib" / "channels.csv"), encoding="utf-8-sig"),
    delimiter=";"))[:26]]
ev26 = td_events.cluster(td_events.load_messages(str(DATA_TG), usernames=old26))
rows26 = [[e["terr"], e["ty"], e["t"].strftime("%Y-%m-%d %H:%M"), e["ch"],
           str(e["n"]), e["text"][:150]] for e in ev26]
ref = []
with io.open(PROJECT / "work" / "series" / "events.csv", encoding="utf-8-sig") as f:
    for r in csv.DictReader(f, delimiter=";"):
        ref.append([r["territory"], r["type"], r["event_time"], r["channels"],
                    r["n_messages"], r["text"]])
check(rows26 == ref, "T00: rebuild 26 != events.csv")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
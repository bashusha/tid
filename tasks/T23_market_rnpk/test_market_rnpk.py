#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T23 (РНПК/лимитный ряд, первый слой).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T23_market_rnpk/test_market_rnpk.py
(из корня стенда). Сверяет: входы заморожены, структуру и vocab ряда, дедуп,
контрольные события (содержательные), summary, REPORT. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import os
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T23_market_rnpk"
MARKET = PROJECT / "work" / "market"

INPUT_HASHES = {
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
    "data/tg/ssluchay/messages.csv": "3aee3570a1a6acb87725ece1963db76d6eb35c14f86e7e0b30820c27e3d70a27",
    "data/ukr/exilenova_plus/messages.csv": "30f5940c2ce8357e7c1fc80a1ea6c2dcb092577bfa7e03edd16f2c6db3e1c60a",
    "work/market/rnpk_scan.md": "097e7eba5371acd5589caabc7bd8349daba2146ef7afa6240f6512e3b9745f7b",
}

ACTION_VOCAB = {"намерение", "обсуждение", "концепция", "решение", "факт", "проверка",
                "жалоба", "законопроект", "прогноз", "отчёт_рынка", "отчёт_рынок"}
TIER_VOCAB = {"публичный факт", "журн_разбор", "инсайдер_в_публ"}
COLS = ["news_date", "channel", "msg_id", "org", "action_type", "risks", "instrument",
        "values", "referenced_dates", "planned_date", "attribution", "availability_tier",
        "summary", "discussion"]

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

# --- rnpk_series.csv ---
series_path = MARKET / "rnpk_series.csv"
check(series_path.exists(), "rnpk_series.csv отсутствует")
rows = []
if series_path.exists():
    with io.open(series_path, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        check(cols == COLS, "rnpk_series: колонки %s" % cols)
        rows = list(rd)
check(100 <= len(rows) <= 500, "rnpk_series: строк %d, ожидалось 100..500" % len(rows))

seen_keys = set()
for r in rows:
    check(r["action_type"] in ACTION_VOCAB, "rnpk_series: action_type %r не из vocab"
          % r["action_type"])
    check(r["availability_tier"] in TIER_VOCAB, "rnpk_series: tier %r не из vocab"
          % r["availability_tier"])
    check(len(r["news_date"]) >= 10, "rnpk_series: короткий news_date")
    pd = r["planned_date"]
    check(pd == "" or len(pd) >= 7, "rnpk_series: короткий planned_date %r" % pd)
    check(r["org"].strip() != "", "rnpk_series: пустой org")
    k = (r["news_date"], r["channel"], r["msg_id"])
    check(k not in seen_keys, "rnpk_series: дубль %s" % (k,))
    seen_keys.add(k)

# --- контрольные события (содержательные) ---
def has(pred, label):
    check(any(pred(r) for r in rows), "контрольное событие не найдено: " + label)

has(lambda r: r["planned_date"].startswith("2027") and "РНПК" in r["org"]
    and ("авиа" in r["risks"].lower() or "самолё" in r["summary"].lower()
         or "авиа" in r["summary"].lower()),
    "авиация РНПК с planned_date 2027 (ssluchay 7847)")
has(lambda r: "200" in r["values"] and "млрд" in r["values"],
    "потолок 200 млрд (ssluchay 7718)")
has(lambda r: "ФАС" in r["org"] or "ФАС" in r["summary"], "ФАС проверка (7769)")
has(lambda r: "антитеррористическ" in (r["summary"] + r["risks"]).lower()
    and ("пул" in (r["summary"] + r["instrument"]).lower()),
    "АТ-пул (выход/емкость)")
has(lambda r: "яндекс" in (r["org"] + " " + r["summary"]).lower()
    or "цод" in (r["risks"] + " " + r["summary"]).lower(),
    "Яндекс/ЦОДы (7685)")
has(lambda r: "осаго" in (r["risks"] + " " + r["summary"]).lower()
    or "износ" in (r["summary"] + " " + r["values"]).lower(),
    "ОСАГО/износ (полный парс ssluchay)")
tiers = {r["availability_tier"] for r in rows}
check(len(tiers) >= 2, "availability_tier: только %s (ожидается >= 2 слоя доступности)" % tiers)

# --- rnpk_summary.md ---
sm = MARKET / "rnpk_summary.md"
check(sm.exists() and sm.stat().st_size > 4000, "rnpk_summary.md отсутствует или слишком мал")
if sm.exists():
    text = sm.read_text(encoding="utf-8", errors="replace").lower()
    for word in ("цод", "яндекс", "2027", "рнпк"):
        check(word in text, "rnpk_summary.md: нет слова " + word)

rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")

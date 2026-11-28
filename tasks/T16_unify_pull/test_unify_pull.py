#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Приёмочная проверка T16 (унификация схемы выгрузки + итеративный puller).

Запуск:  python -I projects/2026-11_ru-terrorism/tasks/T16_unify_pull/test_unify_pull.py
(из корня стенда). Сверяет: оригинальные 26 каналов и радар-тройка не тронуты,
глобальную схему datetime, рост строк и восстановление дат по контрольным числам,
идемпотентность puller'а на копии boroshno, приём --pages. Кода расчёта ответа нет.
"""
import csv
import hashlib
import io
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

STEND = Path(__file__).resolve().parents[4]
PROJECT = STEND / "projects" / "2026-11_ru-terrorism"
TASK = PROJECT / "tasks" / "T16_unify_pull"
DATA_TG = PROJECT / "data" / "tg"
DATA_UKR = PROJECT / "data" / "ukr"
TDLIB = STEND / "tdlib"

INPUT_HASHES = {
    "tdlib/__init__.py": "28874ec705489257576323d4b52c47ed91edea243fab7e18e5cc7c23260a6e81",
    "tdlib/channels.py": "745e2dca968bd7d661e38cf456e18053573a1b1b9437bfa2c037095a513b4d56",
    "tdlib/channels.csv": "2661feb1b28126bb8985b53b7c9df627bd4c8f4fe18c3e983800a8bd3cccc957",
    "tdlib/territories.py": "9d9c17dc545665d3ba7122487bf33f4c1a71b00723ac90c967367b4a654a668a",
    "tdlib/detector.py": "dfe93f3d417ce0d75911b59d38019fe60cd8c68d08bf1169fbb10a41aaba7fa1",
    "tdlib/events.py": "b24520d9954190b98ebec375629e4b823a8b804df8baf05949e0380425e49481",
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

# channel root relative to PROJECT: (pre_rows, pre_undated)
CONTROLS = {
    "data/tg/alertsev": (4820, 0),
    "data/tg/Aksenov82": (3138, 160),
    "data/tg/razvozhaev": (9880, 608),
    "data/tg/astrapress": (1951, 95),
    "data/ukr/boroshno": (27, 1),
    "data/ukr/cyberboroshno": (3, 0),
    "data/ukr/deepstateua": (7830, 421),
    "data/ukr/exilenova_plus": (20352, 1295),
    "data/ukr/oko_gora": (10636, 485),
}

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


for rel, want in INPUT_HASHES.items():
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


def read_rows(csvp):
    with io.open(csvp, encoding="utf-8-sig") as f:
        rd = csv.DictReader(f, delimiter=";")
        cols = rd.fieldnames or []
        rows = list(rd)
    return cols, rows


# --- 1. глобальная схема: все channels в data/tg и data/ukr ---
for base in (DATA_TG, DATA_UKR):
    if not base.exists():
        continue
    for ch in sorted(os.listdir(base)):
        csvp = base / ch / "messages.csv"
        if not csvp.exists():
            continue
        cols, rows = read_rows(csvp)
        check(cols == ["msg_id", "datetime", "text"],
              "схема %s: колонки %s" % (ch, cols))
        bad = [r for r in rows
               if r.get("datetime") and not DT_RE.match(r["datetime"])]
        check(not bad, "схема %s: %d строк с datetime неверного формата" % (ch, len(bad)))

# --- 2. контрольные числа: рост строк, восстановление дат ---
for rel, (pre_rows, pre_undated) in CONTROLS.items():
    csvp = PROJECT / rel / "messages.csv"
    check(csvp.exists(), "канал отсутствует: " + rel)
    if not csvp.exists():
        continue
    cols, rows = read_rows(csvp)
    check(len(rows) >= pre_rows, "%s: строк %d, было %d (убывание!)"
          % (rel, len(rows), pre_rows))
    und = sum(1 for r in rows if not (r.get("datetime") or "").strip())
    check(und <= pre_undated, "%s: недатированных %d, было %d (восстановление ухудшило)"
          % (rel, und, pre_undated))
cyr_rows = len(read_rows(PROJECT / "data/ukr/cyberboroshno/messages.csv")[1])
check(cyr_rows >= 3, "cyberboroshno: строк %d, было 3 (убывание!)" % cyr_rows)
if (TASK / "REPORT.md").exists():
    rep_low = (TASK / "REPORT.md").read_text(encoding="utf-8", errors="replace").lower()
    check("cyberboroshno" in rep_low,
          "REPORT.md: нет разбора cyberboroshno (очистка владельцем или восстановление из HTML)")

# --- 3. идемпотентность на копии boroshno ---
src = DATA_UKR / "boroshno"
scratch = TASK / "scratch_idem"
if not (scratch / "messages.csv").exists():
    shutil.copytree(src, scratch)
cmd = [sys.executable, "-I", str(PROJECT / "tools" / "tg_pull.py"),
       "boroshno", str(scratch)]
r1 = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
check(r1.returncode == 0, "puller boroshno прогон 1: exit %d, stderr %s"
      % (r1.returncode, r1.stderr[-300:]))
h1 = sha(scratch / "messages.csv")
r2 = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
check(r2.returncode == 0, "puller boroshno прогон 2: exit %d" % r2.returncode)
h2 = sha(scratch / "messages.csv")
check(h1 == h2, "идемпотентность: файл изменился при втором прогоне")
check("новых 0" in r2.stdout.replace("\n", " "),
      "puller: второй прогон не сообщил «новых 0» (stdout: %r)" % r2.stdout[-200:])

# --- 4. приём --pages ---
src2 = DATA_UKR / "cyberboroshno"
scratch2 = TASK / "scratch_pages"
if not (scratch2 / "messages.csv").exists():
    shutil.copytree(src2, scratch2)
r3 = subprocess.run([sys.executable, "-I", str(PROJECT / "tools" / "tg_pull.py"),
                     "cyberboroshno", str(scratch2), "--pages", "1"],
                    capture_output=True, text=True, timeout=300)
check(r3.returncode == 0, "puller --pages 1: exit %d, stderr %s"
      % (r3.returncode, r3.stderr[-300:]))
cols, rows = read_rows(scratch2 / "messages.csv")
check(cols == ["msg_id", "datetime", "text"], "--pages прогон: схема сломалась")

# --- 5. REPORT ---
rep = TASK / "REPORT.md"
check(rep.exists() and rep.stat().st_size > 1000, "REPORT.md отсутствует или слишком мал")

# scratch-каталоги остаются на диске: абсолютный запрет на удаление (решение 36)

if problems:
    print("НЕ ПРИНЯТО:")
    for m in problems:
        print(" - " + m)
    sys.exit(1)
print("ИТОГ: принято проверкой")
